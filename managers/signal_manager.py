# managers/signal_manager.py
import logging
from typing import Dict
from core.component import Component

logger = logging.getLogger('gandalf.signal_manager')


class SignalManager(Component):
    """Менеджер сигналов - обрабатывает новые Fibonacci сигналы"""

    def __init__(self, event_bus, database_manager=None, telegram_bot=None):
        super().__init__('signal_manager', True)
        self.event_bus = event_bus
        self.database_manager = database_manager
        self.telegram_bot = telegram_bot

    async def _initialize(self) -> bool:
        # 🔥 ПОДПИСКА И ЛОГИРОВАНИЕ В ОДНОМ МЕТОДЕ!
        self.event_bus.subscribe('FIBONACCI_SIGNAL_FOUND', self.handle_new_signal)
        self.logger.info(f"📨 SignalManager подписан на FIBONACCI_SIGNAL_FOUND")

        # 🔥 ПРОВЕРЯЕМ ПОДПИСКУ
        stats = self.event_bus.get_stats()
        self.logger.info(f"📊 Статистика EventBus в SignalManager: {stats}")

        return True

    async def _start(self) -> None:
        self.logger.info("📨 SignalManager запущен")

    async def _stop(self) -> None:
        self.logger.info("📨 SignalManager остановлен")

    async def handle_new_signal(self, signal_data: Dict):
        """Обработка нового Fibonacci сигнала"""
        try:
            self.logger.info(f"📨 Получен новый сигнал: {signal_data['symbol']}")

            # 1. Сохраняем в БД (если есть database_manager)
            signal_id = None
            if self.database_manager:
                signal_id = await self.database_manager.save_signal(signal_data)
                self.logger.info(f"💾 Сигнал сохранен в БД: #{signal_id}")

            # 2. Отправляем в Telegram (если есть telegram_bot)
            if self.telegram_bot and self.telegram_bot.enabled:
                if signal_id:
                    signal_data['id'] = signal_id
                await self.telegram_bot.notify_signal(signal_data)
                self.logger.info(f"📱 Уведомление отправлено в Telegram")

            # 3. Можем добавить другие действия...
            # - Проверка лимитов
            # - Активация трекинга
            # - и т.д.

            self.logger.info(f"✅ Сигнал {signal_data['symbol']} полностью обработан")

        except Exception as e:
            self.logger.error(f"❌ Ошибка обработки сигнала: {e}")