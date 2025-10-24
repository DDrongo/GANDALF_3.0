#!/usr/bin/env python3
import asyncio
import logging
import sys
from core.bot_core import GandalfBot
from core.event_bus import EventBus
from database.models import DatabaseManager
from managers.capital_manager import CapitalManager
from managers.position_manager import PositionManager
from managers.signal_manager import SignalManager
from scanners.fibonacci_scanner import FibonacciScanner
from trackers.price_tracker import PriceTracker
from calculators.fibonacci_calculator import FibonacciCalculator
from ui.telegram_bot import TelegramBot
from monitoring.monitor import GandalfMonitor

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('gandalf_v3.log')
    ]
)

logger = logging.getLogger('gandalf')


async def main():
    """Основная функция запуска с Event Bus"""
    logger.info("🧙‍♂️ Запуск Gandalf Trading Bot 3.0 (Event Bus тест)")

    # 🔥 1. СОЗДАЁМ EVENT BUS ПЕРВЫМ!
    event_bus = EventBus()

    # Создаем экземпляр бота
    bot = GandalfBot()

    try:
        # 🔥 2. СОЗДАЁМ КОМПОНЕНТЫ С EVENT BUS
        database = DatabaseManager()
        capital = CapitalManager()
        calculator = FibonacciCalculator()
        telegram = TelegramBot()

        # 🔥 3. СОЗДАЁМ СИГНАЛ МЕНЕДЖЕР (подписывается на события)
        signal_manager = SignalManager(
            event_bus=event_bus,
            database_manager=database,
            telegram_bot=telegram
        )

        # 🔥 4. СОЗДАЁМ СКАНЕР (только отправляет события)
        scanner = FibonacciScanner(
            event_bus=event_bus,
            calculator=calculator
        )

        # 🔥 5. ОСТАЛЬНЫЕ КОМПОНЕНТЫ (пока без изменений)
        tracker = PriceTracker()
        position = PositionManager(
            capital_manager=capital,
            database_manager=database,
            calculator=calculator,
            telegram_bot=telegram
        )

        # Настраиваем зависимости (пока старым способом)
        tracker.position_manager = position
        position.tracker = tracker

        # 🔥 6. РЕГИСТРИРУЕМ ВСЕ КОМПОНЕНТЫ
        bot.register_component('event_bus', event_bus)
        bot.register_component('database', database)
        bot.register_component('capital', capital)
        bot.register_component('calculator', calculator)
        bot.register_component('scanner', scanner)
        bot.register_component('tracker', tracker)
        bot.register_component('position', position)
        bot.register_component('telegram', telegram)
        bot.register_component('signal_manager', signal_manager)

        # Инициализируем бота
        if await bot.initialize():
            logger.info("✅ Все компоненты инициализированы, запускаем...")

            # 🔥 ПРОВЕРЯЕМ СТАТИСТИКУ ПОСЛЕ ИНИЦИАЛИЗАЦИИ
            stats = event_bus.get_stats()
            logger.info(f"📊 Статистика EventBus после инициализации: {stats}")

            # 🔥 ЗАПУСКАЕМ МОНИТОРИНГ (ТОЛЬКО ОДИН РАЗ!)
            monitor = GandalfMonitor(bot)
            monitor_task = asyncio.create_task(monitor.start_monitoring())

            # 🔥 ДАЁМ ВРЕМЯ ВСЕМ КОМПОНЕНТАМ ЗАПУСТИТЬСЯ
            await asyncio.sleep(2)

            # 🔥 ПРОВЕРЯЕМ СТАТИСТИКУ ПОСЛЕ ЗАПУСКА
            stats_after_start = event_bus.get_stats()
            logger.info(f"📊 Статистика EventBus после запуска: {stats_after_start}")

            # Запускаем основной бот
            await bot.start()

            # Останавливаем мониторинг при завершении
            monitor_task.cancel()
            try:
                await monitor_task
            except asyncio.CancelledError:
                pass

        else:
            logger.error("❌ Не удалось инициализировать бота")

    except KeyboardInterrupt:
        logger.info("🛑 Остановка по запросу пользователя")
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}")
        import traceback
        logger.error(traceback.format_exc())
    finally:
        await bot.stop()
        logger.info("👋 Gandalf Bot 3.0 завершил работу")


if __name__ == "__main__":
    asyncio.run(main())