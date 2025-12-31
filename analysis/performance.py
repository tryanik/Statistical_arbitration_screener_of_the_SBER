import pandas as pd
import numpy as np
from datetime import datetime
import matplotlib.pyplot as plt
import seaborn as sns
from typing import Dict, List, Tuple


class PerformanceAnalyzer:
    """Анализатор производительности стратегии"""

    def __init__(self):
        self.metrics = {}

    def analyze_trades(self, trades: List[Dict]) -> Dict:
        """Анализ торговых операций"""

        if not trades:
            return {}

        df = pd.DataFrame(trades)

        # Фильтруем только закрытые сделки
        closed_trades = df[df['type'] == 'CLOSE'].copy()

        if closed_trades.empty:
            return {}

        # Базовые метрики
        total_pnl = closed_trades['pnl'].sum()
        avg_pnl = closed_trades['pnl'].mean()
        win_rate = (closed_trades['pnl'] > 0).mean()

        # Распределение P&L
        pnl_stats = {
            'min': closed_trades['pnl'].min(),
            'max': closed_trades['pnl'].max(),
            'std': closed_trades['pnl'].std(),
            'median': closed_trades['pnl'].median()
        }

        # Анализ последовательностей
        win_streak, loss_streak = self.calculate_streaks(closed_trades['pnl'])

        return {
            'total_trades': len(closed_trades),
            'total_pnl': total_pnl,
            'average_pnl': avg_pnl,
            'win_rate': win_rate,
            'pnl_statistics': pnl_stats,
            'max_win_streak': win_streak,
            'max_loss_streak': loss_streak
        }

    def calculate_streaks(self, pnl_series: pd.Series) -> Tuple[int, int]:
        """Расчет максимальных серий прибылей/убытков"""

        current_streak = 0
        max_win_streak = 0
        max_loss_streak = 0

        for pnl in pnl_series:
            if pnl > 0:
                current_streak = max(current_streak + 1, 1) if current_streak >= 0 else 1
                max_win_streak = max(max_win_streak, current_streak)
            elif pnl < 0:
                current_streak = min(current_streak - 1, -1) if current_streak <= 0 else -1
                max_loss_streak = max(max_loss_streak, abs(current_streak))

        return max_win_streak, max_loss_streak

    def generate_report(self, backtest_results: Dict) -> str:
        """Генерация текстового отчета"""

        metrics = backtest_results.get('metrics', {})

        report = [
            "=" * 50,
            "ОТЧЕТ О БЭКТЕСТИНГЕ СТРАТЕГИИ",
            "=" * 50,
            f"\nПараметры стратегии:",
            f"  • Порог Z-Score: {backtest_results.get('parameters', {}).get('threshold_z', 0)}",
            f"  • Окно расчета: {backtest_results.get('parameters', {}).get('rolling_window', 0)}",
            f"  • Начальный капитал: {backtest_results.get('parameters', {}).get('initial_capital', 0):,.0f} руб.",
            f"\nМетрики производительности:",
            f"  • Общая доходность: {metrics.get('total_return', 0) * 100:.2f}%",
            f"  • Максимальная просадка: {metrics.get('max_drawdown', 0) * 100:.2f}%",
            f"  • Коэффициент Шарпа: {metrics.get('sharpe_ratio', 0):.2f}",
            f"  • Количество сделок: {metrics.get('num_trades', 0)}",
            f"  • Процент прибыльных сделок: {metrics.get('win_rate', 0) * 100:.2f}%",
            f"\nДата генерации: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "=" * 50
        ]

        return "\n".join(report)