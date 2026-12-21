#!/usr/bin/env python3
"""
Telegram-бот магазина «Лаборатория Павла Галкина» (python-telegram-bot v22+).
Синхронизирован с ../data/catalog.json и поддерживает:
- Deep-links с сайта (?start=buy_vs2, ?start=cart_vs2-cd, ?start=pack_all)
- Telegram Mini App (web_app_data + MenuButtonWebApp)
- Оплату по СБП/карте с подтверждением админа в 1 клик
- Автоматическую оплату через Telegram Payments (ЮKassa/Сбер/Robokassa) и Telegram Stars
- Мгновенную выдачу ZIP-архивов из ../products_private/ и раздел «Мои покупки»
"""

from __future__ import annotations

import json
import logging
import os
import pathlib
import sqlite3
import urllib.request
from datetime import datetime, timezone
from typing import Any

import httpx
from dotenv import load_dotenv
from telegram import (
    BotCommand,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    LabeledPrice,
    MenuButtonWebApp,
    ReplyKeyboardMarkup,
    Update,
    WebAppInfo,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    PreCheckoutQueryHandler,
    filters,
)
from telegram.request import HTTPXRequest

BASE_DIR = pathlib.Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
CATALOG_PATH = PROJECT_ROOT / "data" / "catalog.json"
DB_PATH = BASE_DIR / "orders.db"

load_dotenv(BASE_DIR / ".env")

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("lab_shop_bot")


def env_bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_CHAT_ID = int(os.getenv("ADMIN_CHAT_ID", "0") or "0")
PAYMENT_DETAILS = os.getenv(
    "PAYMENT_DETAILS",
    "Укажите реквизиты СБП / карты в файле bot/.env (переменная PAYMENT_DETAILS).",
).strip()
PAYMENT_LINK = os.getenv("PAYMENT_LINK", "").strip()
PAYMENT_PROVIDER_TOKEN = os.getenv("PAYMENT_PROVIDER_TOKEN", "").strip()
ENABLE_TELEGRAM_STARS = env_bool("ENABLE_TELEGRAM_STARS", False)
STARS_PER_ITEM = int(os.getenv("STARS_PER_ITEM", "85") or "85")
SITE_URL_OVERRIDE = os.getenv("SITE_URL", "").strip()


class CatalogStore:
    def __init__(self, path: pathlib.Path) -> None:
        self.path = path
        self.data: dict[str, Any] = {}
        self.by_id: dict[str, dict[str, Any]] = {}
        self.by_code: dict[str, dict[str, Any]] = {}
        self.reload()

    def reload(self) -> None:
        self.data = json.loads(self.path.read_text(encoding="utf-8"))
        self.by_id = {p["id"]: p for p in self.data.get("products", [])}
        self.by_code = {p["code"]: p for p in self.data.get("products", [])}

    @property
    def shop(self) -> dict[str, Any]:
        return self.data.get("shop", {})

    @property
    def products(self) -> list[dict[str, Any]]:
        return self.data.get("products", [])

    @property
    def site_url(self) -> str:
        return SITE_URL_OVERRIDE or self.shop.get("siteUrl", "")

    def resolve_codes(self, codes: list[str]) -> list[dict[str, Any]]:
        seen: set[str] = set()
        items: list[dict[str, Any]] = []
        for c in codes:
            p = self.by_code.get(c) or self.by_id.get(c)
            if p and p["id"] not in seen:
                seen.add(p["id"])
                items.append(p)
        return items


CATALOG = CatalogStore(CATALOG_PATH)


# ============================================================================
# SQLite Storage
# ============================================================================
def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_code TEXT UNIQUE NOT NULL,
                user_id INTEGER NOT NULL,
                username TEXT,
                full_name TEXT,
                product_ids TEXT NOT NULL,
                total_rub INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                paid_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS purchases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                product_id TEXT NOT NULL,
                order_code TEXT NOT NULL,
                granted_at TEXT NOT NULL,
                UNIQUE(user_id, product_id)
            )
            """
        )
        conn.commit()


def create_order(
    user_id: int, username: str | None, full_name: str, items: list[dict[str, Any]]
) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    product_ids = [p["id"] for p in items]
    total_rub = sum(int(p["price"]) for p in items)
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO orders (order_code, user_id, username, full_name, product_ids, total_rub, status, created_at)
            VALUES ('TEMP', ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (user_id, username or "", full_name, json.dumps(product_ids), total_rub, now),
        )
        row_id = cur.lastrowid
        order_code = f"LPG-{1000 + row_id}"
        cur.execute("UPDATE orders SET order_code = ? WHERE id = ?", (order_code, row_id))
        conn.commit()
    return {
        "id": row_id,
        "order_code": order_code,
        "user_id": user_id,
        "username": username or "",
        "full_name": full_name,
        "product_ids": product_ids,
        "total_rub": total_rub,
        "status": "pending",
    }


def get_order(order_code: str) -> dict[str, Any] | None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM orders WHERE order_code = ?", (order_code,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["product_ids"] = json.loads(d["product_ids"])
        return d


def update_order_status(order_code: str, status: str) -> None:
    paid_at = datetime.now(timezone.utc).isoformat() if status == "paid" else None
    with sqlite3.connect(DB_PATH) as conn:
        if paid_at:
            conn.execute(
                "UPDATE orders SET status = ?, paid_at = ? WHERE order_code = ?",
                (status, paid_at, order_code),
            )
        else:
            conn.execute("UPDATE orders SET status = ? WHERE order_code = ?", (status, order_code))
        conn.commit()


def grant_purchases(user_id: int, product_ids: list[str], order_code: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        for pid in product_ids:
            conn.execute(
                """
                INSERT OR REPLACE INTO purchases (user_id, product_id, order_code, granted_at)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, pid, order_code, now),
            )
        conn.commit()


def get_user_purchases(user_id: int) -> list[str]:
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT product_id FROM purchases WHERE user_id = ? ORDER BY id ASC",
            (user_id,),
        ).fetchall()
        return [r[0] for r in rows]


def get_stats() -> dict[str, int]:
    with sqlite3.connect(DB_PATH) as conn:
        total = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        paid = conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'paid'").fetchone()[0]
        waiting = conn.execute(
            "SELECT COUNT(*) FROM orders WHERE status = 'awaiting_confirm'"
        ).fetchone()[0]
        revenue = (
            conn.execute("SELECT COALESCE(SUM(total_rub), 0) FROM orders WHERE status = 'paid'").fetchone()[0]
        )
        return {"total": total, "paid": paid, "waiting": waiting, "revenue": revenue}


# ============================================================================
# UI Builders
# ============================================================================
def rub(n: int) -> str:
    return f"{n:,}".replace(",", " ") + " ₽"


def build_main_keyboard() -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    site_url = CATALOG.site_url
    if site_url.startswith("https://"):
        rows.append(
            [InlineKeyboardButton("🛍 Открыть новогоднюю витрину", web_app=WebAppInfo(url=site_url))]
        )

    all_total = sum(int(p["price"]) for p in CATALOG.products)
    rows.append(
        [InlineKeyboardButton(f"🎁 Забрать все {len(CATALOG.products)} скиллов · {rub(all_total)}", callback_data="order:pack_all")]
    )

    for p in CATALOG.products:
        prefix = "⭐ " if p.get("tier") == "flagship" else "• "
        rows.append(
            [
                InlineKeyboardButton(
                    f"{prefix}{p['title']} — {rub(int(p['price']))}",
                    callback_data=f"item:{p['code']}",
                )
            ]
        )

    rows.append(
        [
            InlineKeyboardButton("🗂 Мои покупки", callback_data="my_purchases"),
            InlineKeyboardButton("📣 Канал Лаборатории", url=CATALOG.shop.get("telegramChannel", "https://t.me/photo_video_ai_moscow")),
        ]
    )
    return InlineKeyboardMarkup(rows)


def build_persistent_reply_kb() -> ReplyKeyboardMarkup | None:
    site_url = CATALOG.site_url
    if not site_url.startswith("https://"):
        return None
    return ReplyKeyboardMarkup(
        [[KeyboardButton("🛍 Открыть магазин AI-скиллов", web_app=WebAppInfo(url=site_url))]],
        resize_keyboard=True,
    )


def format_order_message(order: dict[str, Any], items: list[dict[str, Any]]) -> str:
    base_total = sum(int(p["basePrice"]) for p in items)
    sale_total = int(order["total_rub"])
    saved = max(0, base_total - sale_total)

    lines = [
        f"🎄 <b>Заказ #{order['order_code']}</b>",
        "<b>Лаборатория Павла Галкина · Новогодняя акция</b>",
        "",
        "<b>Состав заказа:</b>",
    ]
    for i, item in enumerate(items, 1):
        lines.append(f"{i}. {item['title']} — <b>{rub(int(item['price']))}</b> <s>{rub(int(item['basePrice']))}</s>")

    lines.extend(
        [
            "",
            f"💰 <b>К оплате: {rub(sale_total)}</b> (экономия {rub(saved)})",
            "",
            "<b>Реквизиты для перевода:</b>",
            PAYMENT_DETAILS,
        ]
    )
    if PAYMENT_LINK:
        lines.append(f"🔗 Быстрая ссылка на оплату: {PAYMENT_LINK}")

    lines.extend(
        [
            "",
            "После оплаты нажмите кнопку ниже и отправьте скриншот или PDF-чек — архивы придут сразу после подтверждения.",
        ]
    )
    return "\n".join(lines)


def build_order_keyboard(order: dict[str, Any], items: list[dict[str, Any]]) -> InlineKeyboardMarkup:
    code = order["order_code"]
    rows: list[list[InlineKeyboardButton]] = []

    if PAYMENT_PROVIDER_TOKEN:
        rows.append(
            [InlineKeyboardButton(f"💳 Оплатить картой сейчас · {rub(int(order['total_rub']))}", callback_data=f"pay_tg:{code}")]
        )

    if ENABLE_TELEGRAM_STARS:
        stars = len(items) * STARS_PER_ITEM
        rows.append(
            [InlineKeyboardButton(f"⭐ Оплатить Telegram Stars ({stars} ⭐)", callback_data=f"pay_stars:{code}")]
        )

    if PAYMENT_LINK:
        rows.append([InlineKeyboardButton("🔗 Перейти к оплате", url=PAYMENT_LINK)])

    rows.append([InlineKeyboardButton("✅ Я оплатил — отправить чек", callback_data=f"send_receipt:{code}")])
    rows.append([InlineKeyboardButton("← Вернуться в каталог", callback_data="home")])
    return InlineKeyboardMarkup(rows)


# ============================================================================
# Delivery Engine
# ============================================================================
async def deliver_products(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    product_ids: list[str],
    order_code: str,
) -> tuple[int, list[str]]:
    sent_count = 0
    missing: list[str] = []

    await context.bot.send_message(
        chat_id=chat_id,
        text=(
            f"🎉 <b>Оплата по заказу #{order_code} подтверждена!</b>\n"
            f"Отправляю ваши архивы и инструкции. Все купленные файлы также сохранены в разделе «Мои покупки»."
        ),
        parse_mode=ParseMode.HTML,
    )

    for pid in product_ids:
        product = CATALOG.by_id.get(pid)
        if not product:
            continue

        rel_file = product.get("deliveryFile", "")
        abs_file = PROJECT_ROOT / rel_file
        cloud_env = f"CLOUD_LINK_{product['code'].upper()}"
        cloud_url = os.getenv(cloud_env, "").strip()

        caption_lines = [
            f"📦 <b>{product['title']}</b>",
            product.get("formatLabel", "ZIP-пакет"),
            "Внутри архива — инструкция по установке на русском.",
        ]
        if product.get("sourceUrl"):
            caption_lines.append(f"Источник: {product['sourceUrl']}")
        if cloud_url:
            caption_lines.append(f"Облачное зеркало: {cloud_url}")
        caption = "\n".join(caption_lines)

        if abs_file.exists() and abs_file.is_file():
            with abs_file.open("rb") as f:
                await context.bot.send_document(
                    chat_id=chat_id,
                    document=f,
                    filename=abs_file.name,
                    caption=caption,
                    parse_mode=ParseMode.HTML,
                )
            sent_count += 1
        elif cloud_url:
            await context.bot.send_message(chat_id=chat_id, text=caption, parse_mode=ParseMode.HTML)
            sent_count += 1
        else:
            missing.append(product["title"])

    channel = CATALOG.shop.get("telegramChannel", "https://t.me/photo_video_ai_moscow")
    await context.bot.send_message(
        chat_id=chat_id,
        text=(
            "✨ Готово! Если понадобится помощь с установкой — заходите в Telegram-лабораторию:\n"
            f"{channel}\n\n"
            "С наступающим Новым годом!"
        ),
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("🗂 Мои покупки", callback_data="my_purchases")]]
        ),
    )
    return sent_count, missing


# ============================================================================
# Handlers
# ============================================================================
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    message = update.effective_message
    if not user or not message:
        return

    # Обработка deep-link параметров с сайта (?start=buy_vs2 / cart_vs2-cd / pack_all)
    if context.args:
        payload = context.args[0].strip()
        items: list[dict[str, Any]] = []
        if payload == "pack_all":
            items = list(CATALOG.products)
        elif payload.startswith("buy_"):
            items = CATALOG.resolve_codes([payload.removeprefix("buy_")])
        elif payload.startswith("cart_"):
            raw_codes = payload.removeprefix("cart_").split("-")
            items = CATALOG.resolve_codes(raw_codes)

        if items:
            order = create_order(user.id, user.username, user.full_name, items)
            await message.reply_text(
                format_order_message(order, items),
                parse_mode=ParseMode.HTML,
                reply_markup=build_order_keyboard(order, items),
                disable_web_page_preview=True,
            )
            return

    welcome = (
        "🎄 <b>Лаборатория Павла Галкина — Новогодняя витрина AI-скиллов</b>\n\n"
        "До <b>31 декабря (23:59 МСК)</b> каждый рабочий скилл и локальный инструмент стоит <b>150 ₽</b> "
        "(вместо 990–2 990 ₽).\n\n"
        "Выберите нужный продукт ниже, откройте полную витрину или заберите сразу всю коллекцию из 5 продуктов за <b>750 ₽</b>:"
    )
    reply_kb = build_persistent_reply_kb()
    if reply_kb:
        await message.reply_text("Добро пожаловать в магазин Лаборатории!", reply_markup=reply_kb)

    await message.reply_text(
        welcome,
        parse_mode=ParseMode.HTML,
        reply_markup=build_main_keyboard(),
    )


async def handle_web_app_data(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Принимает корзину из Telegram Mini App (tg.sendData)."""
    user = update.effective_user
    message = update.effective_message
    if not user or not message or not message.web_app_data:
        return

    try:
        data = json.loads(message.web_app_data.data)
    except json.JSONDecodeError:
        await message.reply_text("Не удалось разобрать данные корзины. Откройте витрину снова.")
        return

    codes = data.get("codes") or data.get("ids") or []
    items = CATALOG.resolve_codes(codes)
    if not items:
        await message.reply_text("Корзина пуста — выберите хотя бы один скилл.", reply_markup=build_main_keyboard())
        return

    order = create_order(user.id, user.username, user.full_name, items)
    await message.reply_text(
        format_order_message(order, items),
        parse_mode=ParseMode.HTML,
        reply_markup=build_order_keyboard(order, items),
        disable_web_page_preview=True,
    )


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    if not query or not user:
        return

    await query.answer()
    data = query.data or ""

    if data == "home":
        await query.edit_message_text(
            "🎄 <b>Каталог Лаборатории Павла Галкина — всё по 150 ₽ до 31 декабря</b>\n\n"
            "Выберите скилл, чтобы посмотреть состав архива и оформить выдачу:",
            parse_mode=ParseMode.HTML,
            reply_markup=build_main_keyboard(),
        )
        return

    if data.startswith("item:"):
        code = data.removeprefix("item:")
        product = CATALOG.by_code.get(code)
        if not product:
            await query.edit_message_text("Товар не найден.", reply_markup=build_main_keyboard())
            return

        bullets = "\n".join(f"• {h}" for h in product.get("highlights", [])[:4])
        inside = "\n".join(f"✓ {f}" for f in product.get("inside", []))
        text = (
            f"📦 <b>{product['title']}</b>\n"
            f"<i>{product['categoryLabel']}</i>\n\n"
            f"{product['shortDesc']}\n\n"
            f"<b>Возможности:</b>\n{bullets}\n\n"
            f"<b>Внутри ZIP-архива:</b>\n{inside}\n\n"
            f"💰 Новогодняя цена: <b>{rub(int(product['price']))}</b> <s>{rub(int(product['basePrice']))}</s>"
        )
        kb = InlineKeyboardMarkup(
            [
                [InlineKeyboardButton(f"🛒 Купить за {rub(int(product['price']))}", callback_data=f"order:{product['code']}")],
                [InlineKeyboardButton(f"🎁 Взять все {len(CATALOG.products)} скиллов · {rub(sum(int(p['price']) for p in CATALOG.products))}", callback_data="order:pack_all")],
                [InlineKeyboardButton("← Назад в каталог", callback_data="home")],
            ]
        )
        await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
        return

    if data.startswith("order:"):
        target = data.removeprefix("order:")
        items = list(CATALOG.products) if target == "pack_all" else CATALOG.resolve_codes([target])
        if not items:
            await query.edit_message_text("Не удалось собрать заказ.", reply_markup=build_main_keyboard())
            return
        order = create_order(user.id, user.username, user.full_name, items)
        await query.edit_message_text(
            format_order_message(order, items),
            parse_mode=ParseMode.HTML,
            reply_markup=build_order_keyboard(order, items),
            disable_web_page_preview=True,
        )
        return

    if data.startswith("send_receipt:"):
        order_code = data.removeprefix("send_receipt:")
        order = get_order(order_code)
        if not order or order["user_id"] != user.id:
            await query.message.reply_text("Заказ не найден.")
            return
        context.user_data["awaiting_receipt_order"] = order_code
        await query.message.reply_text(
            f"📎 Отправьте в этот чат <b>скриншот или PDF-чек оплаты</b> для заказа <b>#{order_code}</b> "
            f"(или напишите комментарий с именем отправителя).",
            parse_mode=ParseMode.HTML,
        )
        return

    if data.startswith("pay_tg:") or data.startswith("pay_stars:"):
        is_stars = data.startswith("pay_stars:")
        order_code = data.split(":", 1)[1]
        order = get_order(order_code)
        if not order:
            await query.message.reply_text("Заказ не найден.")
            return
        items = CATALOG.resolve_codes(order["product_ids"])
        title = f"Заказ #{order_code} · Лаборатория Павла Галкина"
        desc = ", ".join(p["title"] for p in items)[:250]

        if is_stars:
            stars = len(items) * STARS_PER_ITEM
            await context.bot.send_invoice(
                chat_id=user.id,
                title=title,
                description=desc,
                payload=order_code,
                provider_token="",
                currency="XTR",
                prices=[LabeledPrice(label="AI-скиллы (новогодняя акция)", amount=stars)],
            )
        else:
            prices = [LabeledPrice(label=p["title"], amount=int(p["price"]) * 100) for p in items]
            await context.bot.send_invoice(
                chat_id=user.id,
                title=title,
                description=desc,
                payload=order_code,
                provider_token=PAYMENT_PROVIDER_TOKEN,
                currency="RUB",
                prices=prices,
            )
        return

    if data == "my_purchases":
        pids = get_user_purchases(user.id)
        if not pids:
            await query.message.reply_text(
                "У вас пока нет оплаченных скиллов. Выберите нужный инструмент в каталоге:",
                reply_markup=build_main_keyboard(),
            )
            return
        buttons = []
        for pid in pids:
            p = CATALOG.by_id.get(pid)
            if p:
                buttons.append([InlineKeyboardButton(f"📥 Скачать: {p['title']}", callback_data=f"redownload:{p['code']}")])
        buttons.append([InlineKeyboardButton("← В каталог", callback_data="home")])
        await query.message.reply_text(
            "🗂 <b>Ваши купленные скиллы</b>\nНажмите на любой пакет, чтобы получить свежий архив:",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(buttons),
        )
        return

    if data.startswith("redownload:"):
        code = data.removeprefix("redownload:")
        p = CATALOG.by_code.get(code)
        pids = get_user_purchases(user.id)
        if not p or p["id"] not in pids:
            await query.message.reply_text("Этот пакет не найден в ваших покупках.")
            return
        await deliver_products(context, user.id, [p["id"]], "REPEAT")
        return

    # Админские кнопки подтверждения / отклонения заказа
    if data.startswith("adm_approve:") or data.startswith("adm_reject:"):
        if ADMIN_CHAT_ID and user.id != ADMIN_CHAT_ID:
            await query.message.reply_text("Недостаточно прав.")
            return
        action, order_code = data.split(":", 1)
        order = get_order(order_code)
        if not order:
            await query.message.reply_text(f"Заказ #{order_code} не найден.")
            return

        if action == "adm_approve":
            update_order_status(order_code, "paid")
            grant_purchases(order["user_id"], order["product_ids"], order_code)
            sent_count, missing = await deliver_products(
                context, order["user_id"], order["product_ids"], order_code
            )
            note = f"✅ Заказ #{order_code} подтверждён! Покупателю отправлено файлов: {sent_count}."
            if missing:
                note += f"\n⚠️ Не найдены локальные файлы: {', '.join(missing)}"
            await query.edit_message_reply_markup(reply_markup=None)
            await query.message.reply_text(note)
        else:
            update_order_status(order_code, "rejected")
            await query.edit_message_reply_markup(reply_markup=None)
            await query.message.reply_text(f"❌ Заказ #{order_code} отклонён.")
            await context.bot.send_message(
                chat_id=order["user_id"],
                text=(
                    f"По заказу <b>#{order_code}</b> оплата пока не найдена. "
                    "Проверьте перевод и отправьте чек повторно либо напишите в Лабораторию."
                ),
                parse_mode=ParseMode.HTML,
            )


async def handle_receipt_submission(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Принимает фото/документ/текст чека от покупателя и пересылает админу с кнопками."""
    user = update.effective_user
    message = update.effective_message
    if not user or not message:
        return

    order_code = context.user_data.get("awaiting_receipt_order")
    if not order_code:
        return

    order = get_order(order_code)
    if not order:
        context.user_data.pop("awaiting_receipt_order", None)
        return

    update_order_status(order_code, "awaiting_confirm")
    context.user_data.pop("awaiting_receipt_order", None)

    await message.reply_text(
        f"Спасибо! Чек по заказу <b>#{order_code}</b> передан на проверку. "
        "Как только оплата подтвердится, бот сразу пришлёт архивы в этот чат.",
        parse_mode=ParseMode.HTML,
    )

    if not ADMIN_CHAT_ID:
        logger.warning("ADMIN_CHAT_ID не задан в .env — уведомление о заказе #%s не отправлено.", order_code)
        return

    items = CATALOG.resolve_codes(order["product_ids"])
    item_list = "\n".join(f"• {p['title']}" for p in items)
    uname = f"@{user.username}" if user.username else f"id:{user.id}"

    admin_text = (
        f"💸 <b>Новый чек по заказу #{order_code}</b>\n"
        f"Покупатель: {user.full_name} ({uname})\n"
        f"Сумма: <b>{rub(int(order['total_rub']))}</b>\n\n"
        f"<b>Товары:</b>\n{item_list}"
    )
    admin_kb = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(f"✅ Подтвердить #{order_code} и выдать файлы", callback_data=f"adm_approve:{order_code}")],
            [InlineKeyboardButton(f"❌ Отклонить #{order_code}", callback_data=f"adm_reject:{order_code}")],
        ]
    )

    try:
        await message.forward(chat_id=ADMIN_CHAT_ID)
    except Exception:
        pass

    await context.bot.send_message(
        chat_id=ADMIN_CHAT_ID,
        text=admin_text,
        parse_mode=ParseMode.HTML,
        reply_markup=admin_kb,
    )


async def handle_precheckout(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.pre_checkout_query
    if query:
        await query.answer(ok=True)


async def handle_successful_payment(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    if not message or not user or not message.successful_payment:
        return

    order_code = message.successful_payment.invoice_payload
    order = get_order(order_code)
    if not order:
        return

    update_order_status(order_code, "paid")
    grant_purchases(user.id, order["product_ids"], order_code)
    sent_count, _ = await deliver_products(context, user.id, order["product_ids"], order_code)

    if ADMIN_CHAT_ID:
        await context.bot.send_message(
            chat_id=ADMIN_CHAT_ID,
            text=(
                f"⚡ Автооплата прошла! Заказ #{order_code} на {rub(int(order['total_rub']))}.\n"
                f"Покупатель: {user.full_name} (@{user.username or user.id}). Выдано файлов: {sent_count}."
            ),
        )


# ============================================================================
# Admin Commands
# ============================================================================
async def cmd_whoami(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if user and update.effective_message:
        await update.effective_message.reply_text(
            f"Ваш Telegram ID для ADMIN_CHAT_ID: <code>{user.id}</code>",
            parse_mode=ParseMode.HTML,
        )


async def cmd_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    msg = update.effective_message
    if not user or not msg:
        return
    if ADMIN_CHAT_ID and user.id != ADMIN_CHAT_ID:
        await msg.reply_text("Команда доступна только администратору.")
        return

    st = get_stats()
    await msg.reply_text(
        f"📊 <b>Статистика магазина</b>\n\n"
        f"Всего заказов: <b>{st['total']}</b>\n"
        f"Оплачено: <b>{st['paid']}</b>\n"
        f"Ждут проверки чека: <b>{st['waiting']}</b>\n"
        f"Выручка: <b>{rub(st['revenue'])}</b>\n\n"
        f"Команды:\n"
        f"/setup_menu — настроить кнопку витрины Mini App\n"
        f"/test_delivery all — проверить выдачу всех 5 архивов\n"
        f"/reload — перечитать data/catalog.json",
        parse_mode=ParseMode.HTML,
    )


async def cmd_setup_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    msg = update.effective_message
    if not user or not msg:
        return
    if ADMIN_CHAT_ID and user.id != ADMIN_CHAT_ID:
        return

    await context.bot.set_my_commands(
        [
            BotCommand("start", "Открыть новогодний каталог (всё по 150 ₽)"),
            BotCommand("purchases", "Мои купленные скиллы"),
            BotCommand("whoami", "Показать мой Telegram ID"),
        ]
    )
    site_url = CATALOG.site_url
    if site_url.startswith("https://"):
        await context.bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text="Магазин", web_app=WebAppInfo(url=site_url))
        )
        await msg.reply_text(f"✅ Команды и кнопка Mini App настроены на:\n{site_url}")
    else:
        await msg.reply_text("✅ Команды бота настроены (для кнопки Mini App укажите HTTPS SITE_URL).")


async def cmd_test_delivery(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    msg = update.effective_message
    if not user or not msg:
        return
    if ADMIN_CHAT_ID and user.id != ADMIN_CHAT_ID:
        return

    arg = context.args[0] if context.args else "all"
    items = list(CATALOG.products) if arg == "all" else CATALOG.resolve_codes([arg])
    if not items:
        await msg.reply_text("Укажите код товара (vs2, cd, baku, gt, j1) или all.")
        return

    sent, missing = await deliver_products(context, user.id, [p["id"] for p in items], "TEST")
    await msg.reply_text(f"Тест завершён. Отправлено: {sent}. Отсутствуют: {', '.join(missing) or 'нет'}.")


async def cmd_reload(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    msg = update.effective_message
    if not user or not msg:
        return
    if ADMIN_CHAT_ID and user.id != ADMIN_CHAT_ID:
        return
    CATALOG.reload()
    await msg.reply_text(f"✅ Каталог перечитан: {len(CATALOG.products)} продуктов.")


async def cmd_purchases(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    msg = update.effective_message
    if not user or not msg:
        return
    pids = get_user_purchases(user.id)
    if not pids:
        await msg.reply_text("У вас пока нет покупок.", reply_markup=build_main_keyboard())
        return
    buttons = []
    for pid in pids:
        p = CATALOG.by_id.get(pid)
        if p:
            buttons.append([InlineKeyboardButton(f"📥 Скачать: {p['title']}", callback_data=f"redownload:{p['code']}")])
    await msg.reply_text(
        "🗂 <b>Ваши купленные скиллы:</b>",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(buttons),
    )


def build_httpx_request(read_timeout: float = 30.0) -> HTTPXRequest:
    """Форсируем IPv4-транспорт (защита от поломанного IPv6 в РФ) и подхватываем BOT_PROXY."""
    proxy = os.getenv("BOT_PROXY", "").strip()
    if not proxy:
        sys_proxies = urllib.request.getproxies()
        proxy = sys_proxies.get("https") or sys_proxies.get("http") or ""
    kwargs: dict[str, Any] = {
        "transport": httpx.AsyncHTTPTransport(local_address="0.0.0.0", proxy=proxy or None),
    }
    return HTTPXRequest(
        connect_timeout=15.0,
        read_timeout=read_timeout,
        write_timeout=60.0,
        pool_timeout=15.0,
        httpx_kwargs=kwargs,
    )


def main() -> None:
    if not BOT_TOKEN:
        raise SystemExit(
            "Ошибка: не задан BOT_TOKEN.\n"
            "Скопируйте bot/.env.example в bot/.env и впишите токен от @BotFather."
        )

    init_db()
    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .request(build_httpx_request(read_timeout=30.0))
        .get_updates_request(build_httpx_request(read_timeout=45.0))
        .build()
    )

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("purchases", cmd_purchases))
    app.add_handler(CommandHandler("whoami", cmd_whoami))
    app.add_handler(CommandHandler("admin", cmd_admin))
    app.add_handler(CommandHandler("setup_menu", cmd_setup_menu))
    app.add_handler(CommandHandler("test_delivery", cmd_test_delivery))
    app.add_handler(CommandHandler("reload", cmd_reload))

    app.add_handler(MessageHandler(filters.StatusUpdate.WEB_APP_DATA, handle_web_app_data))
    app.add_handler(PreCheckoutQueryHandler(handle_precheckout))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, handle_successful_payment))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(
        MessageHandler(
            (filters.PHOTO | filters.Document.ALL | filters.TEXT) & ~filters.COMMAND,
            handle_receipt_submission,
        )
    )

    logger.info("Бот «Лаборатория Павла Галкина» запущен (%d продуктов в каталоге).", len(CATALOG.products))
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
