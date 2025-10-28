"""
Центральная шина событий
TODO: Реализация publish/subscribe
"""
from typing import Dict, List
import asyncio

class EventBus:
    def __init__(self):
        self._subscribers = {}

    async def publish(self, event):
        pass

    def subscribe(self, event_type, callback):
        pass
