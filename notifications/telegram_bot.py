"""
Telegram бот для уведомлений
TODO: Отправка сигналов и уведомлений
"""
import aiohttp

class TelegramBot:
    def __init__(self, event_bus):
        self.event_bus = event_bus

    async def start(self):
        pass
