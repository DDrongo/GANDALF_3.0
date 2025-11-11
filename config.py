from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from enum import Enum


class OperationMode(Enum):
    PAPER_TRADING = "paper_trading"
    LIVE_TRADING = "live_trading"


class TradingPreset(Enum):
    FAST = "fast"
    MEDIUM = "medium"
    SLOW = "slow"
    CUSTOM = "custom"


@dataclass
class Config:
    """🎯 ПОЛНАЯ КОНФИГУРАЦИЯ GANDALF TRADING BOT С ВСЕМИ ПАРАМЕТРАМИ"""

    # === ОСНОВНЫЕ НАСТРОЙКИ ===
    operation_mode: OperationMode = OperationMode.PAPER_TRADING
    trading_preset: TradingPreset = TradingPreset.MEDIUM

    # === BYBIT API ===
    bybit_api_key: str = ""
    bybit_api_secret: str = ""

    # === TELEGRAM ===
    telegram_enabled: bool = True
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    telegram_timeout: int = 10
    telegram_message_interval: float = 2.0

    # === УВЕДОМЛЕНИЯ ===
    notify_signals: bool = True
    notify_entries: bool = True
    notify_tp_sl: bool = True
    notify_errors: bool = True

    # === КАПИТАЛ И РИСКИ ===
    virtual_capital: float = 10000.0
    risk_per_trade: float = 0.5
    max_open_positions: int = 6

    # === СКАНИРОВАНИЕ И ФИЛЬТРЫ ===
    scan_interval: int = 120
    max_liquid_symbols: int = 25
    min_24h_volume: float = 500000.0
    timeframes: List[str] = field(default_factory=lambda: ["15m", "1h"])

    # === КАЧЕСТВО СИГНАЛОВ ===
    min_confidence: float = 0.65
    min_trend_strength: float = 0.60
    min_adx: float = 20.0
    min_price_change_pct: float = 3.0

    # === MULTI-ENTRY ===
    multi_entry_enabled: bool = True
    max_entries_per_signal: int = 3
    capital_distribution: List[float] = field(default_factory=lambda: [0.5, 0.3, 0.2])

    # === STOP LOSS & TAKE PROFIT ===
    default_sl_pct: float = 2.0
    default_tp_pct: float = 4.0
    trailing_stop_enabled: bool = True
    trailing_stop_activation_pct: float = 1.5
    trailing_stop_distance_pct: float = 0.8

    # === ТЕХНИЧЕСКИЕ НАСТРОЙКИ ===
    timeout: int = 30
    price_update_interval: int = 2
    order_timeout_hours: int = 24
    signal_cooldown_hours: int = 6
    price_tolerance_pct: float = 1.0

    # === ЭКСПЕРИМЕНТАЛЬНЫЕ ===
    advanced_analytics: bool = True
    adaptive_risk: bool = True
    volatility_adjustment: bool = True

    # === ИСКЛЮЧЕНИЯ ===
    excluded_meme_coins: List[str] = field(default_factory=lambda: [
        'PEPEUSDT', 'BONKUSDT', 'FLOKIUSDT', 'SHIBUSDT', 'DOGEUSDT'
    ])

    # === ДЕБАГ ===
    debug_mode: bool = False
    log_to_file: bool = True
    log_level: str = "INFO"

    # === НОВЫЕ ПОЛЯ ДЛЯ РАБОТЫ ВСЕХ КОМПОНЕНТОВ ===

    # Для FibonacciCalculator
    atr_period: int = 14
    fib_levels: List[float] = field(default_factory=lambda: [0.382, 0.5, 0.618])

    # Для PositionManager
    sl_multiplier_long: float = 0.98  # -2% для long
    sl_multiplier_short: float = 1.02  # +2% для short
    tp_multipliers_long: List[float] = field(default_factory=lambda: [1.01, 1.02, 1.03])  # +1%, +2%, +3%
    tp_multipliers_short: List[float] = field(default_factory=lambda: [0.99, 0.98, 0.97])  # -1%, -2%, -3%
    volatility_lookback: int = 100
    klines_limit: int = 100

    # Для SimpleScanner
    min_volume_filter: float = 100000.0
    min_volume_usd: float = 500000.0
    quality_min_confidence: float = 0.65
    quality_min_strength: float = 0.60
    quality_min_structure: float = 0.50
    quality_min_volume_ratio: float = 0.8
    quality_min_swing_points: int = 4
    swing_point_window: int = 5

    # Для CapitalManager
    entry_capital_distribution: List[float] = field(default_factory=lambda: [0.5, 0.3, 0.2])
    max_portfolio_risk: float = 0.8

    def apply_preset(self, preset: TradingPreset):
        """🎯 ПРИМЕНЕНИЕ ТОРГОВОГО ПРЕСЕТА С КОМПЛЕКСНЫМИ НАСТРОЙКАМИ"""
        self.trading_preset = preset

        if preset == TradingPreset.FAST:
            # 📊 АГРЕССИВНЫЕ НАСТРОЙКИ - больше сигналов, выше частота
            self.scan_interval = 60
            self.min_confidence = 0.55
            self.min_trend_strength = 0.50
            self.max_open_positions = 10
            self.max_liquid_symbols = 35
            self.min_24h_volume = 100000.0

            # 🎯 КАЧЕСТВО СИГНАЛОВ
            self.quality_min_confidence = 0.55
            self.quality_min_strength = 0.50
            self.quality_min_structure = 0.45
            self.quality_min_volume_ratio = 0.7
            self.quality_min_swing_points = 3

            print(f"✅ Применен FAST пресет: интервал {self.scan_interval}сек, уверенность {self.min_confidence}")

        elif preset == TradingPreset.MEDIUM:
            # 📊 СБАЛАНСИРОВАННЫЕ НАСТРОЙКИ
            self.scan_interval = 120
            self.min_confidence = 0.65
            self.min_trend_strength = 0.60
            self.max_open_positions = 6
            self.max_liquid_symbols = 25
            self.min_24h_volume = 500000.0

            # 🎯 КАЧЕСТВО СИГНАЛОВ
            self.quality_min_confidence = 0.65
            self.quality_min_strength = 0.60
            self.quality_min_structure = 0.50
            self.quality_min_volume_ratio = 0.8
            self.quality_min_swing_points = 4

            print(f"✅ Применен MEDIUM пресет: интервал {self.scan_interval}сек, уверенность {self.min_confidence}")

        elif preset == TradingPreset.SLOW:
            # 📊 КОНСЕРВАТИВНЫЕ НАСТРОЙКИ - меньше сигналов, выше качество
            self.scan_interval = 300
            self.min_confidence = 0.75
            self.min_trend_strength = 0.70
            self.max_open_positions = 3
            self.max_liquid_symbols = 15
            self.min_24h_volume = 2000000.0

            # 🎯 КАЧЕСТВО СИГНАЛОВ
            self.quality_min_confidence = 0.75
            self.quality_min_strength = 0.70
            self.quality_min_structure = 0.60
            self.quality_min_volume_ratio = 0.9
            self.quality_min_swing_points = 5

            print(f"✅ Применен SLOW пресет: интервал {self.scan_interval}сек, уверенность {self.min_confidence}")

    def validate(self) -> List[str]:
        """🔍 ПРОВЕРКА КОНФИГУРАЦИИ"""
        errors = []

        # Проверка режимов
        if self.operation_mode == OperationMode.LIVE_TRADING:
            if not self.bybit_api_key or not self.bybit_api_secret:
                errors.append("❌ Для LIVE_TRADING требуются API ключи Bybit")

        # Проверка Telegram
        if self.telegram_enabled:
            if not self.telegram_bot_token or not self.telegram_chat_id:
                errors.append("❌ Telegram включен, но не настроен (токен или chat_id)")

        # Проверка рисков
        if self.risk_per_trade <= 0 or self.risk_per_trade > 5:
            errors.append("❌ Риск на сделку должен быть между 0.1% и 5%")

        if self.virtual_capital <= 0:
            errors.append("❌ Виртуальный капитал должен быть положительным")

        # Проверка временных параметров
        if self.scan_interval < 30:
            errors.append("❌ Слишком маленький интервал сканирования (мин. 30 сек)")

        if self.price_update_interval < 1:
            errors.append("❌ Слишком маленький интервал обновления цен (мин. 1 сек)")

        return errors

    def print_summary(self):
        """📊 ПЕЧАТЬ ПОЛНОЙ СВОДКИ КОНФИГУРАЦИИ"""
        print("\n" + "=" * 70)
        print("🎛️  ПОЛНАЯ СВОДКА КОНФИГУРАЦИИ GANDALF TRADING BOT")
        print("=" * 70)

        # 📊 ОСНОВНЫЕ НАСТРОЙКИ
        print(f"📊 Режим: {self.operation_mode.value.upper()}")
        print(f"🎯 Пресет: {self.trading_preset.value.upper()}")
        print(f"💰 Капитал: ${self.virtual_capital:,.2f}")
        print(f"📈 Риск на сделку: {self.risk_per_trade}%")

        # 🔍 СКАНИРОВАНИЕ
        print(f"🔍 Сканирование: {self.max_liquid_symbols} монет, каждые {self.scan_interval}сек")
        print(f"📊 Фильтры: объем >${self.min_24h_volume:,.0f}, ТФ: {', '.join(self.timeframes)}")

        # 🎯 КАЧЕСТВО
        print(f"🎯 Качество: уверенность {self.min_confidence:.1%}, сила {self.min_trend_strength:.1%}")
        print(f"📊 Детальное качество: conf={self.quality_min_confidence:.1%}, str={self.quality_min_strength:.1%}")

        # 📱 TELEGRAM
        print(f"📱 Telegram: {'✅ ВКЛ' if self.telegram_enabled else '❌ ВЫКЛ'}")

        # ⚡ МУЛЬТИВХОД
        print(f"⚡ Multi-Entry: {'✅ ВКЛ' if self.multi_entry_enabled else '❌ ВЫКЛ'}")
        if self.multi_entry_enabled:
            print(f"   📊 Распределение: {[f'{p:.0%}' for p in self.capital_distribution]}")

        # 🛡️ РИСКИ
        print(f"🛡️ Лимиты: {self.max_open_positions} позиций, портфельный риск {self.max_portfolio_risk:.0%}")

        # 📈 TP/SL
        print(f"📈 TP/SL: SL={self.default_sl_pct}%, TP={self.default_tp_pct}%")
        print(f"   🎯 Multi-TP: LONG{self.tp_multipliers_long}, SHORT{self.tp_multipliers_short}")

        if self.operation_mode == OperationMode.LIVE_TRADING:
            print("\n🚨 ВНИМАНИЕ: РЕАЛЬНАЯ ТОРГОВЛЯ - РИСК ПОТЕРИ ДЕНЕГ!")

        print("=" * 70)

    def get_preset_details(self) -> Dict[str, Any]:
        """📋 ПОЛУЧЕНИЕ ДЕТАЛЕЙ ТЕКУЩЕГО ПРЕСЕТА"""
        preset_details = {
            'FAST': {
                'description': 'Агрессивный - больше сигналов, выше частота',
                'scan_interval': 60,
                'min_confidence': 0.55,
                'max_positions': 10,
                'risk_level': 'ВЫСОКИЙ'
            },
            'MEDIUM': {
                'description': 'Сбалансированный - оптимальное качество/количество',
                'scan_interval': 120,
                'min_confidence': 0.65,
                'max_positions': 6,
                'risk_level': 'СРЕДНИЙ'
            },
            'SLOW': {
                'description': 'Консервативный - меньше сигналов, выше качество',
                'scan_interval': 300,
                'min_confidence': 0.75,
                'max_positions': 3,
                'risk_level': 'НИЗКИЙ'
            }
        }

        current_preset = self.trading_preset.value.upper()
        return preset_details.get(current_preset, {})