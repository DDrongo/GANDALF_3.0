"""
Сканер для поиска трендовых откатов
TODO: Многоуровневое сканирование
"""
import asyncio

class SignalScanner:
    def __init__(self, event_bus):
        self.event_bus = event_bus

    async def start_scanning(self):
        pass
