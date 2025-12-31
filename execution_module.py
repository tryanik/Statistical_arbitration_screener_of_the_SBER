import asyncio
from t_tech.invest import AsyncClient, OrderDirection, OrderType
from t_tech.invest.constants import INVEST_GRPC_API_SANDBOX

# 1. Telegram-уведомления (используйте библиотеку aiogram или python-telegram-bot)
try:
    from telegram import Bot
    from telegram.error import TelegramError
    TELEGRAM_AVAILABLE = True
except ImportError:
    TELEGRAM_AVAILABLE = False
    print("Telegram библиотека не установлена. pip install python-telegram-bot")

class ExecutionModule:
    def __init__(self, tg_token=None, chat_id=None, sandbox_token=None, account_id=None):
        self.tg_token = tg_token
        self.chat_id = chat_id
        self.sandbox_token = sandbox_token
        self.account_id = account_id

    async def send_alert(self, message: str):
        """Отправка уведомления в Telegram"""
        if not TELEGRAM_AVAILABLE or not self.tg_token:
            print(f"Telegram Alert (disabled): {message}")
            return

        try:
            bot = Bot(token=self.tg_token)
            await bot.send_message(chat_id=self.chat_id, text=message)
            print(f"Telegram Alert sent: {message}")
        except TelegramError as e:
            print(f"Telegram error: {e}")

    async def execute_trade_signal(self, signal: str):
        """Исполнение торгового сигнала в песочнице"""
        if not self.sandbox_token:
            print("Sandbox token not configured")
            return

        # FIGI для песочницы могут отличаться! Уточните через client.instruments
        SBER_FIGI_SANDBOX = "BBG004730N88"
        SBERP_FIGI_SANDBOX = "BBG0047315Y7"

        actions = {
            "BUY_SBER_SELL_SBERP": [
                (SBER_FIGI_SANDBOX, OrderDirection.ORDER_DIRECTION_BUY),
                (SBERP_FIGI_SANDBOX, OrderDirection.ORDER_DIRECTION_SELL)
            ],
            "SELL_SBER_BUY_SBERP": [
                (SBER_FIGI_SANDBOX, OrderDirection.ORDER_DIRECTION_SELL),
                (SBERP_FIGI_SANDBOX, OrderDirection.ORDER_DIRECTION_BUY)
            ]
        }

        if signal not in actions:
            print(f"No action for signal: {signal}")
            return

        await self.send_alert(f"🎯 Executing signal: {signal}")

        async with AsyncClient(
            token=self.sandbox_token,
            target=INVEST_GRPC_API_SANDBOX
        ) as client:
            for figi, direction in actions[signal]:
                try:
                    # Выставляем рыночный ордер на 1 лот
                    order = await client.orders.post_order(
                        figi=figi,
                        quantity=1,
                        direction=direction,
                        order_type=OrderType.ORDER_TYPE_MARKET,
                        account_id=self.account_id
                    )
                    print(f"Order executed: {direction} {figi}, order_id={order.order_id}")
                except Exception as e:
                    error_msg = f"❌ Order failed for {figi}: {str(e)}"
                    print(error_msg)
                    await self.send_alert(error_msg)