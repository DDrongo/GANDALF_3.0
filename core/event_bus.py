# core/event_bus.py
"""
Упрощенная шина событий
"""

import asyncio
import logging
from typing import Dict, List, Callable, Any
from enum import Enum
from dataclasses import dataclass
from datetime import datetime

class EventType(Enum):
    INFO = "info"
    ERROR = "error"
    SCAN_STARTED = "scan_started"
    SCAN_COMPLETED = "scan_completed"
    TREND_SETUP_FOUND = "trend_setup_found"
    POSITION_OPENED = "position_opened"
    POSITION_CLOSED = "position_closed"

@dataclass
class Event:
    event_type: EventType
    data: Dict[str, Any]
    timestamp: datetime
    source: str

class EventBus:
    def __init__(self):
        self._subscribers: Dict[EventType, List[Callable]] = {}
        self.logger = logging.getLogger(__name__)

    def subscribe(self, event_type: EventType, callback: Callable):
        """Подписка на события"""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(callback)

    async def publish(self, event: Event):
        """Публикация события"""
        if event.event_type in self._subscribers:
            for callback in self._subscribers[event.event_type]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(event)
                    else:
                        callback(event)
                except Exception as e:
                    self.logger.error(f"Error in event handler: {e}")

# Создаем глобальный экземпляр event bus
event_bus = EventBus()  # Добавили эту строку!