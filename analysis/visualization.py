from typing import List, Dict, Optional, Union
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib import style
import seaborn as sns
from datetime import datetime
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os
import io
import tempfile
from pathlib import Path

# Опциональный импорт для работы с презентациями
try:
    from pptx import Presentation
    from pptx.util import Inches, Pt, Cm
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

    PPTX_AVAILABLE = True
except ImportError:
    PPTX_AVAILABLE = False
    print("Внимание: библиотека python-pptx не установлена. Установите её для создания презентаций.")

style.use('seaborn-v0_8-darkgrid')
sns.set_palette("husl")


class DataVisualizer:
    """Класс для визуализации данных и результатов с поддержкой презентаций"""

    @staticmethod
    def plot_price_spread(backtest_data: pd.DataFrame, save_path: str = None,
                          show: bool = True, figsize: tuple = (15, 10)):
        """Визуализация цен и спреда"""
        fig, axes = plt.subplots(3, 1, figsize=figsize, height_ratios=[2, 1, 1])

        if backtest_data.empty:
            print("Нет данных для визуализации")
            return fig

        # График цен
        axes[0].plot(backtest_data['timestamp'], backtest_data['sber_price'],
                     label='SBER', alpha=0.7, linewidth=1.5)
        axes[0].plot(backtest_data['timestamp'], backtest_data['sberp_price'],
                     label='SBERP', alpha=0.7, linewidth=1.5)
        axes[0].set_title('Динамика цен SBER и SBERP', fontsize=14, fontweight='bold')
        axes[0].set_ylabel('Цена, руб.', fontsize=12)
        axes[0].legend()
        axes[0].grid(True, alpha=0.3)
        axes[0].tick_params(axis='both', labelsize=10)

        # График спреда
        axes[1].plot(backtest_data['timestamp'], backtest_data['spread'],
                     label='Спред', color='green', alpha=0.7, linewidth=1.5)
        axes[1].axhline(y=0, color='red', linestyle='--', alpha=0.5)
        axes[1].fill_between(backtest_data['timestamp'],
                             backtest_data['spread'],
                             0,
                             where=(backtest_data['spread'] > 0),
                             color='green', alpha=0.2)
        axes[1].fill_between(backtest_data['timestamp'],
                             backtest_data['spread'],
                             0,
                             where=(backtest_data['spread'] < 0),
                             color='red', alpha=0.2)
        axes[1].set_title('Динамика спреда SBERP - SBER', fontsize=14, fontweight='bold')
        axes[1].set_ylabel('Спред', fontsize=12)
        axes[1].grid(True, alpha=0.3)
        axes[1].tick_params(axis='both', labelsize=10)

        # График Z-Score
        axes[2].plot(backtest_data['timestamp'], backtest_data['zscore'],
                     label='Z-Score', color='purple', linewidth=1.5)
        axes[2].axhline(y=2, color='red', linestyle='--', alpha=0.5, label='Верхний порог')
        axes[2].axhline(y=-2, color='green', linestyle='--', alpha=0.5, label='Нижний порог')
        axes[2].axhline(y=0, color='black', linestyle='-', alpha=0.3)
        axes[2].fill_between(backtest_data['timestamp'],
                             backtest_data['zscore'],
                             2,
                             where=(backtest_data['zscore'] > 2),
                             color='red', alpha=0.2, label='Сигнал SELL')
        axes[2].fill_between(backtest_data['timestamp'],
                             backtest_data['zscore'],
                             -2,
                             where=(backtest_data['zscore'] < -2),
                             color='green', alpha=0.2, label='Сигнал BUY')
        axes[2].set_title('Z-Score спреда с торговыми сигналами', fontsize=14, fontweight='bold')
        axes[2].set_xlabel('Время', fontsize=12)
        axes[2].set_ylabel('Z-Score', fontsize=12)
        axes[2].legend(loc='upper right', fontsize=10)
        axes[2].grid(True, alpha=0.3)
        axes[2].tick_params(axis='both', labelsize=10)

        # Форматирование оси времени
        date_format = '%d.%m.%Y %H:%M' if len(backtest_data) > 100 else '%H:%M'
        for ax in axes:
            ax.xaxis.set_major_formatter(mdates.DateFormatter(date_format))
            if len(backtest_data) > 100:
                ax.xaxis.set_major_locator(mdates.DayLocator(interval=max(1, len(backtest_data) // 20)))
            else:
                ax.xaxis.set_major_locator(mdates.HourLocator(interval=2))
            plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right')

        plt.tight_layout()

        if save_path:
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"📊 График сохранен: {save_path}")

        if show:
            plt.show()
        else:
            plt.close(fig)

        return fig

    @staticmethod
    def plot_portfolio_performance(portfolio_values: List[Dict], save_path: str = None,
                                   show: bool = True, figsize: tuple = (15, 8)):
        """Визуализация производительности портфеля"""
        if not portfolio_values:
            print("Нет данных для визуализации")
            return None

        df = pd.DataFrame(portfolio_values)

        fig, axes = plt.subplots(2, 1, figsize=figsize, height_ratios=[2, 1])

        # График стоимости портфеля
        axes[0].plot(df['timestamp'], df['portfolio_value'],
                     label='Стоимость портфеля', linewidth=2, color='blue')
        axes[0].fill_between(df['timestamp'],
                             df['portfolio_value'],
                             df['portfolio_value'].min(),
                             alpha=0.2, color='blue')

        # Отметки для сделок
        if 'trades' in df.columns and not df['trades'].isna().all():
            trade_points = df[df['trades'] != 0]
            colors = ['green' if t > 0 else 'red' for t in trade_points['trades']]
            axes[0].scatter(trade_points['timestamp'], trade_points['portfolio_value'],
                            color=colors, s=50, zorder=5, alpha=0.7, label='Торговые точки')

        axes[0].set_title('Динамика стоимости портфеля', fontsize=14, fontweight='bold')
        axes[0].set_ylabel('Стоимость, руб.', fontsize=12)
        axes[0].legend(loc='upper left', fontsize=10)
        axes[0].grid(True, alpha=0.3)
        axes[0].tick_params(axis='both', labelsize=10)

        # График позиций и Z-Score
        ax2 = axes[1].twinx()

        # Z-Score
        line1 = axes[1].plot(df['timestamp'], df['zscore'],
                             label='Z-Score', color='purple', alpha=0.7, linewidth=1.5)
        axes[1].axhline(y=2, color='red', linestyle='--', alpha=0.5, linewidth=1)
        axes[1].axhline(y=-2, color='green', linestyle='--', alpha=0.5, linewidth=1)
        axes[1].axhline(y=0, color='black', linestyle='-', alpha=0.3, linewidth=0.5)
        axes[1].set_ylabel('Z-Score', fontsize=12)
        axes[1].set_ylim([df['zscore'].min() * 1.1, df['zscore'].max() * 1.1])

        # Позиции
        if 'position' in df.columns:
            df['position_scaled'] = df['position'] * abs(df['zscore'].max()) * 0.3
            line2 = ax2.fill_between(df['timestamp'], 0, df['position_scaled'],
                                     where=(df['position'] > 0),
                                     color='green', alpha=0.3, label='Long позиция')
            line3 = ax2.fill_between(df['timestamp'], 0, df['position_scaled'],
                                     where=(df['position'] < 0),
                                     color='red', alpha=0.3, label='Short позиция')
            ax2.set_ylabel('Позиция', fontsize=12)
            ax2.set_ylim([df['position_scaled'].min() * 1.1, df['position_scaled'].max() * 1.1])

        axes[1].set_title('Z-Score и торговые позиции', fontsize=14, fontweight='bold')
        axes[1].set_xlabel('Время', fontsize=12)
        axes[1].grid(True, alpha=0.3)
        axes[1].tick_params(axis='both', labelsize=10)

        # Объединение легенд
        lines = line1
        labels = [l.get_label() for l in lines]
        axes[1].legend(lines, labels, loc='upper left', fontsize=10)

        # Форматирование времени
        date_format = '%d.%m.%Y' if len(df) > 100 else '%H:%M'
        for ax in [axes[0], axes[1]]:
            ax.xaxis.set_major_formatter(mdates.DateFormatter(date_format))
            if len(df) > 100:
                ax.xaxis.set_major_locator(mdates.DayLocator(interval=max(1, len(df) // 20)))
            else:
                ax.xaxis.set_major_locator(mdates.HourLocator(interval=2))
            plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right')

        plt.tight_layout()

        if save_path:
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            plt.savefig(save_path, dpi=300, bbox_inches='tight')

        if show:
            plt.show()
        else:
            plt.close(fig)

        return fig

    @staticmethod
    def plot_trades_distribution(trades_data: List[Dict], save_path: str = None,
                                 show: bool = True, figsize: tuple = (12, 6)):
        """Визуализация распределения сделок по времени и результату"""
        if not trades_data:
            print("Нет данных о сделках")
            return None

        df_trades = pd.DataFrame(trades_data)
        df_trades['timestamp'] = pd.to_datetime(df_trades['timestamp'])

        fig, axes = plt.subplots(1, 2, figsize=figsize)

        # Распределение по часам
        df_trades['hour'] = df_trades['timestamp'].dt.hour
        trade_counts = df_trades['hour'].value_counts().sort_index()

        axes[0].bar(trade_counts.index, trade_counts.values, alpha=0.7, color='steelblue')
        axes[0].set_title('Распределение сделок по часам', fontsize=14, fontweight='bold')
        axes[0].set_xlabel('Час дня', fontsize=12)
        axes[0].set_ylabel('Количество сделок', fontsize=12)
        axes[0].grid(True, alpha=0.3, axis='y')
        axes[0].set_xticks(range(0, 24, 3))

        # Распределение PnL
        if 'pnl' in df_trades.columns:
            profitable = df_trades[df_trades['pnl'] > 0]
            losing = df_trades[df_trades['pnl'] <= 0]

            colors = ['lightgreen', 'lightcoral']
            labels = [f'Прибыльные ({len(profitable)})', f'Убыточные ({len(losing)})']
            sizes = [len(profitable), len(losing)]

            if sum(sizes) > 0:
                axes[1].pie(sizes, labels=labels, colors=colors, autopct='%1.1f%%',
                            startangle=90, textprops={'fontsize': 11})
                axes[1].set_title('Распределение по результату', fontsize=14, fontweight='bold')

        plt.tight_layout()

        if save_path:
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            plt.savefig(save_path, dpi=300, bbox_inches='tight')

        if show:
            plt.show()
        else:
            plt.close(fig)

        return fig

    @staticmethod
    def create_interactive_dashboard(backtest_results: Dict, save_path: str = None):
        """Создание интерактивной дашборда с Plotly"""
        data = backtest_results.get('data', pd.DataFrame())
        portfolio = pd.DataFrame(backtest_results.get('portfolio_values', []))

        if data.empty or portfolio.empty:
            print("Недостаточно данных для создания дашборда")
            return None

        # Создаем subplots
        fig = make_subplots(
            rows=4, cols=1,
            subplot_titles=('Цены SBER/SBERP', 'Спред', 'Z-Score', 'Стоимость портфеля'),
            vertical_spacing=0.08,
            row_heights=[0.25, 0.2, 0.2, 0.35]
        )

        # 1. Цены
        fig.add_trace(
            go.Scatter(x=data['timestamp'], y=data['sber_price'],
                       name='SBER', line=dict(color='blue', width=1.5),
                       hovertemplate='<b>SBER</b><br>Время: %{x}<br>Цена: %{y:.2f} руб.<extra></extra>'),
            row=1, col=1
        )
        fig.add_trace(
            go.Scatter(x=data['timestamp'], y=data['sberp_price'],
                       name='SBERP', line=dict(color='red', width=1.5),
                       hovertemplate='<b>SBERP</b><br>Время: %{x}<br>Цена: %{y:.2f} руб.<extra></extra>'),
            row=1, col=1
        )

        # 2. Спред
        fig.add_trace(
            go.Scatter(x=data['timestamp'], y=data['spread'],
                       name='Спред', line=dict(color='green', width=1.5),
                       hovertemplate='<b>Спред</b><br>Время: %{x}<br>Значение: %{y:.4f}<extra></extra>'),
            row=2, col=1
        )

        # 3. Z-Score
        fig.add_trace(
            go.Scatter(x=data['timestamp'], y=data['zscore'],
                       name='Z-Score', line=dict(color='purple', width=1.5),
                       hovertemplate='<b>Z-Score</b><br>Время: %{x}<br>Значение: %{y:.2f}<extra></extra>'),
            row=3, col=1
        )
        fig.add_hline(y=2, line_dash="dash", line_color="red", row=3, col=1,
                      annotation_text="Верхний порог", annotation_position="top left")
        fig.add_hline(y=-2, line_dash="dash", line_color="green", row=3, col=1,
                      annotation_text="Нижний порог", annotation_position="bottom left")

        # 4. Портфель
        fig.add_trace(
            go.Scatter(x=portfolio['timestamp'], y=portfolio['portfolio_value'],
                       name='Портфель', line=dict(color='orange', width=2),
                       hovertemplate='<b>Портфель</b><br>Время: %{x}<br>Стоимость: %{y:.0f} руб.<extra></extra>'),
            row=4, col=1
        )

        # Настройка layout
        fig.update_layout(
            height=1000,
            showlegend=True,
            title_text="Дашборд анализа статистического арбитража SBER/SBERP",
            title_font_size=20,
            hovermode='x unified'
        )

        # Настройка осей
        fig.update_xaxes(title_text="Время", row=4, col=1)
        fig.update_yaxes(title_text="Цена, руб.", row=1, col=1)
        fig.update_yaxes(title_text="Спред", row=2, col=1)
        fig.update_yaxes(title_text="Z-Score", row=3, col=1)
        fig.update_yaxes(title_text="Стоимость, руб.", row=4, col=1)

        if save_path:
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            fig.write_html(save_path)
            print(f"📈 Интерактивный дашборд сохранен: {save_path}")

        return fig

    @classmethod
    def generate_presentation(cls, backtest_results: Dict, metrics: Dict,
                              presentation_path: str = None,
                              include_trades: bool = True):
        """
        Генерация PowerPoint презентации с результатами бэктеста

        Args:
            backtest_results: Результаты бэктеста
            metrics: Метрики производительности
            presentation_path: Путь для сохранения презентации
            include_trades: Включать ли анализ сделок
        """
        if not PPTX_AVAILABLE:
            print("❌ Для создания презентации требуется установить python-pptx")
            print("   Установите: pip install python-pptx")
            return None

        if presentation_path is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            presentation_path = f"data/results/backtest_presentation_{timestamp}.pptx"

        # Создаем директорию если нужно
        os.makedirs(os.path.dirname(presentation_path), exist_ok=True)

        # Создаем временную директорию для графиков
        temp_dir = tempfile.mkdtemp()
        try:
            # Создаем презентацию
            prs = Presentation()

            # 1. ТИТУЛЬНЫЙ СЛАЙД
            title_slide = prs.slide_layouts[0]
            slide = prs.slides.add_slide(title_slide)
            title = slide.shapes.title
            subtitle = slide.placeholders[1]

            title.text = "Отчет по бэктестингу\nСтатистический арбитраж SBER/SBERP"
            title.text_frame.paragraphs[0].font.size = Pt(32)
            title.text_frame.paragraphs[0].font.bold = True

            period = "Неизвестный период"
            if backtest_results.get('data') is not None and not backtest_results['data'].empty:
                data = backtest_results['data']
                start_date = data['timestamp'].min().strftime('%d.%m.%Y')
                end_date = data['timestamp'].max().strftime('%d.%m.%Y')
                period = f"Период: {start_date} - {end_date}"

            subtitle.text = f"{period}\nСгенерировано: {datetime.now().strftime('%d.%m.%Y %H:%M')}"
            subtitle.text_frame.paragraphs[0].font.size = Pt(18)

            # 2. СЛАЙД С КЛЮЧЕВЫМИ МЕТРИКАМИ
            cls._add_metrics_slide(prs, metrics)

            # 3. СЛАЙД С ГРАФИКОМ ЦЕН И СПРЕДА
            if backtest_results.get('data') is not None:
                price_spread_path = os.path.join(temp_dir, 'price_spread.png')
                cls.plot_price_spread(
                    backtest_results['data'],
                    save_path=price_spread_path,
                    show=False,
                    figsize=(10, 8)
                )
                cls._add_chart_slide(
                    prs,
                    "Динамика цен и спреда SBER/SBERP",
                    price_spread_path,
                    "Рис. 1: Цены SBER и SBERP с отображением спреда и Z-Score"
                )

            # 4. СЛАЙД С ГРАФИКОМ ПОРТФЕЛЯ
            if backtest_results.get('portfolio_values'):
                portfolio_path = os.path.join(temp_dir, 'portfolio.png')
                cls.plot_portfolio_performance(
                    backtest_results['portfolio_values'],
                    save_path=portfolio_path,
                    show=False,
                    figsize=(10, 6)
                )
                cls._add_chart_slide(
                    prs,
                    "Динамика стоимости портфеля",
                    portfolio_path,
                    "Рис. 2: Изменение стоимости портфеля с торговыми сигналами"
                )

            # 5. СЛАЙД С АНАЛИЗОМ СДЕЛОК (если есть данные)
            if include_trades and backtest_results.get('trades'):
                trades_path = os.path.join(temp_dir, 'trades_analysis.png')
                cls.plot_trades_distribution(
                    backtest_results['trades'],
                    save_path=trades_path,
                    show=False,
                    figsize=(10, 5)
                )
                cls._add_chart_slide(
                    prs,
                    "Анализ торговых операций",
                    trades_path,
                    "Рис. 3: Распределение сделок по времени и результату"
                )

            # 6. СЛАЙД С ВЫВОДАМИ И РЕКОМЕНДАЦИЯМИ
            cls._add_conclusions_slide(prs, metrics)

            # 7. СЛАЙД С ТЕХНИЧЕСКИМИ ДЕТАЛЯМИ
            cls._add_technical_details_slide(prs, backtest_results)

            # Сохраняем презентацию
            prs.save(presentation_path)
            print(f"✅ Презентация сохранена: {presentation_path}")

            return presentation_path

        except Exception as e:
            print(f"❌ Ошибка при создании презентации: {e}")
            import traceback
            traceback.print_exc()
            return None
        finally:
            # Очищаем временные файлы
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)

    @staticmethod
    def _add_metrics_slide(prs, metrics: Dict):
        """Добавляет слайд с ключевыми метриками"""
        slide_layout = prs.slide_layouts[1]  # Заголовок и содержимое
        slide = prs.slides.add_slide(slide_layout)
        title = slide.shapes.title
        title.text = "Ключевые метрики производительности"
        title.text_frame.paragraphs[0].font.size = Pt(28)
        title.text_frame.paragraphs[0].font.bold = True

        content = slide.placeholders[1]
        tf = content.text_frame
        tf.clear()

        # Определяем метрики для отображения
        metric_groups = {
            "Доходность": [
                ('total_return', 'Общая доходность', 'percent'),
                ('annual_return', 'Годовая доходность', 'percent'),
                ('sharpe_ratio', 'Коэффициент Шарпа', 'decimal'),
            ],
            "Риски": [
                ('max_drawdown', 'Максимальная просадка', 'percent'),
                ('volatility', 'Волатильность', 'percent'),
                ('sortino_ratio', 'Коэффициент Сортино', 'decimal'),
            ],
            "Торговые метрики": [
                ('num_trades', 'Количество сделок', 'integer'),
                ('win_rate', 'Win Rate', 'percent'),
                ('profit_factor', 'Profit Factor', 'decimal'),
                ('avg_trade', 'Средняя сделка', 'percent'),
            ]
        }

        for group_name, group_metrics in metric_groups.items():
            # Добавляем заголовок группы
            p = tf.add_paragraph()
            p.text = f"\n{group_name}:"
            p.font.size = Pt(16)
            p.font.bold = True
            p.font.color.rgb = RGBColor(0, 32, 96)  # Темно-синий

            for metric_key, metric_name, metric_type in group_metrics:
                if metric_key in metrics:
                    value = metrics[metric_key]

                    # Форматируем значение
                    if metric_type == 'percent':
                        formatted_value = f"{value * 100:.2f}%" if abs(value) < 100 else f"{value:.0f}%"
                    elif metric_type == 'decimal':
                        formatted_value = f"{value:.2f}"
                    else:  # integer
                        formatted_value = f"{value:.0f}"

                    # Добавляем метрику
                    p = tf.add_paragraph()
                    p.text = f"  • {metric_name}: {formatted_value}"
                    p.font.size = Pt(14)
                    p.level = 1

                    # Раскрашиваем в зависимости от значения
                    if metric_key in ['total_return', 'win_rate', 'profit_factor']:
                        if (metric_key == 'total_return' and value > 0) or \
                                (metric_key == 'win_rate' and value > 0.5) or \
                                (metric_key == 'profit_factor' and value > 1.5):
                            p.font.color.rgb = RGBColor(0, 128, 0)  # Зеленый
                        elif value < 0 or (metric_key == 'win_rate' and value < 0.4):
                            p.font.color.rgb = RGBColor(255, 0, 0)  # Красный

    @staticmethod
    def _add_chart_slide(prs, title_text: str, chart_path: str, caption: str = None):
        """Добавляет слайд с графиком"""
        # Проверяем существование файла
        if not os.path.exists(chart_path):
            print(f"Файл графика не найден: {chart_path}")
            return

        # Создаем пустой слайд
        blank_slide_layout = prs.slide_layouts[6]
        slide = prs.slides.add_slide(blank_slide_layout)

        # Добавляем заголовок
        left = Cm(1)
        top = Cm(0.5)
        width = Cm(23)
        height = Cm(2)

        title_box = slide.shapes.add_textbox(left, top, width, height)
        title_frame = title_box.text_frame
        title_frame.text = title_text
        title_frame.paragraphs[0].font.size = Pt(24)
        title_frame.paragraphs[0].font.bold = True
        title_frame.paragraphs[0].alignment = PP_ALIGN.CENTER

        # Добавляем график
        img_left = Cm(1)
        img_top = Cm(3)
        img_width = Cm(23)

        slide.shapes.add_picture(chart_path, img_left, img_top, width=img_width)

        # Добавляем подпись если нужно
        if caption:
            caption_top = Cm(18)
            caption_height = Cm(1.5)

            caption_box = slide.shapes.add_textbox(left, caption_top, width, caption_height)
            caption_frame = caption_box.text_frame
            caption_frame.text = caption
            caption_frame.paragraphs[0].font.size = Pt(10)
            caption_frame.paragraphs[0].font.italic = True
            caption_frame.paragraphs[0].alignment = PP_ALIGN.CENTER

    @staticmethod
    def _add_conclusions_slide(prs, metrics: Dict):
        """Добавляет слайд с выводами и рекомендациями"""
        slide_layout = prs.slide_layouts[1]
        slide = prs.slides.add_slide(slide_layout)
        title = slide.shapes.title
        title.text = "Выводы и рекомендации"
        title.text_frame.paragraphs[0].font.size = Pt(28)
        title.text_frame.paragraphs[0].font.bold = True

        content = slide.placeholders[1]
        tf = content.text_frame
        tf.clear()

        conclusions = []

        # Анализируем метрики для формирования выводов
        total_return = metrics.get('total_return', 0)
        win_rate = metrics.get('win_rate', 0)
        max_drawdown = abs(metrics.get('max_drawdown', 0))
        sharpe_ratio = metrics.get('sharpe_ratio', 0)
        num_trades = metrics.get('num_trades', 0)

        # Оценка доходности
        if total_return > 0.2:
            conclusions.append("✅ Стратегия показывает высокую доходность (>20%)")
        elif total_return > 0.1:
            conclusions.append("⚠️ Стратегия умеренно прибыльна (10-20%)")
        elif total_return > 0:
            conclusions.append("⚠️ Низкая доходность (<10%), требуется оптимизация параметров")
        else:
            conclusions.append("❌ Стратегия убыточна на тестовом периоде")

        # Оценка Win Rate
        if win_rate > 0.65:
            conclusions.append("✅ Отличный Win Rate (>65%), высокая предсказательная сила")
        elif win_rate > 0.55:
            conclusions.append("✓ Хороший Win Rate (55-65%)")
        elif win_rate > 0.5:
            conclusions.append("⚠️ Win Rate на грани (50-55%), рекомендуется улучшение")
        else:
            conclusions.append("❌ Низкий Win Rate (<50%), стратегия нуждается в доработке")

        # Оценка рисков
        if max_drawdown < 0.1:
            conclusions.append("✅ Низкая просадка (<10%), отличное управление рисками")
        elif max_drawdown < 0.15:
            conclusions.append("⚠️ Умеренная просадка (10-15%), допустимый уровень риска")
        elif max_drawdown < 0.2:
            conclusions.append("⚠️ Высокая просадка (15-20%), требуется снижение рисков")
        else:
            conclusions.append("❌ Критическая просадка (>20%), неприемлемый уровень риска")

        # Оценка эффективности (Sharpe)
        if sharpe_ratio > 1.5:
            conclusions.append("✅ Отличное соотношение доходности к риску (Sharpe > 1.5)")
        elif sharpe_ratio > 1.0:
            conclusions.append("✓ Хороший Sharpe Ratio (1.0-1.5)")
        elif sharpe_ratio > 0.5:
            conclusions.append("⚠️ Удовлетворительный Sharpe (0.5-1.0)")
        else:
            conclusions.append("❌ Низкая эффективность (Sharpe < 0.5)")

        # Оценка частоты торгов
        if 10 <= num_trades <= 50:
            conclusions.append("✅ Оптимальная частота сделок")
        elif num_trades > 100:
            conclusions.append("⚠️ Слишком частые сделки, высокие транзакционные издержки")
        elif num_trades < 5:
            conclusions.append("⚠️ Слишком редкие сделки, недостаточная активность")

        # Добавляем выводы на слайд
        for conclusion in conclusions:
            p = tf.add_paragraph()
            p.text = conclusion
            p.font.size = Pt(14)
            p.space_after = Pt(6)

            # Раскрашиваем в зависимости от типа вывода
            if conclusion.startswith("✅"):
                p.font.color.rgb = RGBColor(0, 128, 0)
            elif conclusion.startswith("✓"):
                p.font.color.rgb = RGBColor(0, 176, 80)
            elif conclusion.startswith("⚠️"):
                p.font.color.rgb = RGBColor(255, 140, 0)
            elif conclusion.startswith("❌"):
                p.font.color.rgb = RGBColor(255, 0, 0)

    @staticmethod
    def _add_technical_details_slide(prs, backtest_results: Dict):
        """Добавляет слайд с техническими деталями тестирования"""
        slide_layout = prs.slide_layouts[1]
        slide = prs.slides.add_slide(slide_layout)
        title = slide.shapes.title
        title.text = "Технические детали тестирования"
        title.text_frame.paragraphs[0].font.size = Pt(28)
        title.text_frame.paragraphs[0].font.bold = True

        content = slide.placeholders[1]
        tf = content.text_frame
        tf.clear()

        # Параметры стратегии
        p = tf.add_paragraph()
        p.text = "Параметры стратегии:"
        p.font.size = Pt(16)
        p.font.bold = True

        params = backtest_results.get('parameters', {})
        default_params = {
            'threshold_z': 2.0,
            'rolling_window': 100,
            'commission': 0.0003,
            'initial_capital': 1000000
        }

        actual_params = {**default_params, **params}

        for key, value in actual_params.items():
            p = tf.add_paragraph()
            p.text = f"  • {key}: {value}"
            p.font.size = Pt(12)
            p.level = 1

        # Информация о данных
        p = tf.add_paragraph()
        p.text = "\nДанные тестирования:"
        p.font.size = Pt(16)
        p.font.bold = True

        if backtest_results.get('data') is not None:
            data = backtest_results['data']
            p = tf.add_paragraph()
            p.text = f"  • Период: {data['timestamp'].min().strftime('%d.%m.%Y')} - {data['timestamp'].max().strftime('%d.%m.%Y')}"
            p.font.size = Pt(12)
            p.level = 1

            p = tf.add_paragraph()
            p.text = f"  • Количество наблюдений: {len(data):,}"
            p.font.size = Pt(12)
            p.level = 1

        # Информация о реализации
        p = tf.add_paragraph()
        p.text = "\nРеализация:"
        p.font.size = Pt(16)
        p.font.bold = True

        p = tf.add_paragraph()
        p.text = "  • Алгоритм: Статистический арбитраж на основе Z-Score"
        p.font.size = Pt(12)
        p.level = 1

        p = tf.add_paragraph()
        p.text = "  • Пара: SBER (обыкновенные) / SBERP (привилегированные)"
        p.font.size = Pt(12)
        p.level = 1

        p = tf.add_paragraph()
        p.text = "  • Сигналы: Long SBERP / Short SBER при Z < -2, Short SBERP / Long SBER при Z > 2"
        p.font.size = Pt(12)
        p.level = 1

    @staticmethod
    def save_figure_for_presentation(fig, save_path: str, dpi: int = 300):
        """Сохраняет график в формате, подходящем для презентации"""
        if fig is None:
            return

        os.makedirs(os.path.dirname(save_path), exist_ok=True)

        # Сохраняем с высоким качеством
        fig.savefig(save_path, dpi=dpi, bbox_inches='tight', facecolor='white')

        # Закрываем фигуру чтобы освободить память
        plt.close(fig)

        return save_path