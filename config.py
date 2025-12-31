import os
from dotenv import load_dotenv

load_dotenv()  # Загружает переменные из .env файла

# Tinkoff Invest API (Sandbox)
SANDBOX_TOKEN = os.getenv("SANDBOX_TOKEN")
ACCOUNT_ID = os.getenv("ACCOUNT_ID")  # Опционально, можно получить автоматически

# Telegram
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# Trading Parameters
THRESHOLD_Z = 2.0  # Порог для Z-Score
ROLLING_WINDOW = 60  # Окно для расчета Z-Score
TRADE_LOTS = 1  # Количество лотов для торговли

# FIGI (для песочницы уточните!)
SBER_FIGI = "BBG004730N88"
SBERP_FIGI = "BBG0047315Y7"