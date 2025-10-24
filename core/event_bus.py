# core/event_bus.py
import logging
from typing import Dict, List, Callable, Any
import asyncio
from core.component import Component  # 🔥 ДОБАВЛЯЕМ!

logger = logging.getLogger('gandalf.event_bus')


class EventBus(Component):  # 🔥 НАСЛЕДУЕМ ОТ COMPONENT!
    """Простая шина событий для связи между компонентами"""

    def __init__(self):
        super().__init__('event_bus', True)  # 🔥 ВЫЗЫВАЕМ РОДИТЕЛЬСКИЙ КОНСТРУКТОР
        self.subscribers: Dict[str, List[Callable]] = {}

    async def _initialize(self) -> bool:
        """Инициализация EventBus"""
        self.logger.info("📢 EventBus инициализирован")
        return True

    async def _start(self) -> None:
        """Запуск EventBus"""
        self.logger.info("📢 EventBus запущен")

    async def _stop(self) -> None:
        """Остановка EventBus"""
        self.logger.info("📢 EventBus остановлен")

    def subscribe(self, event_type: str, handler: Callable):
        """Подписка на событие"""
        if event_type not in self.subscribers:
            self.subscribers[event_type] = []
        self.subscribers[event_type].append(handler)
        self.logger.debug(f"✅ Подписка на событие: {event_type}")

    async def emit(self, event_type: str, data: Any):
        """Отправка события всем подписчикам"""
        if event_type not in self.subscribers:
            return

        self.logger.debug(f"📢 Событие {event_type}: {len(self.subscribers[event_type])} подписчиков")

        # Вызываем всех подписчиков асинхронно
        tasks = []
        for handler in self.subscribers[event_type]:
            task = asyncio.create_task(handler(data))
            tasks.append(task)

        # Ждём завершения всех обработчиков
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    def get_stats(self) -> Dict:
        """Статистика подписок"""
        return {
            event_type: len(handlers)
            for event_type, handlers in self.subscribers.items()
        }