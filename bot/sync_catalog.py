#!/usr/bin/env python3
"""
Синхронизатор каталога Лаборатории Павла Галкина:
1. Обновляет data/catalog.js из data/catalog.json (для работы без локального сервера).
2. При передаче --bot-username <username> прописывает Telegram-бота в каталог.
"""

import argparse
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
JSON_PATH = ROOT / "data" / "catalog.json"
JS_PATH = ROOT / "data" / "catalog.js"


def main() -> None:
    parser = argparse.ArgumentParser(description="Синхронизация каталога сайта и Telegram-бота")
    parser.add_argument("--bot-username", help="Username Telegram-бота без @ (например, lab_pavelgalkin_shop_bot)")
    parser.add_argument("--site-url", help="URL опубликованного сайта (например, GitHub Pages)")
    args = parser.parse_args()

    catalog = json.loads(JSON_PATH.read_text(encoding="utf-8"))

    if args.bot_username:
        clean = args.bot_username.strip().lstrip("@")
        catalog["shop"]["botUsername"] = clean
        print(f"[OK] botUsername обновлён на @{clean}")

    if args.site_url:
        catalog["shop"]["siteUrl"] = args.site_url.strip()
        print(f"[OK] siteUrl обновлён на {catalog['shop']['siteUrl']}")

    JSON_PATH.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    js_payload = (
        "// Автоматически сгенерировано из data/catalog.json (bot/sync_catalog.py)\n"
        f"window.__LPG_CATALOG__ = {json.dumps(catalog, ensure_ascii=False, indent=2)};\n"
    )
    JS_PATH.write_text(js_payload, encoding="utf-8")
    print(f"[OK] Синхронизирован {JS_PATH.relative_to(ROOT)} ({len(catalog['products'])} продуктов)")


if __name__ == "__main__":
    main()
