# Telegram-бот магазина «Лаборатория Павла Галкина»

Бот читает единый каталог `../data/catalog.json` и выдаёт локальные архивы из `../products_private/` (эта папка закрыта в `.gitignore` и не попадает в публичный GitHub).

## Запуск за 3 шага

1. Откройте `@BotFather` в Telegram → отправьте `/newbot`:
   - Имя: `Лаборатория Павла Галкина — Магазин`
   - Username: например `lab_pavelgalkin_shop_bot`
   - Скопируйте полученный `BOT_TOKEN`.
2. Скопируйте `bot/.env.example` в `bot/.env`, впишите `BOT_TOKEN`, `PAYMENT_DETAILS` (ваши реквизиты СБП) и `ADMIN_CHAT_ID`.
3. Привяжите username бота к сайту одной командой и запустите бота:
   ```powershell
   python bot/sync_catalog.py --bot-username lab_pavelgalkin_shop_bot
   python bot/bot.py
   ```
4. В чате с ботом отправьте `/whoami` (если ещё не вписали `ADMIN_CHAT_ID`), а затем `/setup_menu` — бот автоматически настроит кнопку **«Магазин»** (Telegram Mini App) и команды.
5. Проверьте выдачу всех 5 архивов командой `/test_delivery all`.
