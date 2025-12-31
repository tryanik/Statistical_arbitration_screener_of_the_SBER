# generate_presentation.py
import sys
import os
import asyncio
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))

from config import *
from analysis.visualization import DataVisualizer
from analysis.backtest import BacktestEngine
from data_module import load_historical_candles
from t_tech.invest import AsyncClient
from t_tech.invest.constants import INVEST_GRPC_API_SANDBOX


async def main(days=30):
    """Генерация презентации по бэктесту"""
    print(f"Генерация презентации за {days} дней...")

    try:
        async with AsyncClient(token=SANDBOX_TOKEN, target=INVEST_GRPC_API_SANDBOX) as client:
            sber_history = await load_historical_candles(client, SBER_FIGI, years=days / 365)
            sberp_history = await load_historical_candles(client, SBERP_FIGI, years=days / 365)

        backtest_engine = BacktestEngine(initial_capital=1000000)
        backtest_results = backtest_engine.run_backtest(
            sber_data=sber_history,
            sberp_data=sberp_history,
            threshold_z=THRESHOLD_Z,
            rolling_window=ROLLING_WINDOW
        )

        presentation_path = DataVisualizer.generate_presentation(
            backtest_results=backtest_results,
            metrics=backtest_results.get('metrics', {}),
            presentation_path=f"data/results/backtest_{datetime.now().strftime('%Y%m%d')}.pptx"
        )

        if presentation_path:
            print(f"✅ Презентация сохранена: {presentation_path}")
            print(f"📂 Откройте файл для просмотра")

    except Exception as e:
        print(f"❌ Ошибка: {e}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=30, help="Количество дней данных")
    args = parser.parse_args()

    asyncio.run(main(args.days))