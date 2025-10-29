# config.py
"""
Настройки системы
"""

from dataclasses import dataclass
from typing import List, Optional
from enum import Enum

class TimeFrame(Enum):
    M5 = "5m"
    M15 = "15m"
    H1 = "1h"
    H4 = "4h"
    D1 = "1d"

class TradingMode(Enum):
    PAPER = "paper"
    LIVE = "live"

@dataclass
class FibonacciLevels:
    retracement_levels: List[float] = None

    def __post_init__(self):
        if self.retracement_levels is None:
            self.retracement_levels = [0.382, 0.5, 0.618]

@dataclass
class RiskManagement:
    risk_per_trade: float = 1.0
    max_open_positions: int = 5

@dataclass
class ScannerConfig:
    min_trend_strength: float = 0.6
    min_volume_ratio: float = 1.2

@dataclass
class TradingPreset:
    name: str = "MEDIUM"
    description: str = "Тестовый пресет"
    timeframes: List[TimeFrame] = None
    fibonacci: FibonacciLevels = None
    risk: RiskManagement = None
    scanner: ScannerConfig = None

    def __post_init__(self):
        if self.timeframes is None:
            self.timeframes = [TimeFrame.H1, TimeFrame.H4]
        if self.fibonacci is None:
            self.fibonacci = FibonacciLevels()
        if self.risk is None:
            self.risk = RiskManagement()
        if self.scanner is None:
            self.scanner = ScannerConfig()

@dataclass
class SystemConfig:
    preset: TradingPreset = None
    mode: TradingMode = TradingMode.PAPER
    virtual_capital: float = 10000.0
    symbols: List[str] = None

    def __post_init__(self):
        if self.preset is None:
            self.preset = TradingPreset()
        if self.symbols is None:
            self.symbols = ["BTCUSDT", "ETHUSDT", "ADAUSDT"]

def create_default_config():
    """Создание конфигурации по умолчанию"""
    return SystemConfig()