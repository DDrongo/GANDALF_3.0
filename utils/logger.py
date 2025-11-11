import logging
import os
import sys
from datetime import datetime
from typing import Optional
import asyncio


class AdvancedTradingLogger:
    """🚀 ПРОДВИНУТЫЙ ЛОГГЕР ДЛЯ ТОРГОВОЙ СИСТЕМЫ"""

    def __init__(self, module_name: str):
        self.module_name = module_name
        self.category = self._get_category(module_name)
        self.base_logger = logging.getLogger(self.category)

    def _get_category(self, module_name: str) -> str:
        """Автоматическая категоризация модулей"""
        name_lower = module_name.lower()
        if any(x in name_lower for x in ['scan', 'analyzer', 'trend']):
            return 'scanner'
        elif any(x in name_lower for x in ['position', 'capital', 'trade']):
            return 'trading'
        elif any(x in name_lower for x in ['price', 'tracker']):
            return 'prices'
        elif any(x in name_lower for x in ['database', 'db', 'sql']):
            return 'database'
        elif any(x in name_lower for x in ['telegram', 'notification']):
            return 'telegram'
        else:
            return 'system'

    # 🎯 ОСНОВНЫЕ МЕТОДЫ
    def debug(self, message: str):
        self.base_logger.debug(f"🐛 {message}")

    def info(self, message: str):
        self.base_logger.info(f"ℹ️  {message}")

    def warning(self, message: str):
        self.base_logger.warning(f"⚠️  {message}")

    def error(self, message: str, exception: Exception = None):
        if exception:
            self.base_logger.error(f"❌ {message}: {exception}")
        else:
            self.base_logger.error(f"❌ {message}")

    def critical(self, message: str):
        self.base_logger.critical(f"🚨 {message}")

    # 🎯 СПЕЦИАЛИЗИРОВАННЫЕ МЕТОДЫ
    def system_start(self, component: str):
        self.base_logger.info(f"🚀 ЗАПУСК {component.upper()}")

    def system_ready(self, component: str):
        self.base_logger.info(f"✅ {component.upper()} ГОТОВ")

    def signal_detected(self, symbol: str, direction: str, confidence: float,
                        adx: float = None, entries: int = None):
        emoji = "📈" if direction.lower() in ['long', 'uptrend'] else "📉"
        adx_info = f" ADX:{adx:.1f}" if adx else ""
        entries_info = f" Входы:{entries}" if entries else ""
        self.base_logger.info(
            f"🎯 {emoji} {symbol} {direction.upper()} "
            f"Уверенность:{confidence:.1%}{adx_info}{entries_info}"
        )

    def price_update(self, symbol: str, price: float, change: float = None):
        change_info = f" Изм:{change:+.2f}%" if change else ""
        self.base_logger.debug(f"📊 {symbol} ${price:.4f}{change_info}")

    def order_created(self, symbol: str, entry_idx: int, price: float, capital: float):
        self.base_logger.info(f"💰 ОРДЕР #{entry_idx + 1} {symbol} ${price:.4f} Капитал:${capital:.2f}")

    def order_activated(self, symbol: str, entry_idx: int, price: float):
        self.base_logger.info(f"🎯 АКТИВИРОВАН #{entry_idx + 1} {symbol} ${price:.4f}")

    def position_opened(self, symbol: str, direction: str, size: float, capital: float):
        emoji = "📈" if direction.lower() == 'long' else "📉"
        self.base_logger.info(f"✅ {emoji} ОТКРЫТА {symbol} {direction} Размер:{size:.4f} Капитал:${capital:.2f}")

    def position_closed(self, symbol: str, pnl: float, pnl_percent: float, reason: str):
        emoji = "💰" if pnl > 0 else "💸"
        self.base_logger.info(f"🔒 {emoji} ЗАКРЫТА {symbol} PnL:${pnl:+.2f}({pnl_percent:+.1f}%) Причина:{reason}")

    def capital_reserved(self, symbol: str, amount: float):
        self.base_logger.info(f"💳 РЕЗЕРВ {symbol} ${amount:.2f}")

    def capital_released(self, symbol: str, amount: float):
        self.base_logger.info(f"🔄 ВОЗВРАТ {symbol} ${amount:.2f}")

    def db_operation(self, operation: str, symbol: str = "", details: str = ""):
        symbol_info = f" {symbol}" if symbol else ""
        details_info = f" {details}" if details else ""
        self.base_logger.debug(f"💾 {operation}{symbol_info}{details_info}")

    def api_call(self, endpoint: str, status: str, details: str = ""):
        status_emoji = "✅" if status.lower() == 'success' else "❌"
        details_info = f" {details}" if details else ""
        self.base_logger.debug(f"🌐 {status_emoji} {endpoint} {status}{details_info}")

    def performance(self, operation: str, duration: float):
        self.base_logger.debug(f"⏱️ {operation} {duration:.2f}с")

    def health_check(self, component: str, status: str, details: str = ""):
        emoji = "❤️" if status.lower() in ['healthy', 'ok'] else "💔"
        details_info = f" {details}" if details else ""
        self.base_logger.info(f"{emoji} {component} {status}{details_info}")


def get_trading_logger(module_name: str) -> AdvancedTradingLogger:
    """🎯 Глобальная функция для получения логгера"""
    return AdvancedTradingLogger(module_name)


# Декоратор для логирования времени выполнения
def log_performance(func):
    async def async_wrapper(*args, **kwargs):
        logger = get_trading_logger(func.__module__)
        start = datetime.now()
        logger.debug(f"⏱️ НАЧАЛО {func.__name__}")

        try:
            result = await func(*args, **kwargs)
            duration = (datetime.now() - start).total_seconds()
            logger.performance(f"ВЫПОЛНЕНО {func.__name__}", duration)
            return result
        except Exception as e:
            duration = (datetime.now() - start).total_seconds()
            logger.error(f"ОШИБКА {func.__name__} через {duration:.2f}с", e)
            raise

    def sync_wrapper(*args, **kwargs):
        logger = get_trading_logger(func.__module__)
        start = datetime.now()
        logger.debug(f"⏱️ НАЧАЛО {func.__name__}")

        try:
            result = func(*args, **kwargs)
            duration = (datetime.now() - start).total_seconds()
            logger.performance(f"ВЫПОЛНЕНО {func.__name__}", duration)
            return result
        except Exception as e:
            duration = (datetime.now() - start).total_seconds()
            logger.error(f"ОШИБКА {func.__name__} через {duration:.2f}с", e)
            raise

    return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper