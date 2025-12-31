import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
import json
import os


class BacktestEngine:
    """Движок для бэктестинга стратегии статистического арбитража"""

    def __init__(self, initial_capital: float = 1000000):
        self.initial_capital = initial_capital
        self.results = {}

    def prepare_historical_data(self, sber_data: List[Dict], sberp_data: List[Dict]) -> pd.DataFrame:
        """Подготовка исторических данных для бэктестинга"""

        # Создаем DataFrame из исторических данных
        sber_df = pd.DataFrame(sber_data)
        sberp_df = pd.DataFrame(sberp_data)

        # Переименовываем колонки
        sber_df = sber_df.rename(columns={'time': 'timestamp', 'close': 'sber_price'})
        sberp_df = sberp_df.rename(columns={'time': 'timestamp', 'close': 'sberp_price'})

        # Объединяем данные
        merged_df = pd.merge(sber_df[['timestamp', 'sber_price']],
                             sberp_df[['timestamp', 'sberp_price']],
                             on='timestamp',
                             how='inner')

        # Сортируем по времени
        merged_df = merged_df.sort_values('timestamp').reset_index(drop=True)

        return merged_df

    def run_backtest(self,
                     sber_data: List[Dict],
                     sberp_data: List[Dict],
                     threshold_z: float = 2.0,
                     rolling_window: int = 60,
                     hedge_ratio: float = None) -> Dict:
        """Запуск бэктестинга стратегии"""

        print("🔍 Запуск бэктестинга стратегии...")

        # Подготовка данных
        data = self.prepare_historical_data(sber_data, sberp_data)

        # Расчет спреда
        if hedge_ratio is None:
            # Рассчитываем коэффициент хеджирования через линейную регрессию
            X = np.column_stack([np.ones(len(data)), data['sber_price'].values])
            y = data['sberp_price'].values
            beta = np.linalg.lstsq(X, y, rcond=None)[0]
            hedge_ratio = beta[1]

        data['spread'] = data['sberp_price'] - hedge_ratio * data['sber_price']

        # Расчет Z-Score
        data['spread_mean'] = data['spread'].rolling(window=rolling_window).mean()
        data['spread_std'] = data['spread'].rolling(window=rolling_window).std()
        data['zscore'] = (data['spread'] - data['spread_mean']) / data['spread_std']

        # Генерация торговых сигналов
        data['signal'] = 0
        data.loc[data['zscore'] > threshold_z, 'signal'] = -1  # Продажа спреда
        data.loc[data['zscore'] < -threshold_z, 'signal'] = 1  # Покупка спреда
        data.loc[data['zscore'].abs() < 0.5, 'signal'] = 0  # Выход из позиции

        # Симуляция торговли
        position = 0
        trades = []
        capital = self.initial_capital
        portfolio_values = []

        for i in range(rolling_window, len(data)):
            current_signal = data.iloc[i]['signal']

            # Если сигнал изменился
            if current_signal != position:
                if position != 0:  # Закрытие позиции
                    pnl = self.calculate_pnl(data.iloc[i], data.iloc[i - 1], position)
                    capital += pnl

                    trades.append({
                        'timestamp': data.iloc[i]['timestamp'],
                        'type': 'CLOSE',
                        'pnl': pnl,
                        'capital': capital
                    })

                if current_signal != 0:  # Открытие новой позиции
                    trades.append({
                        'timestamp': data.iloc[i]['timestamp'],
                        'type': 'OPEN',
                        'signal': current_signal,
                        'capital': capital
                    })

                position = current_signal

            # Расчет текущей стоимости портфеля
            if position != 0:
                pnl = self.calculate_pnl(data.iloc[i], data.iloc[i - 1], position)
                portfolio_value = capital + pnl
            else:
                portfolio_value = capital

            portfolio_values.append({
                'timestamp': data.iloc[i]['timestamp'],
                'portfolio_value': portfolio_value,
                'zscore': data.iloc[i]['zscore'],
                'position': position
            })

        # Расчет метрик
        metrics = self.calculate_metrics(portfolio_values, trades)

        # Сохранение результатов
        self.results = {
            'data': data,
            'trades': trades,
            'portfolio_values': portfolio_values,
            'metrics': metrics,
            'parameters': {
                'threshold_z': threshold_z,
                'rolling_window': rolling_window,
                'hedge_ratio': hedge_ratio,
                'initial_capital': self.initial_capital
            }
        }

        return self.results

    def calculate_pnl(self, current_row, prev_row, position) -> float:
        """Расчет P&L для позиции"""
        # Упрощенный расчет P&L (без комиссий)
        sber_return = (current_row['sber_price'] - prev_row['sber_price']) / prev_row['sber_price']
        sberp_return = (current_row['sberp_price'] - prev_row['sberp_price']) / prev_row['sberp_price']

        if position == 1:  # Long SBERP / Short SBER
            return (sberp_return - sber_return) * 10000  # Условный размер позиции
        elif position == -1:  # Short SBERP / Long SBER
            return (sber_return - sberp_return) * 10000

        return 0

    def calculate_metrics(self, portfolio_values: List, trades: List) -> Dict:
        """Расчет метрик производительности"""

        if not portfolio_values:
            return {}

        df = pd.DataFrame(portfolio_values)

        # Общий возврат
        total_return = (df['portfolio_value'].iloc[-1] - self.initial_capital) / self.initial_capital

        # Максимальная просадка
        df['peak'] = df['portfolio_value'].cummax()
        df['drawdown'] = (df['portfolio_value'] - df['peak']) / df['peak']
        max_drawdown = df['drawdown'].min()

        # Sharpe Ratio (упрощенный)
        returns = df['portfolio_value'].pct_change().dropna()
        sharpe_ratio = returns.mean() / returns.std() * np.sqrt(252) if len(returns) > 1 else 0

        # Количество сделок
        num_trades = len([t for t in trades if t['type'] == 'CLOSE'])

        # Процент прибыльных сделок
        profitable_trades = len([t for t in trades if t.get('pnl', 0) > 0])
        win_rate = profitable_trades / num_trades if num_trades > 0 else 0

        return {
            'total_return': total_return,
            'max_drawdown': max_drawdown,
            'sharpe_ratio': sharpe_ratio,
            'num_trades': num_trades,
            'win_rate': win_rate
        }

    def save_results(self, filename: str = None):
        """Сохранение результатов бэктестинга"""

        if not filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'backtest_results_{timestamp}.json'

        # Создаем директорию если не существует
        os.makedirs('data/results', exist_ok=True)
        filepath = os.path.join('data/results', filename)

        # Сохраняем результаты
        with open(filepath, 'w') as f:
            # Конвертируем данные в JSON-сериализуемый формат
            save_data = {
                'metrics': self.results.get('metrics', {}),
                'parameters': self.results.get('parameters', {}),
                'trades': self.results.get('trades', []),
                'portfolio_summary': {
                    'initial_value': self.initial_capital,
                    'final_value': self.results.get('portfolio_values', [{}])[-1].get('portfolio_value',
                                                                                      0) if self.results.get(
                        'portfolio_values') else 0
                }
            }
            json.dump(save_data, f, indent=2, default=str)

        print(f"✅ Результаты сохранены в {filepath}")

        return filepath