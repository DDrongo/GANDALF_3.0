import os
from typing import Dict, Any

class Settings:
    """Настройки Gandalf Bot 3.0"""

    # Основные настройки
    BOT_NAME = "Gandalf Trading Bot 3.0"
    VERSION = "3.0.0"
    LOG_LEVEL = "INFO"

    # Режимы работы
    MODE = "PAPER_TRADING"  # PAPER_TRADING, BACKTEST, LIVE

    # Настройки капитала
    CAPITAL = {
        'enabled': True,
        'total_deposit': 1000.0,  # Виртуальный депозит
        'max_active_signals': 5,
        'margin_per_signal': 10.0,
        'risk_per_trade': 0.01,  # 1% риска на сделку
    }

    # Настройки сканера
    SCANNER = {
        'enabled': True,
        'scan_interval': 300,  # 300 секунд = 5 минут между проверками
        'max_signals_per_hour': 10,  # не более 10 сигналов в час
        'cooldown_minutes': 5,  # пауза 5 минут между сигналами
        'min_volume': 100000,  # USDT
        'min_price_change': 1.0,  # %
        'top_coins_limit': 20,
    }

    # Настройки Fibonacci
    FIBONACCI = {
        'strategy': 'BALANCED',
        'entry_levels': [0.382, 0.500, 0.618],
        'tp_levels': [1.272, 1.618, 2.000],
        'min_swing_percent': 3.0,
    }

    # Bybit API
    BYBIT = {
        'rest_url': "https://api.bybit.com",
        'ws_url': "wss://stream.bybit.com/v5/public/linear", 
        'timeout': 10
    }

    # База данных
    DATABASE = {
        'path': 'gandalf_v3.db',
        'backup_enabled': True,
    }

    # Telegram уведомления
    TELEGRAM = {
        'enabled': True,
        'bot_token': "7972372871:AAFOa6ymCk0LHWFx7dv5PHGDw304M5XddGE",
        'chat_id': "-1003117183231",
    }

    # Настройки трекера
    TRACKER = {
        'price_update_interval': 1.0,
        'reconnect_delay': 5,
    }

    @classmethod
    def validate(cls) -> bool:
        """Валидация настроек"""
        try:
            if cls.CAPITAL['total_deposit'] <= 0:
                return False
            if cls.SCANNER['scan_interval'] < 5:
                return False
            if cls.FIBONACCI['min_swing_percent'] < 0.1:
                return False
            return True
        except Exception:
            return False

# Валидация при импорте
if not Settings.validate():
    raise ValueError("Invalid configuration settings")
