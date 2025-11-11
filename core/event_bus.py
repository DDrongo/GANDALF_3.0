import asyncio
from typing import Dict, List, Callable, Any
from enum import Enum
from dataclasses import dataclass
from datetime import datetime
from utils.logger import get_module_logger


class EventType(Enum):
    INFO = "info"
    ERROR = "error"
    SCAN_STARTED = "scan_started"
    SCAN_COMPLETED = "scan_completed"
    TREND_SETUP_FOUND = "trend_setup_found"
    SIGNAL_CREATED = "signal_created"  # 🆕 НОВОЕ: Создание нового сигнала
    POSITION_OPENED = "position_opened"
    POSITION_CLOSED = "position_closed"
    PRICE_UPDATE = "price_update"  # 🆕 НОВОЕ: Обновление цены
    LIMIT_ORDER_ACTIVATED = "limit_order_activated"  # 🆕 НОВОЕ: Активация лимитного ордера
    DATABASE_UPDATED = "database_updated"  # 🆕 НОВОЕ: Обновление базы данных


@dataclass
class Event:
    event_type: EventType
    data: Dict[str, Any]
    timestamp: datetime
    source: str


class EventBus:
    def __init__(self):
        self._subscribers: Dict[EventType, List[Callable]] = {}
        self.logger = get_module_logger(__name__)
        self.logger.info("🚀 Event Bus инициализирован с расширенными типами событий")

    def subscribe(self, event_type: EventType, callback: Callable):
        """Подписка на тип события"""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []

        if callback not in self._subscribers[event_type]:
            self._subscribers[event_type].append(callback)
            self.logger.debug(f"✅ Подписка на {event_type.value} от {callback.__module__}")

    def unsubscribe(self, event_type: EventType, callback: Callable):
        """Отписка от типа события"""
        if event_type in self._subscribers and callback in self._subscribers[event_type]:
            self._subscribers[event_type].remove(callback)
            self.logger.debug(f"❌ Отписка от {event_type.value} от {callback.__module__}")

    async def publish(self, event: Event):
        """Публикация события для всех подписчиков"""
        event_type = event.event_type

        if event_type in self._subscribers:
            self.logger.debug(f"📢 Публикация {event_type.value} от {event.source}")

            for callback in self._subscribers[event_type]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(event)
                    else:
                        callback(event)
                except Exception as e:
                    self.logger.error(f"❌ Ошибка в обработчике {event_type.value}: {e}")

    def get_subscriber_count(self, event_type: EventType) -> int:
        """Получить количество подписчиков на тип события"""
        return len(self._subscribers.get(event_type, []))

    def get_all_subscriptions(self) -> Dict[EventType, List[str]]:
        """Получить информацию о всех подписках (для отладки)"""
        subscriptions = {}
        for event_type, callbacks in self._subscribers.items():
            subscriptions[event_type] = [f"{cb.__module__}.{cb.__name__}" for cb in callbacks]
        return subscriptions


# Глобальный экземпляр Event Bus
event_bus = EventBus()