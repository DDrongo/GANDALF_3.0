"""
Трекер цен через WebSocket
TODO: Подписка на цены активных символов
"""
import asyncio
import websockets

class PriceTracker:
    def __init__(self, event_bus):
        self.event_bus = event_bus

    async def start_tracking(self):
        pass
