import logging
import sys
from datetime import datetime
import os
from logging.handlers import RotatingFileHandler


class TradingLogger:
    """Кастомный логгер для торговой системы"""

    def __init__(self, name: str = "SberArbitrageBot", log_dir: str = "logs"):
        self.name = name
        self.log_dir = log_dir

        # Создаем директорию для логов
        os.makedirs(log_dir, exist_ok=True)

        # Настройка формата
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        date_format = '%Y-%m-%d %H:%M:%S'

        # Создаем логгер
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.DEBUG)

        # Удаляем существующие handlers
        self.logger.handlers.clear()

        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter(log_format, date_format)
        console_handler.setFormatter(console_formatter)
        self.logger.addHandler(console_handler)

        # File handler для всех логов
        log_file = os.path.join(log_dir, f"trading_{datetime.now().strftime('%Y%m%d')}.log")
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10 MB
            backupCount=5
        )
        file_handler.setLevel(logging.DEBUG)
        file_formatter = logging.Formatter(log_format, date_format)
        file_handler.setFormatter(file_formatter)
        self.logger.addHandler(file_handler)

        # File handler для торговых сигналов
        signals_file = os.path.join(log_dir, f"signals_{datetime.now().strftime('%Y%m%d')}.log")
        signals_handler = RotatingFileHandler(
            signals_file,
            maxBytes=5 * 1024 * 1024,  # 5 MB
            backupCount=3
        )
        signals_handler.setLevel(logging.INFO)
        signals_formatter = logging.Formatter('%(asctime)s - %(message)s')
        signals_handler.setFormatter(signals_formatter)
        signals_handler.addFilter(lambda record: 'SIGNAL' in record.getMessage())
        self.logger.addHandler(signals_handler)

    def info(self, message: str):
        self.logger.info(message)

    def warning(self, message: str):
        self.logger.warning(message)

    def error(self, message: str):
        self.logger.error(message)

    def debug(self, message: str):
        self.logger.debug(message)

    def signal(self, message: str):
        """Специальный метод для логирования торговых сигналов"""
        self.logger.info(f"SIGNAL - {message}")

    def trade(self, message: str):
        """Специальный метод для логирования торговых операций"""
        self.logger.info(f"TRADE - {message}")


# Глобальный инстанс логгера
logger = TradingLogger()