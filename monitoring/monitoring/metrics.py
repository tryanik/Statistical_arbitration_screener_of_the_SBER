from datetime import datetime, timedelta
from typing import Dict, List
import json
import os


class TradingMetrics:
    """Сбор и анализ метрик торговой системы"""

    def __init__(self, metrics_file: str = "data/results/metrics.json"):
        self.metrics_file = metrics_file
        self.metrics_data = self.load_metrics()

    def load_metrics(self) -> Dict:
        """Загрузка метрик из файла"""
        try:
            if os.path.exists(self.metrics_file):
                with open(self.metrics_file, 'r') as f:
                    return json.load(f)
        except:
            pass
        return {
            'daily_stats': {},
            'signals': [],
            'trades': [],
            'performance': {}
        }

    def save_metrics(self):
        """Сохранение метрик в файл"""
        os.makedirs(os.path.dirname(self.metrics_file), exist_ok=True)
        with open(self.metrics_file, 'w') as f:
            json.dump(self.metrics_data, f, indent=2, default=str)

    def record_signal(self, figi: str, zscore: float, signal: int, timestamp: datetime = None):
        """Запись торгового сигнала"""
        if timestamp is None:
            timestamp = datetime.now()

        signal_record = {
            'timestamp': timestamp.isoformat(),
            'figi': figi,
            'zscore': zscore,
            'signal': signal,
            'action': {1: 'BUY', -1: 'SELL', 0: 'HOLD'}[signal]
        }

        self.metrics_data['signals'].append(signal_record)

        # Ограничиваем историю последними 1000 сигналов
        if len(self.metrics_data['signals']) > 1000:
            self.metrics_data['signals'] = self.metrics_data['signals'][-1000:]

        self.save_metrics()

    def record_trade(self, trade_data: Dict):
        """Запись торговой операции"""
        trade_record = {
            'timestamp': datetime.now().isoformat(),
            **trade_data
        }

        self.metrics_data['trades'].append(trade_record)

        # Ограничиваем историю последними 500 сделок
        if len(self.metrics_data['trades']) > 500:
            self.metrics_data['trades'] = self.metrics_data['trades'][-500:]

        self.update_daily_stats(trade_record)
        self.save_metrics()

    def update_daily_stats(self, trade_record: Dict):
        """Обновление дневной статистики"""
        today = datetime.now().strftime('%Y-%m-%d')

        if today not in self.metrics_data['daily_stats']:
            self.metrics_data['daily_stats'][today] = {
                'trades': 0,
                'profit': 0,
                'loss': 0,
                'total_pnl': 0
            }

        stats = self.metrics_data['daily_stats'][today]
        stats['trades'] += 1

        pnl = trade_record.get('pnl', 0)
        stats['total_pnl'] += pnl

        if pnl > 0:
            stats['profit'] += 1
        elif pnl < 0:
            stats['loss'] += 1

    def get_daily_report(self) -> Dict:
        """Получение отчета за сегодня"""
        today = datetime.now().strftime('%Y-%m-%d')

        if today not in self.metrics_data['daily_stats']:
            return {}

        stats = self.metrics_data['daily_stats'][today]

        return {
            'date': today,
            'total_trades': stats['trades'],
            'profitable_trades': stats['profit'],
            'unprofitable_trades': stats['loss'],
            'win_rate': stats['profit'] / stats['trades'] if stats['trades'] > 0 else 0,
            'total_pnl': stats['total_pnl'],
            'avg_pnl': stats['total_pnl'] / stats['trades'] if stats['trades'] > 0 else 0
        }

    def get_performance_summary(self) -> Dict:
        """Сводка производительности"""
        trades = self.metrics_data.get('trades', [])

        if not trades:
            return {}

        profitable = sum(1 for t in trades if t.get('pnl', 0) > 0)
        total_pnl = sum(t.get('pnl', 0) for t in trades)

        return {
            'total_trades': len(trades),
            'profitable_trades': profitable,
            'win_rate': profitable / len(trades),
            'total_pnl': total_pnl,
            'avg_trade_pnl': total_pnl / len(trades) if trades else 0
        }