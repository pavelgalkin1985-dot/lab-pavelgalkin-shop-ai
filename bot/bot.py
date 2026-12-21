#!/usr/bin/env python3
"""
Telegram-бот магазина «Лаборатория Павла Галкина» v2.0 (python-telegram-bot v22+).
Синхронизирован с ../data/catalog.json и поддерживает:
- Deep-links с сайта (?start=buy_vs2, ?start=cart_vs2-cd, ?start=pack_all)
- Telegram Mini App (web_app_data + MenuButtonWebApp)
- Оплату по СБП/карте с подтверждением админа в 1 клик + смену реквизитов через /set_payment
- Автооплату через Telegram Payments (ЮKassa/Сбер/Robokassa) и Telegram Stars
- Мгновенную выдачу ZIP-архивов из ../products_private/ и раздел «Мои покупки»
- Админ-CRM: /admin, /orders, /export (CSV для Excel), /broadcast (с подтверждением), /reload
"""

from __future__ import annotations

import csv
import io
import json
import logging
import os
import pathlib
import sqlite3
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

import httpx
from dotenv import dotenv_values, load_dotenv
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
ENV_PATH = BASE_DIR / ".env"
DB_PATH = BASE_DIR / "orders.db"
LOG_PATH = BASE_DIR / "bot.log"

load_dotenv(ENV_PATH)

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_PATH, encoding="utf-8"),
    ],
)
# Не пишем URL с токеном бота в логи
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger("lab_shop_bot")


def _parse_bool(val: str | None, default: bool = False) -> bool:
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


class RuntimeConfig:
    """Горячо перезагружаемая конфигурация из bot/.env."""

    def __init__(self, env_path: pathlib.Path) -> None:
        self.env_path = env_path
        self.bot_token: str = ""
        self.admin_chat_id: int = 0
        self.payment_details: str = ""
        self.payment_link: str = ""
        self.payment_provider_token: str = ""
        self.enable_stars: bool = False
        self.stars_per_item: int = 85
        self.site_url_override: str = ""
        self.bot_proxy: str = ""
        self.raw_env: dict[str, str] = {}
        self.reload()

    def reload(self) -> None:
        file_vals = {k: (v or "") for k, v in dotenv_values(self.env_path).items()} if self.env_path.exists() else {}
        self.raw_env = file_vals

        def get(key: str, default: str = "") -> str:
            if key in file_vals and file_vals[key] != "":
                return file_vals[key].strip()
            return os.getenv(key, default).strip()

        self.bot_token = get("BOT_TOKEN")
        self.admin_chat_id = int(get("ADMIN_CHAT_ID", "0") or "0")
        self.payment_details = get(
            "PAYMENT_DETAILS",
            "Реквизиты не заданы. Администратор может установить их командой /set_payment.",
        )
        self.payment_link = get("PAYMENT_LINK")
        self.payment_provider_token = get("PAYMENT_PROVIDER_TOKEN")
        self.enable_stars = _parse_bool(get("ENABLE_TELEGRAM_STARS", "false"))
        self.stars_per_item = int(get("STARS_PER_ITEM", "85") or "85")
        self.site_url_override = get("SITE_URL")
        self.bot_proxy = get("BOT_PROXY")

    def get_cloud_link(self, code: str) -> str:
        key = f"CLOUD_LINK_{code.upper()}"
        return (self.raw_env.get(key) or os.getenv(key) or "").strip()

    def set_env_value(self, key: str, value: str) -> None:
        clean_val = value.replace("\r", " ").replace("\n", " | ").strip()
        lines = self.env_path.read_text(encoding="utf-8").splitlines() if self.env_path.exists() else []
        updated = False
        out: list[str] = []
        for line in lines:
            if line.startswith(f"{key}="):
                out.append(f"{key}={clean_val}")
                updated = True
            else:
                out.append(line)
        if not updated:
            out.append(f"{key}={clean_val}")
        self.env_path.write_text("\n".join(out) + "\n", encoding="utf-8")
        self.reload()


CFG = RuntimeConfig(ENV_PATH)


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
        return CFG.site_url_override or self.shop.get("siteUrl", "")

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
# SQLite Storage (users + orders + purchases)
# ============================================================================
def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT,
                source_payload TEXT,
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL
            )
            """
        )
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


def touch_user(user_id: int, username: str | None, full_name: str, source_payload: str = "") -> None:
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if row:
            conn.execute(
                "UPDATE users SET username = ?, full_name = ?, last_seen_at = ? WHERE user_id = ?",
                (username or "", full_name, now, user_id),
            )
        else:
            conn.execute(
                """
                INSERT INTO users (user_id, username, full_name, source_payload, first_seen_at, last_seen_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, username or "", full_name, source_payload, now, now),
            )
        conn.commit()


def get_all_user_ids() -> list[int]:
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute("SELECT user_id FROM users ORDER BY first_seen_at ASC").fetchall()
        return [int(r[0]) for r in rows]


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


def list_recent_orders(limit: int = 10) -> list[dict[str, Any]]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM orders ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["product_ids"] = json.loads(d["product_ids"])
            out.append(d)
        return out


def list_awaiting_orders() -> list[dict[str, Any]]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM orders WHERE status = 'awaiting_confirm' ORDER BY id ASC"
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["product_ids"] = json.loads(d["product_ids"])
            out.append(d)
        return out


def list_all_orders() -> list[dict[str, Any]]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM orders ORDER BY id ASC").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["product_ids"] = json.loads(d["product_ids"])
            out.append(d)
        return out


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
        users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        total = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        paid = conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'paid'").fetchone()[0]
        waiting = conn.execute(
            "SELECT COUNT(*) FROM orders WHERE status = 'awaiting_confirm'"
        ).fetchone()[0]
        revenue = (
            conn.execute("SELECT COALESCE(SUM(total_rub), 0) FROM orders WHERE status = 'paid'").fetchone()[0]
        )
        return {"users": users, "total": total, "paid": paid, "waiting": waiting, "revenue": revenue}


# ============================================================================
# Helpers & UI Builders
# ============================================================================
def is_admin(user_id: int) -> bool:
    return bool(CFG.admin_chat_id and user_id == CFG.admin_chat_id)


def rub(n: int) -> str:
    return f"{n:,}".replace(",", " ") + " ₽"


def build_share_url() -> str:
    url = CATALOG.site_url or "https://t.me/lab_pavelgalkin_shop_bot"
    text = "Новогодняя витрина AI-скиллов Лаборатории Павла Галкина — всё по 150 ₽ до 31 декабря!"
    return f"https://t.me/share/url?url={urllib.parse.quote(url)}&text={urllib.parse.quote(text)}"


def build_main_keyboard() -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    site_url = CATALOG.site_url
    if site_url.startswith("https://"):
        rows.append(
            [InlineKeyboardButton("🛍 Открыть новогоднюю витрину", web_app=WebAppInfo(url=site_url))]
        )

    all_total = sum(int(p["price"]) for p in CATALOG.products)
    rows.append(
        [
            InlineKeyboardButton(
                f"🎁 Забрать все {len(CATALOG.products)} скиллов · {rub(all_total)}",
                callback_data="order:pack_all",
            )
        ]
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
            InlineKeyboardButton(
                "📣 Канал Лаборатории",
                url=CATALOG.shop.get("telegramChannel", "https://t.me/photo_video_ai_moscow"),
            ),
        ]
    )
    rows.append([InlineKeyboardButton("🎄 Поделиться акцией с другом", url=build_share_url())])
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
        lines.append(
            f"{i}. {item['title']} — <b>{rub(int(item['price']))}</b> <s>{rub(int(item['basePrice']))}</s>"
        )

    lines.extend(
        [
            "",
            f"💰 <b>К оплате: {rub(sale_total)}</b> (экономия {rub(saved)})",
            "",
            "<b>Реквизиты для перевода:</b>",
            CFG.payment_details,
        ]
    )
    if CFG.payment_link:
        lines.append(f"🔗 Быстрая ссылка на оплату: {CFG.payment_link}")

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

    if CFG.payment_provider_token:
        rows.append(
            [
                InlineKeyboardButton(
                    f"💳 Оплатить картой сейчас · {rub(int(order['total_rub']))}",
                    callback_data=f"pay_tg:{code}",
                )
            ]
        )

    if CFG.enable_stars:
        stars = len(items) * CFG.stars_per_item
        rows.append(
            [InlineKeyboardButton(f"⭐ Оплатить Telegram Stars ({stars} ⭐)", callback_data=f"pay_stars:{code}")]
        )

    if CFG.payment_link:
        rows.append([InlineKeyboardButton("🔗 Перейти к оплате", url=CFG.payment_link)])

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

    header = (
        f"🎉 <b>Оплата по заказу #{order_code} подтверждена!</b>\n"
        "Отправляю ваши архивы и инструкции. Все купленные файлы также сохранены в разделе «Мои покупки»."
        if order_code not in {"TEST", "REPEAT"}
        else "📦 Отправляю выбранные архивы и инструкции:"
    )
    await context.bot.send_message(chat_id=chat_id, text=header, parse_mode=ParseMode.HTML)

    for pid in product_ids:
        product = CATALOG.by_id.get(pid)
        if not product:
            continue

        rel_file = product.get("deliveryFile", "")
        abs_file = PROJECT_ROOT / rel_file
        cloud_url = CFG.get_cloud_link(product["code"])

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
            [
                [InlineKeyboardButton("🗂 Мои покупки", callback_data="my_purchases")],
                [InlineKeyboardButton("🎄 Поделиться акцией", url=build_share_url())],
            ]
        ),
    )
    return sent_count, missing


# ============================================================================
# User Handlers
# ============================================================================
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    message = update.effective_message
    if not user or not message:
        return

    payload = context.args[0].strip() if context.args else ""
    touch_user(user.id, user.username, user.full_name, source_payload=payload)

    if payload:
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
        f"Выберите нужный продукт ниже, откройте полную витрину или заберите сразу всю коллекцию из {len(CATALOG.products)} продуктов за "
        f"<b>{rub(sum(int(p['price']) for p in CATALOG.products))}</b>:"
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
    user = update.effective_user
    message = update.effective_message
    if not user or not message or not message.web_app_data:
        return

    touch_user(user.id, user.username, user.full_name, source_payload="mini_app")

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

    touch_user(user.id, user.username, user.full_name)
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
        all_total = sum(int(p["price"]) for p in CATALOG.products)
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
                [InlineKeyboardButton(f"🎁 Взять все {len(CATALOG.products)} скиллов · {rub(all_total)}", callback_data="order:pack_all")],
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
            "(или напишите комментарий с именем отправителя).",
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
            stars = len(items) * CFG.stars_per_item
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
                provider_token=CFG.payment_provider_token,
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

    # Админ: подтверждение / отклонение заказа
    if data.startswith("adm_approve:") or data.startswith("adm_reject:"):
        if not is_admin(user.id):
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
        return

    # Админ: подтверждение рассылки
    if data == "adm_bcast_confirm" or data == "adm_bcast_cancel":
        if not is_admin(user.id):
            return
        pending_text = context.user_data.pop("pending_broadcast_text", None)
        await query.edit_message_reply_markup(reply_markup=None)
        if data == "adm_bcast_cancel" or not pending_text:
            await query.message.reply_text("Рассылка отменена.")
            return

        uids = get_all_user_ids()
        sent, failed = 0, 0
        for uid in uids:
            try:
                await context.bot.send_message(
                    chat_id=uid,
                    text=pending_text,
                    parse_mode=ParseMode.HTML,
                    reply_markup=build_main_keyboard(),
                )
                sent += 1
            except Exception:
                failed += 1
        await query.message.reply_text(f"📣 Рассылка завершена. Доставлено: {sent}, ошибок: {failed}.")


async def handle_receipt_submission(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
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

    if not CFG.admin_chat_id:
        logger.warning("ADMIN_CHAT_ID не задан — уведомление о заказе #%s не отправлено.", order_code)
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
        await message.forward(chat_id=CFG.admin_chat_id)
    except Exception:
        pass

    await context.bot.send_message(
        chat_id=CFG.admin_chat_id,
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

    if CFG.admin_chat_id:
        await context.bot.send_message(
            chat_id=CFG.admin_chat_id,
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
    if CFG.admin_chat_id and not is_admin(user.id):
        await msg.reply_text("Команда доступна только администратору.")
        return

    st = get_stats()
    conv = (st["paid"] / st["users"] * 100) if st["users"] else 0.0
    await msg.reply_text(
        f"📊 <b>Статистика магазина</b>\n\n"
        f"Пользователей в боте: <b>{st['users']}</b>\n"
        f"Всего заказов: <b>{st['total']}</b>\n"
        f"Оплачено: <b>{st['paid']}</b> (конверсия {conv:.1f}%)\n"
        f"Ждут проверки чека: <b>{st['waiting']}</b>\n"
        f"Выручка: <b>{rub(st['revenue'])}</b>\n\n"
        f"<b>Управление:</b>\n"
        f"/orders — заказы и ожидающие чеки\n"
        f"/export — выгрузить заказы в CSV (Excel)\n"
        f"/set_payment &lt;текст&gt; — обновить реквизиты оплаты\n"
        f"/broadcast &lt;текст&gt; — рассылка по базе (с предпросмотром)\n"
        f"/test_delivery &lt;код|all&gt; — тест выдачи ZIP-архивов\n"
        f"/reload — перечитать catalog.json и .env без перезапуска\n"
        f"/setup_menu — обновить кнопку витрины Mini App",
        parse_mode=ParseMode.HTML,
    )


async def cmd_orders(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    msg = update.effective_message
    if not user or not msg or (CFG.admin_chat_id and not is_admin(user.id)):
        return

    awaiting = list_awaiting_orders()
    if awaiting:
        await msg.reply_text(f"⏳ <b>Ожидают подтверждения ({len(awaiting)}):</b>", parse_mode=ParseMode.HTML)
        for o in awaiting:
            uname = f"@{o['username']}" if o["username"] else f"id:{o['user_id']}"
            titles = ", ".join(CATALOG.by_id[p]["title"] for p in o["product_ids"] if p in CATALOG.by_id)
            kb = InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton(f"✅ Подтвердить #{o['order_code']}", callback_data=f"adm_approve:{o['order_code']}"),
                        InlineKeyboardButton("❌ Отклонить", callback_data=f"adm_reject:{o['order_code']}"),
                    ]
                ]
            )
            await msg.reply_text(
                f"#{o['order_code']} · {o['full_name']} ({uname}) · <b>{rub(int(o['total_rub']))}</b>\n{titles}",
                parse_mode=ParseMode.HTML,
                reply_markup=kb,
            )

    recent = list_recent_orders(10)
    if not recent:
        await msg.reply_text("Заказов пока нет.")
        return

    status_map = {
        "pending": "🟡 создан",
        "awaiting_confirm": "🟠 ждёт чек",
        "paid": "🟢 оплачен",
        "rejected": "🔴 отклонён",
    }
    lines = ["🧾 <b>Последние заказы:</b>"]
    for o in recent:
        uname = f"@{o['username']}" if o["username"] else f"id:{o['user_id']}"
        st = status_map.get(o["status"], o["status"])
        lines.append(f"• <b>#{o['order_code']}</b> | {st} | {rub(int(o['total_rub']))} | {uname}")
    await msg.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


async def cmd_export(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    msg = update.effective_message
    if not user or not msg or (CFG.admin_chat_id and not is_admin(user.id)):
        return

    orders = list_all_orders()
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(["Заказ", "Статус", "Сумма (₽)", "Товары", "Имя", "Username", "User ID", "Создан (UTC)", "Оплачен (UTC)"])
    for o in orders:
        titles = ", ".join(CATALOG.by_id[p]["title"] for p in o["product_ids"] if p in CATALOG.by_id)
        writer.writerow([
            o["order_code"],
            o["status"],
            o["total_rub"],
            titles,
            o["full_name"],
            o["username"],
            o["user_id"],
            o["created_at"],
            o["paid_at"] or "",
        ])

    csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
    fname = f"lab_orders_{datetime.now().strftime('%Y-%m-%d_%H%M')}.csv"
    await msg.reply_document(
        document=io.BytesIO(csv_bytes),
        filename=fname,
        caption=f"📊 Выгрузка заказов ({len(orders)} шт.). Открывается прямо в Excel.",
    )


async def cmd_set_payment(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    msg = update.effective_message
    if not user or not msg or (CFG.admin_chat_id and not is_admin(user.id)):
        return

    raw = (msg.text or "").partition(" ")[2].strip()
    if not raw:
        await msg.reply_text(
            "Использование:\n<code>/set_payment СБП +7 999 000-00-00 (Т-Банк, Павел Г.)</code>\n\n"
            f"Текущие реквизиты:\n{CFG.payment_details}",
            parse_mode=ParseMode.HTML,
        )
        return

    CFG.set_env_value("PAYMENT_DETAILS", raw)
    await msg.reply_text(
        f"✅ Реквизиты обновлены и сохранены в локальный <code>bot/.env</code>:\n\n{CFG.payment_details}",
        parse_mode=ParseMode.HTML,
    )


async def cmd_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    msg = update.effective_message
    if not user or not msg or (CFG.admin_chat_id and not is_admin(user.id)):
        return

    raw = (msg.text or "").partition(" ")[2].strip()
    if not raw:
        await msg.reply_text(
            "Использование:\n<code>/broadcast Осталось 48 часов новогодней акции: все скиллы по 150 ₽!</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    uids = get_all_user_ids()
    context.user_data["pending_broadcast_text"] = raw
    kb = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(f"📣 Отправить ({len(uids)} чел.)", callback_data="adm_bcast_confirm")],
            [InlineKeyboardButton("Отмена", callback_data="adm_bcast_cancel")],
        ]
    )
    await msg.reply_text(
        f"👀 <b>Предпросмотр рассылки ({len(uids)} получателей):</b>\n\n{raw}",
        parse_mode=ParseMode.HTML,
        reply_markup=kb,
    )


async def cmd_setup_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    msg = update.effective_message
    if not user or not msg or (CFG.admin_chat_id and not is_admin(user.id)):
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
    if not user or not msg or (CFG.admin_chat_id and not is_admin(user.id)):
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
    if not user or not msg or (CFG.admin_chat_id and not is_admin(user.id)):
        return
    CFG.reload()
    CATALOG.reload()
    await msg.reply_text(
        f"✅ Конфигурация и каталог перечитаны!\n"
        f"Продуктов: <b>{len(CATALOG.products)}</b>\n"
        f"Реквизиты: {CFG.payment_details}",
        parse_mode=ParseMode.HTML,
    )


async def cmd_purchases(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    msg = update.effective_message
    if not user or not msg:
        return
    touch_user(user.id, user.username, user.full_name)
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
    proxy = CFG.bot_proxy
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
    if not CFG.bot_token:
        raise SystemExit(
            "Ошибка: не задан BOT_TOKEN.\n"
            "Скопируйте bot/.env.example в bot/.env и впишите токен от @BotFather."
        )

    init_db()
    app = (
        Application.builder()
        .token(CFG.bot_token)
        .request(build_httpx_request(read_timeout=30.0))
        .get_updates_request(build_httpx_request(read_timeout=45.0))
        .build()
    )

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("purchases", cmd_purchases))
    app.add_handler(CommandHandler("whoami", cmd_whoami))
    app.add_handler(CommandHandler("admin", cmd_admin))
    app.add_handler(CommandHandler("orders", cmd_orders))
    app.add_handler(CommandHandler("export", cmd_export))
    app.add_handler(CommandHandler("set_payment", cmd_set_payment))
    app.add_handler(CommandHandler("broadcast", cmd_broadcast))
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

    logger.info("Бот «Лаборатория Павла Галкина» v2.0 запущен (%d продуктов в каталоге).", len(CATALOG.products))
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
