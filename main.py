import asyncio
import logging
import signal
import sys
import os
from typing import Dict, List, Optional

# 🔧 ЗАГРУЗКА .env ФАЙЛА ПЕРВЫМ ДЕЛОМ
try:
    from dotenv import load_dotenv

    load_dotenv()  # Загружаем переменные из .env файла
    print("✅ .env файл загружен успешно")
except ImportError:
    print("❌ python-dotenv не установлен. Установите: pip install python-dotenv")
    sys.exit(1)


# 🎯 ПРОДВИНУТАЯ НАСТРОЙКА ЛОГИРОВАНИЯ
def setup_advanced_logging():
    """🎯 ПРОДВИНУТАЯ НАСТРОЙКА ЛОГИРОВАНИЯ"""

    # Создаем папки для логов
    os.makedirs('logs', exist_ok=True)
    os.makedirs('logs/debug', exist_ok=True)

    # Очищаем все обработчики
    logging.root.handlers = []

    # 📊 ОСНОВНОЙ ЛОГ (ВСЕ сообщения)
    main_handler = logging.FileHandler('logs/bot_main.log', encoding='utf-8', mode='w')
    main_handler.setLevel(logging.DEBUG)
    main_formatter = logging.Formatter(
        '%(asctime)s | %(name)-25s | %(levelname)-8s | %(message)s'
    )
    main_handler.setFormatter(main_formatter)
    logging.getLogger().addHandler(main_handler)

    # 🔍 ДЕБАГ ЛОГИ по модулям
    debug_modules = {
        'scanner': 'logs/debug/scanner.log',
        'trading': 'logs/debug/trading.log',
        'prices': 'logs/debug/prices.log',
        'database': 'logs/debug/database.log',
        'telegram': 'logs/debug/telegram.log',
        'system': 'logs/debug/system.log'
    }

    for module, filepath in debug_modules.items():
        handler = logging.FileHandler(filepath, encoding='utf-8', mode='w')
        handler.setLevel(logging.DEBUG)
        handler.setFormatter(main_formatter)

        logger = logging.getLogger(module)
        logger.setLevel(logging.DEBUG)
        logger.addHandler(handler)
        logger.propagate = False

    # 🖥️ КОНСОЛЬ - только важное
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter('%(levelname)-8s | %(message)s')
    console_handler.setFormatter(console_formatter)
    logging.getLogger().addHandler(console_handler)

    # 📝 НАСТРОЙКА УРОВНЕЙ для внешних библиотек
    logging.getLogger('aiohttp').setLevel(logging.WARNING)
    logging.getLogger('asyncio').setLevel(logging.WARNING)
    logging.getLogger('aiosqlite').setLevel(logging.WARNING)

    # Устанавливаем общий уровень
    logging.getLogger().setLevel(logging.DEBUG)

    print("✅ Система логирования инициализирована")
    print("   📁 Основные логи: logs/bot_main.log")
    print("   🔍 Детальные логи: logs/debug/")
    print("   🖥️ Консоль: информационные сообщения и выше")


# ИНИЦИАЛИЗИРУЕМ ЛОГИРОВАНИЕ ПЕРВЫМ ДЕЛОМ
setup_advanced_logging()

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.event_bus import Event, EventType, event_bus
from core.position_manager import PositionManager
from core.capital_manager import CapitalManager
from core.simple_scanner import SimpleScanner
from core.system_monitor import SystemStatusMonitor
from data.database_manager import DatabaseManager, Signal, SignalStatus
from data.price_tracker import PriceTracker
from data.api_client import BybitAPIClient
from config import Config, TradingPreset, OperationMode
from telegram_manager import TelegramManager
from settings_manager import settings_manager


class GandalfTradingBot:
    def __init__(self, config: Config):
        self.config = config

        # Инициализируем логгер для этого класса
        from utils.logger import get_trading_logger
        self.logger = get_trading_logger(__name__)

        # Основные компоненты
        self.db_manager: Optional[DatabaseManager] = None
        self.simple_scanner: Optional[SimpleScanner] = None
        self.position_manager: Optional[PositionManager] = None
        self.capital_manager: Optional[CapitalManager] = None
        self.price_tracker: Optional[PriceTracker] = None
        self.api_client: Optional[BybitAPIClient] = None
        self.telegram_manager: Optional[TelegramManager] = None

        # Системный мониторинг
        self.status_monitor = SystemStatusMonitor()

        # Флаги состояния
        self.is_running = False
        self.is_initialized = False

        # Задачи
        self.scanner_task = None
        self.tracker_task = None
        self.main_loop_task = None

        # Статистика
        self.scan_count = 0
        self.last_scan_time = None

        # Регистрация обработчиков сигналов
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def _signal_handler(self, signum, frame):
        """Обработчик сигналов завершения"""
        self.logger.info(f"🛑 Получен сигнал завершения: {signum}")
        asyncio.create_task(self.stop())

    async def _handle_position_opened(self, event: Event):
        """Обработчик события открытия позиции"""
        symbol = event.data.get('symbol', 'UNKNOWN')
        self.logger.debug(f"✅ Обработка открытия позиции: {symbol}")

    async def _handle_position_closed(self, event: Event):
        """Обработчик события закрытия позиции"""
        symbol = event.data.get('symbol', 'UNKNOWN')
        self.logger.debug(f"🔒 Обработка закрытия позиции: {symbol}")

    async def _handle_signal_created(self, event: Event):
        """🎯 ОБРАБОТКА СОБЫТИЯ СОЗДАНИЯ СИГНАЛА"""
        symbol = event.data.get('symbol', 'UNKNOWN')
        direction = event.data.get('direction', 'UNKNOWN')
        self.logger.info(f"🎯 Получен новый сигнал: {symbol} {direction}")

    async def _handle_price_update(self, event: Event):
        """🎯 ОБРАБОТКА ОБНОВЛЕНИЯ ЦЕНЫ"""
        symbol = event.data.get('symbol', 'UNKNOWN')
        price = event.data.get('price', 0)
        self.logger.debug(f"📈 Обновление цены: {symbol} @ ${price:.6f}")

    async def initialize(self) -> bool:
        """Инициализация всех компонентов бота"""
        try:
            self.logger.system_start("GandalfTradingBot")

            # 1. Инициализация базы данных
            self.logger.system_start("DatabaseManager")
            self.db_manager = DatabaseManager(self.config)
            if not await self.db_manager.initialize():
                self.logger.error("Ошибка инициализации DatabaseManager")
                return False
            self.logger.system_ready("DatabaseManager")

            # 2. Инициализация CapitalManager
            self.logger.system_start("CapitalManager")
            self.capital_manager = CapitalManager(self.config)
            self.logger.system_ready("CapitalManager")

            # 3. Инициализация PositionManager
            self.logger.system_start("PositionManager")
            self.position_manager = PositionManager(self.config, self.db_manager)
            self.logger.system_ready("PositionManager")

            # 4. Инициализация SimpleScanner
            self.logger.system_start("SimpleScanner")
            self.simple_scanner = SimpleScanner(self.config)
            await self.simple_scanner.initialize()
            self.logger.system_ready("SimpleScanner")

            # 5. Инициализация PriceTracker
            self.logger.system_start("PriceTracker")
            self.price_tracker = PriceTracker(event_bus, self.config, self.position_manager)
            self.logger.system_ready("PriceTracker")

            # 6. Инициализация API клиента
            self.logger.system_start("BybitAPIClient")
            self.api_client = BybitAPIClient(self.config)
            await self.api_client.initialize()
            self.logger.system_ready("BybitAPIClient")

            # 7. Инициализация Telegram Manager
            self.logger.system_start("TelegramManager")
            self.telegram_manager = TelegramManager(self.config)
            await self.telegram_manager.initialize()
            self.logger.system_ready("TelegramManager")

            # 8. Регистрация обработчиков событий
            await self._register_event_handlers()
            self.logger.system_ready("EventHandlers")

            self.is_initialized = True
            self.logger.system_ready("GandalfTradingBot")
            return True

        except Exception as e:
            self.logger.error("Критическая ошибка инициализации бота", e)
            import traceback
            self.logger.error(f"Детали ошибки: {traceback.format_exc()}")
            return False

    async def _register_event_handlers(self):
        """Регистрация обработчиков событий"""
        event_bus.subscribe(EventType.SIGNAL_CREATED, self._handle_signal_created)
        event_bus.subscribe(EventType.PRICE_UPDATE, self._handle_price_update)
        event_bus.subscribe(EventType.POSITION_OPENED, self._handle_position_opened)
        event_bus.subscribe(EventType.POSITION_CLOSED, self._handle_position_closed)
        self.logger.debug("Обработчики событий зарегистрированы в главном контроллере")

    async def _simple_scan_loop(self):
        """Цикл сканирования"""
        self.logger.info("Запуск цикла сканирования")
        while self.is_running:
            try:
                self.scan_count += 1
                self.logger.debug(f"Цикл сканирования #{self.scan_count}")
                await self.simple_scanner.scan_for_signals()
                self.logger.debug(f"Ожидание {self.config.scan_interval} сек до следующего сканирования")
                await asyncio.sleep(self.config.scan_interval)
            except asyncio.CancelledError:
                self.logger.info("Цикл сканирования отменен")
                break
            except Exception as e:
                self.logger.error("Ошибка в цикле сканирования", e)
                await asyncio.sleep(30)

    async def _main_loop(self):
        """Основной цикл управления"""
        self.logger.info("Запуск основного цикла управления")
        while self.is_running:
            try:
                # Проверяем здоровье системы
                system_status = self.status_monitor.get_system_status()
                if system_status != "excellent":
                    self.logger.warning(f"Состояние системы: {system_status}")

                await asyncio.sleep(10)
            except asyncio.CancelledError:
                self.logger.info("Основной цикл управления отменен")
                break
            except Exception as e:
                self.logger.error("Ошибка в основном цикле", e)
                await asyncio.sleep(30)

    async def start(self):
        """Запуск основного цикла бота"""
        if self.is_running:
            self.logger.warning("Бот уже запущен")
            return

        if not self.is_initialized:
            self.logger.error("Бот не инициализирован. Сначала вызовите initialize()")
            return

        self.is_running = True
        self.logger.system_start("TradingEngine")

        try:
            # Запуск компонентов
            self.logger.info("Запуск PriceTracker")
            self.tracker_task = asyncio.create_task(self.price_tracker.start_tracking())

            self.logger.info("Запуск цикла сканирования")
            self.scanner_task = asyncio.create_task(self._simple_scan_loop())

            self.logger.info("Запуск основного цикла управления")
            self.main_loop_task = asyncio.create_task(self._main_loop())

            self.logger.system_ready("TradingEngine")
            self.logger.info(f"Интервал сканирования: {self.config.scan_interval} сек")
            self.logger.info(f"Интервал обновления цен: {self.config.price_update_interval} сек")

            # Ожидание завершения
            await asyncio.gather(
                self.scanner_task,
                self.main_loop_task,
                return_exceptions=True
            )

        except Exception as e:
            self.logger.error("Ошибка запуска бота", e)
            import traceback
            self.logger.error(f"Детали ошибки: {traceback.format_exc()}")
        finally:
            await self.stop()

    async def stop(self):
        """Корректная остановка бота"""
        if not self.is_running:
            self.logger.info("Бот уже остановлен")
            return

        self.logger.info("Начало корректной остановки бота")
        self.is_running = False

        try:
            # Отмена задач
            tasks_to_cancel = []
            if self.scanner_task and not self.scanner_task.done():
                tasks_to_cancel.append(self.scanner_task)
                self.logger.info("Отмена задачи сканирования")
            if self.tracker_task and not self.tracker_task.done():
                tasks_to_cancel.append(self.tracker_task)
                self.logger.info("Отмена задачи отслеживания цен")
            if self.main_loop_task and not self.main_loop_task.done():
                tasks_to_cancel.append(self.main_loop_task)
                self.logger.info("Отмена основного цикла")

            if tasks_to_cancel:
                for task in tasks_to_cancel:
                    task.cancel()
                await asyncio.gather(*tasks_to_cancel, return_exceptions=True)
                self.logger.info("Все задачи отменены")

            await asyncio.sleep(1)

            # Остановка компонентов
            self.logger.info("Закрытие всех компонентов")

            if self.simple_scanner:
                self.logger.info("Закрытие SimpleScanner")
                await self.simple_scanner.close()

            if self.price_tracker:
                self.logger.info("Остановка PriceTracker")
                await self.price_tracker.stop_tracking()

            if self.telegram_manager:
                self.logger.info("Закрытие TelegramManager")
                await self.telegram_manager.close()

            if self.db_manager:
                self.logger.info("Закрытие DatabaseManager")
                await self.db_manager.close()

            if self.api_client:
                self.logger.info("Закрытие APIClient")
                await self.api_client.close()

            self.logger.system_ready("Shutdown")

        except Exception as e:
            self.logger.error("Ошибка остановки бота", e)
            import traceback
            self.logger.error(f"Детали ошибки: {traceback.format_exc()}")


async def main():
    """🎯 ОСНОВНАЯ ФУНКЦИЯ ЗАПУСКА БОТА С ДЕТАЛЬНОЙ ОТЛАДКОЙ"""
    print("🚀 ЗАПУСК GANDALF TRADING BOT 3.0")
    print("=" * 50)

    # Инициализируем логгер для main
    from utils.logger import get_trading_logger
    logger = get_trading_logger(__name__)

    # 🎯 1. ПРОВЕРКА .env ФАЙЛА И ПЕРЕМЕННЫХ
    logger.info("Проверка .env файла и переменных")
    env_vars = [
        'TRADING_PRESET', 'OPERATION_MODE', 'VIRTUAL_CAPITAL',
        'TELEGRAM_BOT_TOKEN', 'TELEGRAM_CHAT_ID',
        'BYBIT_API_KEY', 'BYBIT_API_SECRET'
    ]

    all_vars_found = True
    for var in env_vars:
        value = os.getenv(var)
        if value:
            # Маскируем чувствительные данные
            if 'TOKEN' in var or 'KEY' in var or 'SECRET' in var:
                masked_value = '***' + value[-4:] if len(value) > 4 else '***'
            else:
                masked_value = value
            logger.info(f"✅ {var}: {masked_value}")
        else:
            logger.warning(f"❌ {var}: НЕ НАЙДЕН")
            all_vars_found = False

    if not all_vars_found:
        logger.warning("Не все переменные найдены в .env файле!")

    # 🎯 2. ЗАГРУЖАЕМ НАСТРОЙКИ ИЗ .env
    logger.info("Загрузка настроек из .env")
    try:
        settings_manager.setup_from_env()
        logger.info("Настройки загружены успешно")
    except Exception as e:
        logger.error("Ошибка загрузки настроек", e)
        return

    # 🎯 3. ПРОВЕРКА РЕЗУЛЬТАТОВ ЗАГРУЗКИ
    logger.info("Проверка результатов загрузки")
    config = settings_manager.config

    # Проверяем пресет
    expected_preset = os.getenv('TRADING_PRESET', 'medium').upper()
    actual_preset = config.trading_preset.value.upper()
    preset_status = "✅" if expected_preset == actual_preset else "❌"
    logger.info(f"{preset_status} Пресет: ожидался {expected_preset}, получен {actual_preset}")

    # Проверяем Telegram
    telegram_expected = bool(os.getenv('TELEGRAM_BOT_TOKEN') and os.getenv('TELEGRAM_CHAT_ID'))
    telegram_actual = config.telegram_enabled
    telegram_status = "✅" if telegram_expected == telegram_actual else "❌"
    logger.info(
        f"{telegram_status} Telegram: ожидался {'ВКЛ' if telegram_expected else 'ВЫКЛ'}, получен {'ВКЛ' if telegram_actual else 'ВЫКЛ'}")

    # Проверяем режим
    expected_mode = os.getenv('OPERATION_MODE', 'paper_trading').upper()
    actual_mode = config.operation_mode.value.upper()
    mode_status = "✅" if expected_mode == actual_mode else "❌"
    logger.info(f"{mode_status} Режим: ожидался {expected_mode}, получен {actual_mode}")

    # 🎯 4. ПОКАЗЫВАЕМ ТЕКУЩИЕ НАСТРОЙКИ
    print("\n" + "=" * 60)
    print("🎛️  ТЕКУЩИЕ НАСТРОЙКИ СИГНАЛОВ")
    print("=" * 60)

    frequency = settings_manager.get_signal_frequency_settings()
    print(f"📊 Режим: {config.operation_mode.value.upper()}")
    print(f"🎯 Пресет: {frequency['preset'].upper()}")
    print(f"📊 Качество: уверенность {frequency['min_confidence']:.1%}, сила {frequency['min_trend_strength']:.1%}")
    print(f"🔍 Сканирование: {frequency['max_symbols']} монет, каждые {frequency['scan_interval']}сек")
    print(f"💎 Фильтры: объем >${frequency['min_volume']:,.0f}, ТФ: {', '.join(frequency['timeframes'])}")
    print(f"📈 Лимиты: {frequency['max_positions']} позиций, риск {frequency['risk_per_trade']}%")
    print(f"📱 Telegram: {'✅ ВКЛ' if config.telegram_enabled else '❌ ВЫКЛ'}")
    print(f"🔑 API ключи: {'✅ ЕСТЬ' if config.bybit_api_key else '❌ НЕТ'}")

    if config.operation_mode == OperationMode.LIVE_TRADING:
        print("🚨 ВНИМАНИЕ: РЕАЛЬНАЯ ТОРГОВЛЯ - РИСК ПОТЕРИ ДЕНЕГ!")

    print("=" * 60)

    # 🎯 5. ПРОВЕРЯЕМ КОНФИГУРАЦИЮ
    logger.info("Проверка конфигурации")
    errors = config.validate()
    if errors:
        logger.error("Ошибки конфигурации:")
        for error in errors:
            logger.error(f"❌ {error}")
        logger.info("Исправьте ошибки в .env файле и перезапустите бота")
        return
    else:
        logger.info("✅ Конфигурация проверена успешно!")

    # 🎯 6. ВЫВОДИМ ПОЛНУЮ СВОДКУ
    config.print_summary()

    # 🎯 7. ЗАПУСК БОТА
    logger.info("Запуск основной программы")
    try:
        bot = GandalfTradingBot(config)
        if await bot.initialize():
            logger.info("✅ Все компоненты инициализированы успешно!")
            logger.info("🎯 Бот запущен и начинает работу...")
            await bot.start()
        else:
            logger.error("❌ Ошибка инициализации компонентов бота")
            sys.exit(1)

    except KeyboardInterrupt:
        logger.info("Остановка бота по запросу пользователя")
    except Exception as e:
        logger.error("Критическая ошибка", e)
        import traceback
        logger.error(f"Детали ошибки: {traceback.format_exc()}")
        sys.exit(1)
    finally:
        logger.info("Завершение работы Gandalf Trading Bot 3.0")


if __name__ == "__main__":
    # 🎯 ДОПОЛНИТЕЛЬНАЯ ПРОВЕРКА СРЕДЫ
    print("🔍 Проверка окружения...")

    # Проверяем наличие .env файла
    env_file = '.env'
    if os.path.exists(env_file):
        print(f"✅ .env файл найден: {env_file}")
    else:
        print(f"❌ .env файл не найден: {env_file}")
        print("💡 Создайте .env файл в корне проекта")
        sys.exit(1)

    # Запускаем основную функцию
    asyncio.run(main())