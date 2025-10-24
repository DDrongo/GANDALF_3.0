import asyncio
import logging
import aiohttp
import numpy as np
from typing import Dict, List, Optional
from core.component import Component
from config.settings import Settings

logger = logging.getLogger('gandalf.scanner')


class FibonacciScanner(Component):
    """Упрощённый сканер - ТОЛЬКО поиск сигналов"""

    def __init__(self, event_bus, calculator=None):  # 🔥 ТОЛЬКО event_bus и calculator!
        super().__init__('scanner', Settings.SCANNER['enabled'])
        self.event_bus = event_bus  # 🔥 НЕТ database_manager, НЕТ telegram!
        self.calculator = calculator
        self.session = None
        self.scan_interval = Settings.SCANNER['scan_interval']
        self._shutdown = False

    async def _initialize(self) -> bool:
        """Инициализация сканера"""
        if not self.enabled:
            return True

        self.session = aiohttp.ClientSession()
        self.logger.info("🔍 FibonacciScanner инициализирован")
        return True

    async def _start(self) -> None:
        """Запуск сканера"""
        if not self.enabled:
            return

        self.logger.info("🔍 FibonacciScanner запущен")

        # 🔥 ДАЁМ ВРЕМЯ ДРУГИМ КОМПОНЕНТАМ ПОДПИСАТЬСЯ
        await asyncio.sleep(3)
        self.logger.info("🔍 Начинаю сканирование...")

        while not self._shutdown:
            try:
                # 🔥 ПРОСТОЙ ТЕСТ - создаём fake сигнал каждые 10 секунд
                await self._create_test_signal()
                await asyncio.sleep(10)

            except Exception as e:
                logger.error(f"❌ Ошибка сканирования: {e}")
                await asyncio.sleep(10)

    async def _stop(self) -> None:
        """Остановка сканера"""
        self._shutdown = True
        if self.session:
            await self.session.close()
        self.logger.info("🔍 FibonacciScanner остановлен")

    async def _create_test_signal(self):
        """🔥 ТЕСТОВЫЙ МЕТОД - создаём fake сигнал"""
        import random

        symbols = ["BTC", "ETH", "ADA", "DOT", "LINK"]
        symbol = random.choice(symbols)

        test_signal = {
            'symbol': symbol,
            'direction': random.choice(["BUY", "SELL"]),
            'current_price': round(random.uniform(100, 50000), 2),
            'swing_low': round(random.uniform(100, 50000), 2),
            'swing_high': round(random.uniform(100, 50000), 2),
            'movement_percent': round(random.uniform(3.0, 15.0), 2),
            'entry_prices': [round(random.uniform(100, 50000), 2) for _ in range(3)],
            'tp_prices': [round(random.uniform(100, 50000), 2) for _ in range(3)],
            'sl_price': round(random.uniform(100, 50000), 2),
            'is_test': True  # 🔥 Помечаем как тестовый сигнал
        }

        self.logger.info(f"🎯 Тестовый сигнал создан: {symbol} {test_signal['direction']}")

        # 🔥 ОТПРАВЛЯЕМ СОБЫТИЕ, а не сохраняем в БД напрямую!
        await self.event_bus.emit('FIBONACCI_SIGNAL_FOUND', test_signal)