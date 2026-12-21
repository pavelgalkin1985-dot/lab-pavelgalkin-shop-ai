#!/usr/bin/env python3
"""
Быстрое добавление нового скилла / инструмента в единый каталог сайта и Telegram-бота.

Пример:
  python bot/add_product.py ^
    --code "reel-cut" ^
    --title "Монтажёр Reels — автонарезка" ^
    --category agents ^
    --category-label "Видео и монтаж" ^
    --base-price 990 ^
    --price 150 ^
    --desc "Скилл для быстрой сборки ритмичного монтажа под вертикальный формат." ^
    --outcome "Сокращает рутину черновой сборки и синхронизации с озвучкой." ^
    --zip "C:\\path\\to\\my_skill.zip"
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CATALOG_JSON = ROOT / "data" / "catalog.json"
PRIVATE_DIR = ROOT / "products_private"


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return s or "skill-item"


def main() -> None:
    parser = argparse.ArgumentParser(description="Добавить новый товар в каталог Лаборатории")
    parser.add_argument("--code", required=True, help="Короткий латинский код для deep-link (например, reelcut)")
    parser.add_argument("--title", required=True, help="Название товара на витрине")
    parser.add_argument("--category", default="agents", choices=["audio", "video", "agents"], help="Категория фильтра")
    parser.add_argument("--category-label", default="Инструмент для агентов", help="Подпись категории на карточке")
    parser.add_argument("--tier", default="tool", choices=["tool", "flagship"], help="Уровень: tool или flagship")
    parser.add_argument("--base-price", type=int, default=990, help="Базовая (зачёркнутая) цена в ₽")
    parser.add_argument("--price", type=int, default=150, help="Акционная цена в ₽")
    parser.add_argument("--desc", required=True, help="Короткое описание для карточки")
    parser.add_argument("--outcome", required=True, help="Практический результат в 1 предложении")
    parser.add_argument("--highlight", action="append", default=[], help="Пункт возможностей (можно указать несколько раз)")
    parser.add_argument("--inside", action="append", default=[], help="Пункт состава архива (можно указать несколько раз)")
    parser.add_argument("--compat", action="append", default=[], help="Совместимость (например, Antigravity)")
    parser.add_argument("--source-url", default="", help="Ссылка на первоисточник (если есть)")
    parser.add_argument("--zip", dest="zip_path", required=True, help="Путь к локальному ZIP-архиву выдачи")
    parser.add_argument("--format-label", default="ZIP · SKILL.md + инструкция", help="Подпись формата выдачи")
    args = parser.parse_args()

    src_zip = pathlib.Path(args.zip_path)
    if not src_zip.exists():
        raise SystemExit(f"Ошибка: файл не найден: {src_zip}")

    catalog = json.loads(CATALOG_JSON.read_text(encoding="utf-8"))
    code = re.sub(r"[^a-zA-Z0-9_]", "", args.code.lower())
    if any(p["code"] == code for p in catalog["products"]):
        raise SystemExit(f"Ошибка: товар с кодом '{code}' уже существует в каталоге.")

    PRIVATE_DIR.mkdir(parents=True, exist_ok=True)
    next_num = len(catalog["products"]) + 1
    dest_name = f"{next_num:02d}_{code}.zip"
    dest_zip = PRIVATE_DIR / dest_name
    shutil.copy2(src_zip, dest_zip)
    print(f"[OK] Архив скопирован в products_private/{dest_name} ({dest_zip.stat().st_size / 1024:.1f} КБ)")

    product = {
        "id": slugify(code),
        "code": code,
        "title": args.title.strip(),
        "category": args.category,
        "categoryLabel": args.category_label.strip(),
        "tier": args.tier,
        "featured": args.tier == "flagship",
        "basePrice": args.base_price,
        "price": args.price,
        "shortDesc": args.desc.strip(),
        "outcome": args.outcome.strip(),
        "highlights": args.highlight or [args.outcome.strip()],
        "inside": args.inside or ["Файл скилла SKILL.md", "Пошаговая инструкция установки на русском"],
        "compatibility": args.compat or ["Antigravity", "Codex", "Claude Code"],
        "deliveryFile": f"products_private/{dest_name}",
        "formatLabel": args.format_label.strip(),
    }
    if args.source_url:
        product["sourceUrl"] = args.source_url.strip()

    catalog["products"].append(product)
    # Обновляем счётчики на вкладках фильтров
    total = len(catalog["products"])
    flagships = sum(1 for p in catalog["products"] if p.get("tier") == "flagship")
    agents = sum(1 for p in catalog["products"] if p.get("category") == "agents")
    for cat in catalog.get("categories", []):
        if cat["id"] == "all":
            cat["label"] = f"Все продукты ({total})"
        elif cat["id"] == "flagship":
            cat["label"] = f"Флагманы ({flagships})"
        elif cat["id"] == "agents":
            cat["label"] = f"3D, рост и дизайн ({agents})"

    CATALOG_JSON.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    subprocess.run([sys.executable, str(ROOT / "bot" / "sync_catalog.py")], check=True)
    print("\nГотово! Что сделать дальше:")
    print("1. В боте отправьте /reload (бот сразу подхватит новый товар).")
    print("2. Обновите витрину: git add data/catalog.json data/catalog.js && git commit -m 'feat: add product' && git push")


if __name__ == "__main__":
    main()
