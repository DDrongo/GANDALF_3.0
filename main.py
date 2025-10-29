# main.py (обновленная версия)
"""
Gandalf Trading Bot - с модулем сканирования
"""

import asyncio
import logging
from config import create_default_config
from core.event_bus import Event, EventType, event_bus
from core.scanner import SignalScanner
from core.position_manager import PositionManager

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class SimpleTradingBot:
    def __init__(self):
        self.config = create_default_config()
        self.event_bus = event_bus
        self.scanner = SignalScanner(self.config)
        self.position_manager = PositionManager(self.config)
        # ДОБАВЛЯЕМ доступ к capital manager через position_manager
        self.capital_manager = self.position_manager.capital_manager
        self.is_running = False

    async def initialize(self):
        """Инициализация бота"""
        logger.info("🚀 Инициализация Gandalf Trading Bot...")

        # Подписка на события
        self.event_bus.subscribe(EventType.INFO, self.on_info)
        self.event_bus.subscribe(EventType.TREND_SETUP_FOUND, self.on_trend_setup_found)
        self.event_bus.subscribe(EventType.POSITION_OPENED, self.on_position_opened)

        logger.info(f"📊 Пресет: {self.config.preset.name}")
        logger.info(f"💼 Символы: {', '.join(self.config.symbols)}")
        logger.info(f"💰 Виртуальный капитал: ${self.config.virtual_capital:,.2f}")
        logger.info("✅ Бот инициализирован!")

        # Показываем начальную статистику капитала
        await self.show_capital_stats()

        return True

    async def on_info(self, event):
        """Обработка информационных событий"""
        logger.info(f"📢 {event.data.get('message')}")

    async def on_trend_setup_found(self, event):
        """Обработка найденных торговых сетапов"""
        setup = event.data['setup']
        logger.info(f"🎯 Найден сетап: {setup.symbol} {setup.timeframe.value} "
                    f"({setup.trend_direction}) - уверенность: {setup.confidence:.1%}")

    async def on_position_opened(self, event):
        """Обработка открытия позиции"""
        data = event.data
        logger.info(f"💰 Открыта позиция: {data['symbol']} {data['direction']} | "
                    f"Вход: {data['entry_price']:.2f}")

    async def show_capital_stats(self):
        """Показать статистику капитала"""
        stats = self.capital_manager.get_capital_stats()
        risk_metrics = self.capital_manager.get_risk_metrics()

        logger.info("💰 СТАТИСТИКА КАПИТАЛА:")
        logger.info(f"   Общий капитал: ${stats['total_capital']:.2f}")
        logger.info(f"   Доступный капитал: ${stats['available_capital']:.2f}")
        logger.info(f"   Выделенный капитал: ${stats['allocated_capital']:.2f}")
        logger.info(f"   Риск портфеля: {risk_metrics['current_portfolio_risk']:.1%}")

    async def start(self):
        """Запуск бота"""
        if self.is_running:
            return

        self.is_running = True
        logger.info("🎯 Запуск торгового бота...")

        try:
            # Главный цикл
            counter = 0
            while self.is_running and counter < 10:  # 10 итераций для теста
                # Публикуем событие начала сканирования
                await self.event_bus.publish(Event(
                    event_type=EventType.SCAN_STARTED,
                    data={'iteration': counter},
                    timestamp=None,
                    source='main'
                ))

                # Периодически показываем статистику капитала
                if counter % 3 == 0:  # Каждые 3 итерации
                    await self.show_capital_stats()

                counter += 1
                await asyncio.sleep(5)  # Сканируем каждые 5 секунд

            logger.info("⏹️ Тестовый прогон завершен!")

        except Exception as e:
            logger.error(f"❌ Ошибка: {e}")
        finally:
            await self.stop()

    async def stop(self):
        """Остановка бота"""
        if not self.is_running:
            return

        self.is_running = False
        logger.info("🛑 Остановка бота...")

        # Закрываем все открытые позиции
        await self.position_manager.close_all_positions()

        # Показываем статистику позиций
        stats = self.position_manager.get_position_stats()
        logger.info(f"📊 Итоговая статистика:")
        logger.info(f"   Всего позиций: {stats['total_positions']}")
        logger.info(f"   Открытых: {stats['open_positions']}")
        logger.info(f"   Закрытых: {stats['closed_positions']}")
        logger.info(f"   Общий PnL: ${stats['total_pnl']:.2f}")
        logger.info(f"   Win Rate: {stats['win_rate']:.1f}%")

        # Показываем статистику капитала
        await self.show_capital_stats()

        logger.info("👋 Бот остановлен!")


async def main():
    """Главная функция"""
    bot = SimpleTradingBot()

    try:
        if await bot.initialize():
            await bot.start()
    except KeyboardInterrupt:
        logger.info("🛑 Получен сигнал прерывания (Ctrl+C)")
        await bot.stop()
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}")
        await bot.stop()


if __name__ == "__main__":
    asyncio.run(main())