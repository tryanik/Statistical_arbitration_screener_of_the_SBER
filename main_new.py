import asyncio
import sys
import os
from datetime import datetime, timedelta

# Добавляем пути для импорта
sys.path.insert(0, os.path.dirname(__file__))

from t_tech.invest import AsyncClient
from t_tech.invest.constants import INVEST_GRPC_API_SANDBOX

from config import *
from data_module import load_historical_candles, stream_candles
from signal_module import StatisticalArbitrageSignal
from execution_module import ExecutionModule

# Используйте абсолютные импорты
from analysis.backtest import BacktestEngine
from analysis.performance import PerformanceAnalyzer
from analysis.visualization import DataVisualizer
from monitoring.logger import logger
from monitoring.metrics import TradingMetrics


class SberArbitrageBot:
    def __init__(self):
        self.executor = ExecutionModule(
            tg_token=TELEGRAM_TOKEN,
            chat_id=TELEGRAM_CHAT_ID,
            sandbox_token=SANDBOX_TOKEN,
            account_id=ACCOUNT_ID
        )
        self.last_signal = None
        self.sber_history = []
        self.sberp_history = []

        # Инициализация модулей анализа
        self.backtest_engine = BacktestEngine(initial_capital=1000000)
        self.performance_analyzer = PerformanceAnalyzer()
        self.metrics = TradingMetrics()

        # Для визуализации
        self.visualizer = DataVisualizer()

        # Флаги для синхронизации обработки свечей
        self.sber_updated = False
        self.sberp_updated = False

        # Временные метки
        self.last_sber_time = None
        self.last_sberp_time = None

        # Счетчики
        self.sber_count = 0
        self.sberp_count = 0

        # Для ограничения логирования
        self.last_zscore_print = None

        # Для переподключения
        self.reconnect_attempts = 0
        self.max_reconnect_attempts = 5

    async def run_backtest_analysis(self):
        """Запуск анализа бэктестинга после загрузки данных"""
        logger.info("Запуск анализа бэктестинга...")

        try:
            # Запускаем бэктест
            backtest_results = self.backtest_engine.run_backtest(
                sber_data=self.sber_history,
                sberp_data=self.sberp_history,
                threshold_z=THRESHOLD_Z,
                rolling_window=ROLLING_WINDOW
            )

            # Генерируем отчет
            report = self.performance_analyzer.generate_report(backtest_results)
            logger.info("\n" + report)

            # Визуализация
            if not backtest_results['data'].empty:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                results_dir = "data/results"
                os.makedirs(results_dir, exist_ok=True)

                # Сохраняем графики
                self.visualizer.plot_price_spread(
                    backtest_results['data'],
                    save_path=f"{results_dir}/price_spread_{timestamp}.png",
                    show=False
                )

                if backtest_results['portfolio_values']:
                    self.visualizer.plot_portfolio_performance(
                        backtest_results['portfolio_values'],
                        save_path=f"{results_dir}/portfolio_{timestamp}.png",
                        show=False
                    )

                    # ✅ Генерация презентации
                    presentation_path = f"{results_dir}/backtest_presentation_{timestamp}.pptx"

                    try:
                        # Получаем метрики из отчета или бэктеста
                        metrics = backtest_results.get('metrics', {})
                        if not metrics and hasattr(self.performance_analyzer, 'extract_metrics'):
                            metrics = self.performance_analyzer.extract_metrics(backtest_results)

                        # Генерируем презентацию
                        pres_path = DataVisualizer.generate_presentation(
                            backtest_results=backtest_results,
                            metrics=metrics,
                            presentation_path=presentation_path,
                            include_trades=True
                        )

                        if pres_path:
                            logger.info(f"✅ Презентация создана: {pres_path}")

                            # Отправляем уведомление в Telegram
                            try:
                                alert_msg = (
                                    f"📊 Презентация бэктеста готова!\n"
                                    f"• Файл: {os.path.basename(pres_path)}\n"
                                    f"• Размер: {os.path.getsize(pres_path) // 1024} KB\n"
                                    f"• Слайдов: 7 (метрики, графики, выводы)"
                                )
                                await self.executor.send_alert(alert_msg)
                            except Exception as e:
                                logger.error(f"Не удалось отправить уведомление: {e}")

                    except Exception as e:
                        logger.error(f"Ошибка создания презентации: {e}")

                # Интерактивный дашборд
                self.visualizer.create_interactive_dashboard(
                    backtest_results,
                    save_path=f"{results_dir}/dashboard_{timestamp}.html"
                )

            # Сохраняем результаты
            results_file = self.backtest_engine.save_results()

            # Отправляем отчет в Telegram
            try:
                summary = (
                    f"📊 Отчет бэктестинга\n"
                    f"Доходность: {backtest_results['metrics'].get('total_return', 0) * 100:.1f}%\n"
                    f"Сделок: {backtest_results['metrics'].get('num_trades', 0)}\n"
                    f"Win Rate: {backtest_results['metrics'].get('win_rate', 0) * 100:.1f}%\n"
                    f"Max Drawdown: {backtest_results['metrics'].get('max_drawdown', 0) * 100:.1f}%"
                )
                await self.executor.send_alert(summary)
            except Exception as e:
                logger.error(f"Не удалось отправить отчет в Telegram: {e}")

            return backtest_results

        except Exception as e:
            logger.error(f"Ошибка при бэктестинге: {e}")
            return None

    async def initialize(self):
        """Первоначальная загрузка истории и анализ"""
        logger.info("Инициализация бота...")

        # Проверяем Telegram
        try:
            await self.executor.send_alert("🤖 Sber Arbitrage Bot starting...")
            logger.info("Telegram connection: OK")
        except Exception as e:
            logger.warning(f"Telegram warning: {e}")

        # Загружаем исторические данные
        logger.info("Загрузка исторических данных...")
        async with AsyncClient(token=SANDBOX_TOKEN, target=INVEST_GRPC_API_SANDBOX) as client:
            logger.info(f"Загрузка SBER данных для {SBER_FIGI}...")
            self.sber_history = await load_historical_candles(client, SBER_FIGI, years=1)
            logger.info(f"Загрузка SBERP данных для {SBERP_FIGI}...")
            self.sberp_history = await load_historical_candles(client, SBERP_FIGI, years=1)

        if len(self.sber_history) < 100 or len(self.sberp_history) < 100:
            error_msg = f"⚠️ Недостаточно исторических данных! SBER: {len(self.sber_history)}, SBERP: {len(self.sberp_history)}"
            logger.error(error_msg)
            try:
                await self.executor.send_alert(error_msg)
            except:
                pass
            raise Exception("Insufficient historical data")

        logger.info(f"Загружено {len(self.sber_history)} SBER и {len(self.sberp_history)} SBERP свечей")

        # Запускаем анализ бэктестинга
        await self.run_backtest_analysis()

        # Рассчитываем начальный сигнал для реального времени
        if len(self.sber_history) >= ROLLING_WINDOW and len(self.sberp_history) >= ROLLING_WINDOW:
            sber_prices = [c["close"] for c in self.sber_history[-ROLLING_WINDOW * 2:]]
            sberp_prices = [c["close"] for c in self.sberp_history[-ROLLING_WINDOW * 2:]]

            signal_calc = StatisticalArbitrageSignal(sber_prices, sberp_prices)
            signal_calc.calculate_hedge_ratio()
            zscore_series = signal_calc.calculate_zscore(window=ROLLING_WINDOW)

            if not zscore_series.empty:
                current_z = zscore_series.iloc[-1]
                logger.info(f"Initial Z-Score: {current_z:.2f}")

                self.last_zscore_print = datetime.now() - timedelta(minutes=11)

    async def process_new_candle(self, figi: str, candle):
        """Обработка новой свечи с записью метрик"""
        candle_data = {
            "time": candle.time,
            "close": candle.close.units + candle.close.nano / 1e9
        }

        # Обновляем счетчики
        if figi == SBER_FIGI:
            self.sber_count += 1
        elif figi == SBERP_FIGI:
            self.sberp_count += 1

        # Сохраняем новую цену закрытия
        if figi == SBER_FIGI:
            self.sber_history.append(candle_data)
            self.sber_history = self.sber_history[-5000:]
            self.sber_updated = True
            self.last_sber_time = candle.time

        elif figi == SBERP_FIGI:
            self.sberp_history.append(candle_data)
            self.sberp_history = self.sberp_history[-5000:]
            self.sberp_updated = True
            self.last_sberp_time = candle.time

        # Если оба инструмента обновились
        if self.sber_updated and self.sberp_updated:
            self.sber_updated = False
            self.sberp_updated = False

            if (self.sber_count + self.sberp_count) % 40 == 0:
                logger.debug(f"Получено свечей: SBER={self.sber_count}, SBERP={self.sberp_count}")

            if len(self.sber_history) < ROLLING_WINDOW or len(self.sberp_history) < ROLLING_WINDOW:
                return

            min_length = min(len(self.sber_history), len(self.sberp_history))
            sber_prices = [c["close"] for c in self.sber_history[-min_length:]]
            sberp_prices = [c["close"] for c in self.sberp_history[-min_length:]]

            if len(sber_prices) < ROLLING_WINDOW or len(sberp_prices) < ROLLING_WINDOW:
                return

            # Расчет сигнала
            signal_calc = StatisticalArbitrageSignal(sber_prices, sberp_prices)
            signal_calc.calculate_hedge_ratio()
            zscore_series = signal_calc.calculate_zscore(window=ROLLING_WINDOW)

            if zscore_series.empty:
                return

            current_z = zscore_series.iloc[-1]

            # Определяем сигнал
            if current_z > THRESHOLD_Z:
                signal = -1
            elif current_z < -THRESHOLD_Z:
                signal = 1
            else:
                signal = 0

            # Логируем метрики
            self.metrics.record_signal(figi, current_z, signal)

            current_time = datetime.now()
            if self.last_zscore_print is None:
                self.last_zscore_print = current_time - timedelta(minutes=11)

            time_since_last_print = (current_time - self.last_zscore_print).total_seconds()

            if signal != self.last_signal or time_since_last_print > 600:
                log_msg = f"Z={current_z:.2f}, Signal={signal}"
                logger.signal(log_msg)
                self.last_zscore_print = current_time

            # Если сигнал изменился
            if signal != self.last_signal and signal != 0:
                self.last_signal = signal

                signal_text = {1: "BUY (Long SBERP / Short SBER)",
                               -1: "SELL (Short SBERP / Long SBER)",
                               0: "HOLD"}[signal]

                alert_msg = (
                    f"🚨 Новый сигнал!\n"
                    f"Пара: SBER/SBERP\n"
                    f"Z-Score: {current_z:.2f}\n"
                    f"Сигнал: {signal_text}\n"
                    f"Время: {datetime.now()}"
                )

                try:
                    await self.executor.send_alert(alert_msg)
                    logger.trade(f"Signal alert sent: {signal_text}")
                except Exception as e:
                    logger.error(f"Failed to send Telegram alert: {e}")

                # Записываем торговую операцию
                trade_data = {
                    'figi_pair': 'SBER/SBERP',
                    'signal': signal_text,
                    'zscore': current_z,
                    'price_sber': sber_prices[-1],
                    'price_sberp': sberp_prices[-1]
                }
                self.metrics.record_trade(trade_data)

    async def run_stream(self):
        """Запуск потока данных в реальном времени с переподключением"""
        logger.info("Запуск потока данных...")

        while self.reconnect_attempts < self.max_reconnect_attempts:
            try:
                async with AsyncClient(token=SANDBOX_TOKEN, target=INVEST_GRPC_API_SANDBOX) as client:
                    logger.info("Подключение к потоковым данным...")

                    # Сброс счетчика переподключений при успешном подключении
                    self.reconnect_attempts = 0

                    # Запуск потока без таймаута
                    await stream_candles(
                        client=client,
                        figi_list=[SBER_FIGI, SBERP_FIGI],
                        callback=self.process_new_candle
                    )

            except KeyboardInterrupt:
                logger.info("Поток данных остановлен пользователем")
                break
            except Exception as e:
                self.reconnect_attempts += 1
                logger.error(f"Ошибка в потоке данных ({self.reconnect_attempts}/{self.max_reconnect_attempts}): {e}")

                if self.reconnect_attempts >= self.max_reconnect_attempts:
                    logger.error("Достигнут лимит переподключений, остановка бота")
                    await self.executor.send_alert("🚨 Бот остановлен из-за ошибок подключения")
                    break

                # Ждем перед переподключением
                wait_time = min(30, 5 * self.reconnect_attempts)  # Экспоненциальная задержка
                logger.info(f"Переподключение через {wait_time} секунд...")
                await asyncio.sleep(wait_time)

    async def run(self):
        """Основной метод запуска бота"""
        try:
            await self.initialize()
            await self.run_stream()
        except KeyboardInterrupt:
            logger.info("Бот остановлен пользователем")
            await self.executor.send_alert("⏸️ Бот остановлен пользователем")
        except Exception as e:
            error_msg = f"🚨 Критическая ошибка бота: {e}"
            logger.error(error_msg)
            try:
                await self.executor.send_alert(error_msg)
            except Exception as te:
                logger.error(f"Не удалось отправить сообщение в Telegram: {te}")


async def main():
    bot = SberArbitrageBot()
    await bot.run()


if __name__ == "__main__":
    asyncio.run(main())