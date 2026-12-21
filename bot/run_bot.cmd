@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Запуск Telegram-бота магазина «Лаборатория Павла Галкина»...
python bot.py
pause
