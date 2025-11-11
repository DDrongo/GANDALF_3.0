import os
from typing import Dict, Any
from config import Config, TradingPreset, OperationMode
from utils.logger import get_module_logger

logger = get_module_logger(__name__)


class SettingsManager:
    def __init__(self):
        self.config = Config()
        self._setup_complete = False

    def setup_from_env(self):
        """🎯 УМНАЯ ЗАГРУЗКА НАСТРОЕК ИЗ .env С ПРИОРИТЕТОМ ПРЕСЕТОВ"""
        if self._setup_complete:
            return

        logger.info("🔄 Умная загрузка настроек из .env файла...")

        # 1. СНАЧАЛА загружаем ВСЕ базовые настройки из .env
        self._load_all_env_settings()

        # 2. Затем применяем ПРЕСЕТ (это установит основные параметры)
        self._apply_trading_preset()

        # 3. Затем загружаем опциональные настройки (могут перезаписать пресет)
        self._load_optional_settings()

        # 4. Финальная настройка компонентов
        self._setup_final_config()

        self._setup_complete = True

        # 🎯 ФИНАЛЬНАЯ ПРОВЕРКА И ВЫВОД
        self._validate_and_log()

    def _load_all_env_settings(self):
        """📥 ЗАГРУЗКА ВСЕХ НАСТРОЕК ИЗ .env"""
        logger.info("📥 Загрузка всех настроек из .env...")

        # 📊 ОСНОВНЫЕ НАСТРОЙКИ - ИСПРАВЛЕННАЯ ВЕРСИЯ
        operation_mode_str = os.getenv('OPERATION_MODE', 'paper_trading').lower()
        if operation_mode_str == 'live_trading':
            self.config.operation_mode = OperationMode.LIVE_TRADING
        else:
            self.config.operation_mode = OperationMode.PAPER_TRADING

        # 💰 КАПИТАЛ
        capital = os.getenv('VIRTUAL_CAPITAL', '10000')
        self.config.virtual_capital = float(capital)

        # 📱 TELEGRAM (загружаем но не включаем пока)
        self.config.telegram_bot_token = os.getenv('TELEGRAM_BOT_TOKEN', '')
        self.config.telegram_chat_id = os.getenv('TELEGRAM_CHAT_ID', '')

        # 🔑 API КЛЮЧИ
        self.config.bybit_api_key = os.getenv('BYBIT_API_KEY', '')
        self.config.bybit_api_secret = os.getenv('BYBIT_API_SECRET', '')

        logger.info(f"✅ Загружены базовые настройки из .env")

    def _apply_trading_preset(self):
        """🎯 ПРИМЕНЕНИЕ ТОРГОВОГО ПРЕСЕТА ИЗ .env"""
        preset_str = os.getenv('TRADING_PRESET', 'medium')
        logger.info(f"📖 TRADING_PRESET из .env: '{preset_str}'")

        preset_str = preset_str.lower().strip()
        preset_map = {
            'fast': TradingPreset.FAST,
            'medium': TradingPreset.MEDIUM,
            'slow': TradingPreset.SLOW,
            'custom': TradingPreset.CUSTOM
        }

        selected_preset = preset_map.get(preset_str, TradingPreset.MEDIUM)
        logger.info(f"🎯 Выбран пресет: '{preset_str}' -> {selected_preset.value}")

        # ПРИМЕНЯЕМ ПРЕСЕТ
        self.config.apply_preset(selected_preset)

    def _load_optional_settings(self):
        """🔧 ЗАГРУЗКА ОПЦИОНАЛЬНЫХ НАСТРОЕК (ПЕРЕЗАПИСЫВАЮТ ПРЕСЕТ)"""
        logger.info("🔧 Загрузка опциональных настроек...")

        # 📊 ПАРАМЕТРЫ КАЧЕСТВА
        env_params = [
            ('MIN_CONFIDENCE', 'min_confidence', float),
            ('MIN_TREND_STRENGTH', 'min_trend_strength', float),
            ('SCAN_INTERVAL', 'scan_interval', int),
            ('MAX_LIQUID_SYMBOLS', 'max_liquid_symbols', int),
            ('MIN_24H_VOLUME', 'min_24h_volume', float),
            ('MAX_OPEN_POSITIONS', 'max_open_positions', int),
            ('RISK_PER_TRADE', 'risk_per_trade', float),
            ('PRICE_UPDATE_INTERVAL', 'price_update_interval', int),
        ]

        for env_var, config_attr, converter in env_params:
            env_value = os.getenv(env_var)
            if env_value:
                setattr(self.config, config_attr, converter(env_value))
                logger.info(f"   ✅ {env_var}: {env_value}")

        # ⏰ TIMEFRAMES
        timeframes_str = os.getenv('TIMEFRAMES', '')
        if timeframes_str:
            self.config.timeframes = [tf.strip() for tf in timeframes_str.split(',')]
            logger.info(f"   ✅ TIMEFRAMES: {self.config.timeframes}")

    def _setup_final_config(self):
        """⚙️ ФИНАЛЬНАЯ НАСТРОЙКА КОМПОНЕНТОВ"""
        # 📱 TELEGRAM - включаем только если есть токен и chat_id
        self.config.telegram_enabled = bool(
            self.config.telegram_bot_token and self.config.telegram_chat_id
        )

        if self.config.telegram_enabled:
            logger.info("📱 Telegram ВКЛЮЧЕН (найден токен и chat_id)")
        else:
            logger.warning("📱 Telegram ВЫКЛЮЧЕН (отсутствует токен или chat_id)")

    def _validate_and_log(self):
        """🔍 ПРОВЕРКА И ЛОГИРОВАНИЕ РЕЗУЛЬТАТОВ"""
        errors = self.config.validate()
        if errors:
            logger.error("❌ Ошибки конфигурации:")
            for error in errors:
                logger.error(f"   {error}")
        else:
            logger.info("✅ Все настройки загружены успешно!")

        # 📊 ДЕТАЛЬНОЕ ЛОГИРОВАНИЕ
        self._log_config_details()

    def _log_config_details(self):
        """📊 ДЕТАЛЬНОЕ ЛОГИРОВАНИЕ КОНФИГУРАЦИИ"""
        logger.info("📊 ДЕТАЛИ КОНФИГУРАЦИИ:")
        logger.info(f"   🎯 Пресет: {self.config.trading_preset.value.upper()}")
        logger.info(f"   📊 Режим: {self.config.operation_mode.value}")
        logger.info(f"   🔍 Сканирование: {self.config.scan_interval}сек, {self.config.max_liquid_symbols} монет")
        logger.info(
            f"   📈 Качество: уверенность {self.config.min_confidence:.1%}, сила {self.config.min_trend_strength:.1%}")
        logger.info(f"   💰 Капитал: ${self.config.virtual_capital:,.2f}, риск {self.config.risk_per_trade}%")
        logger.info(f"   🛡️ Лимиты: {self.config.max_open_positions} позиций")
        logger.info(f"   📱 Telegram: {'ВКЛ' if self.config.telegram_enabled else 'ВЫКЛ'}")
        logger.info(f"   🔑 API ключи: {'ЕСТЬ' if self.config.bybit_api_key else 'НЕТ'}")

    def get_signal_frequency_settings(self) -> Dict[str, Any]:
        """📊 Получить текущие настройки частоты сигналов"""
        return {
            'preset': self.config.trading_preset.value,
            'min_confidence': self.config.min_confidence,
            'min_trend_strength': self.config.min_trend_strength,
            'max_symbols': self.config.max_liquid_symbols,
            'min_volume': self.config.min_24h_volume,
            'scan_interval': self.config.scan_interval,
            'timeframes': self.config.timeframes,
            'max_positions': self.config.max_open_positions,
            'risk_per_trade': self.config.risk_per_trade
        }

    def adjust_signal_frequency(self, aggression: str = 'medium'):
        """🎯 БЫСТРАЯ РУЧНАЯ НАСТРОЙКА ЧАСТОТЫ СИГНАЛОВ"""
        aggression_settings = {
            'low': {
                'min_confidence': 0.75,
                'min_trend_strength': 0.70,
                'max_liquid_symbols': 15,
                'min_24h_volume': 2000000,
                'scan_interval': 300,
                'max_open_positions': 3
            },
            'medium': {
                'min_confidence': 0.65,
                'min_trend_strength': 0.60,
                'max_liquid_symbols': 25,
                'min_24h_volume': 500000,
                'scan_interval': 120,
                'max_open_positions': 6
            },
            'high': {
                'min_confidence': 0.55,
                'min_trend_strength': 0.50,
                'max_liquid_symbols': 35,
                'min_24h_volume': 100000,
                'scan_interval': 60,
                'max_open_positions': 10
            },
            'max': {
                'min_confidence': 0.45,
                'min_trend_strength': 0.40,
                'max_liquid_symbols': 50,
                'min_24h_volume': 50000,
                'scan_interval': 30,
                'max_open_positions': 15
            }
        }

        settings = aggression_settings.get(aggression, aggression_settings['medium'])
        for key, value in settings.items():
            setattr(self.config, key, value)

        logger.info(f"✅ Частота сигналов установлена на: {aggression.upper()}")

    def print_current_settings(self):
        """📊 ПЕЧАТЬ ТЕКУЩИХ НАСТРОЕК"""
        frequency = self.get_signal_frequency_settings()

        print("\n" + "=" * 60)
        print("🎛️  ТЕКУЩИЕ НАСТРОЙКИ СИГНАЛОВ")
        print("=" * 60)
        print(f"📊 Режим: {self.config.operation_mode.value.upper()}")
        print(f"🎯 Пресет: {frequency['preset'].upper()}")
        print(f"📊 Качество: уверенность {frequency['min_confidence']:.1%}, сила {frequency['min_trend_strength']:.1%}")
        print(f"🔍 Сканирование: {frequency['max_symbols']} монет, каждые {frequency['scan_interval']}сеk")
        print(f"💎 Фильтры: объем >${frequency['min_volume']:,.0f}, ТФ: {', '.join(frequency['timeframes'])}")
        print(f"📈 Лимиты: {frequency['max_positions']} позиций, риск {frequency['risk_per_trade']}%")
        print(f"📱 Telegram: {'✅ ВКЛ' if self.config.telegram_enabled else '❌ ВЫКЛ'}")

        if self.config.operation_mode == OperationMode.LIVE_TRADING:
            print("🚨 ВНИМАНИЕ: РЕАЛЬНАЯ ТОРГОВЛЯ - РИСК ПОТЕРИ ДЕНЕГ!")

        print("=" * 60)


# Глобальный экземпляр
settings_manager = SettingsManager()