"""
Настройки системы и пресеты
"""

TRADING_MODES = {
    "PAPER": "Бумажная торговля",
    "LIVE": "Реальная торговля"
}

PRESETS = {
    "FAST": {
        "name": "БЫСТРЫЙ",
        "timeframes": ["5m", "15m"],
        "scan_interval": 30,
        "min_movement": 1.5,
        "max_movement": 6.0,
    },
    "MEDIUM": {
        "name": "СРЕДНИЙ",
        "timeframes": ["1h", "4h"],
        "scan_interval": 300,
        "min_movement": 3.0,
        "max_movement": 10.0,
    },
    "SLOW": {
        "name": "ДОЛГИЙ", 
        "timeframes": ["4h", "1d"],
        "scan_interval": 1800,
        "min_movement": 8.0,
        "max_movement": 20.0,
    }
}

ACTIVE_PRESET = "FAST"
ACTIVE_MODE = "PAPER"
