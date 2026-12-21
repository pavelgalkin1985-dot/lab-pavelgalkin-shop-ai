# Точка фиксации проекта — Магазин «Лаборатория Павла Галкина»

**Дата фиксации:** 21 декабря 2026  
**Статус:** MVP v2.0 полностью собран, опубликован и протестирован вживую.

---

## 1. Живые ссылки и ресурсы

| Ресурс | Адрес / Путь | Статус |
| :--- | :--- | :--- |
| **Сайт-витрина (GitHub Pages)** | https://pavelgalkin1985-dot.github.io/lab-pavelgalkin-shop-ai/ | Опубликован, `HTTPS 200`, синхронизирован с ботом |
| **Telegram-бот (и Mini App)** | https://t.me/lab_pavelgalkin_shop_bot (`@lab_pavelgalkin_shop_bot`) | Зарегистрирован, фирменная аватарка, кнопка Mini App «Магазин» |
| **Публичный GitHub-репозиторий** | https://github.com/pavelgalkin1985-dot/lab-pavelgalkin-shop-ai | Ветка `main`, `.nojekyll`, секреты и ZIP закрыты в `.gitignore` |
| **Локальная папка проекта** | `c:\Users\Admin\Documents\Antigravity\lab-pavelgalkin-shop-ai` | Чистая рабочая копия |
| **Приватные ZIP-архивы выдачи** | `products_private/` (только локально, вне GitHub) | 5 проверенных пакетов готовы к выдаче |
| **Локальный конфиг бота** | `bot/.env` (только локально, вне GitHub) | `BOT_TOKEN` и `ADMIN_CHAT_ID=796234095` прописаны |

---

## 2. Текущий каталог (Новогодняя акция — всё по 150 ₽ до 31.12.2026, 23:59 МСК)

1. **Голосовая студия 2.0** (`vs2`) — ~~2 990 ₽~~ → **150 ₽** · `products_private/01_voice_studio_2_client.zip` (~4 МБ, чистая клиентская сборка без личных записей + скрипт автозагрузки моделей).
2. **Режиссёр клипов** (`cd`) — ~~2 490 ₽~~ → **150 ₽** · `products_private/02_clip_director.zip` (252 КБ, 9 модулей + 30 справочников + 7 профилей видеогенераторов).
3. **Baku — Blender для ИИ-агентов** (`baku`) — ~~990 ₽~~ → **150 ₽** · `products_private/03_baku_blender_ai_pack.zip` (протестирована реальная выдача в Telegram).
4. **Growth Teardown — разбор конкурентов** (`gt`) — ~~990 ₽~~ → **150 ₽** · `products_private/04_growth_teardown_pack.zip`.
5. **Juice-1 — ИИ-дизайнер через MCP** (`j1`) — ~~990 ₽~~ → **150 ₽** · `products_private/05_juice1_design_mcp_pack.zip`.
- **Полный набор (5 из 5):** ~~8 450 ₽~~ → **750 ₽** (выгода 7 700 ₽, −91%).

---

## 3. Установленный дизайн-стек (глобально в Antigravity)

В `C:\Users\Admin\.gemini\config\skills\` установлены все 5 бесплатных наборов:
- `impeccable` (проверка витрины: 0 антипаттернов нейрослопа)
- `design-taste-frontend` + `taste-copywriting` (Taste Skill)
- 21 веб/анимационный скилл Эмиля Ковальски (`emil-design-eng`, `animate`, `choreograph`, `mobile-native`, `interrupt-ui` и др.)
- `make-interfaces-feel-better`
- `web-design-guidelines` (Vercel)

---

## 4. Что готово к доработке на следующем этапе (бэклог)

1. **Проверка витрины и правки по вкусу Павла:** тексты карточек, базовые (зачёркнутые) цены, дополнительные визуальные детали или реальные скриншоты/примеры работ внутри флагманов.
2. **Расширение каталога:** догрузка новых скиллов и «полезных штучек» через `python bot/add_product.py` + `/reload`.
3. **Платёжка и реквизиты:** финализировать `PAYMENT_DETAILS` / `PAYMENT_LINK` (через `/set_payment` прямо в боте) или подключить авто-эквайринг (`PAYMENT_PROVIDER_TOKEN` / Telegram Stars).
4. **24/7 работа бота:** включить локальную автозагрузку (`.\bot\install_autostart.ps1`) или перенести `bot/` + `products_private/` на VPS (инструкция в `docs/ADMIN_GUIDE.md`).
5. **Запуск трафика:** публикация анонса в `@photo_video_ai_moscow` и Reels по заготовкам из `docs/LAUNCH_PACK.md`.
