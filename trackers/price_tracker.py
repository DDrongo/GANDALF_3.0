import asyncio
import logging
import websockets
import json
from typing import Dict, Set, Optional, List
from core.component import Component
from config.settings import Settings

logger = logging.getLogger('gandalf.tracker')

class PriceTracker(Component):
    """Трекер цен через WebSocket с реальным подключением к Bybit"""

    def __init__(self):
        super().__init__('tracker', True)
        self.websocket = None
        self.position_manager = None
        self.tracked_symbols: Set[str] = set()
        self._shutdown = False
        self.reconnect_delay = Settings.TRACKER['reconnect_delay']

    async def _initialize(self) -> bool:
        """Инициализация трекера"""
        self.logger.info("📡 PriceTracker инициализирован")
        return True

    async def _start(self) -> None:
        """Запуск трекера с WebSocket подключением"""
        self.logger.info("📡 PriceTracker запущен")

        while not self._shutdown:
            try:
                await self._run_websocket()
            except Exception as e:
                logger.error(f"❌ WebSocket ошибка: {e}, переподключение через {self.reconnect_delay}сек")
                await asyncio.sleep(self.reconnect_delay)

    async def _stop(self) -> None:
        """Остановка трекера"""
        self._shutdown = True
        if self.websocket:
            await self.websocket.close()
        self.logger.info("📡 PriceTracker остановлен")

    async def _run_websocket(self):
        """Основной цикл WebSocket подключения"""
        try:
            async with websockets.connect(
                    Settings.BYBIT['ws_url'],
                    ping_interval=20,
                    ping_timeout=10,
                    close_timeout=10
            ) as websocket:
                self.websocket = websocket
                self.logger.info("✅ WebSocket подключен к Bybit")

                # Подписываемся на отслеживаемые символы
                await self._update_subscriptions()

                # Слушаем сообщения
                async for message in websocket:
                    if self._shutdown:
                        break
                    await self._handle_websocket_message(message)

        except websockets.exceptions.ConnectionClosed as e:
            logger.warning(f"🔌 WebSocket соединение закрыто: {e}")
        except Exception as e:
            logger.error(f"❌ WebSocket ошибка: {e}")

    async def _handle_websocket_message(self, message: str):
        """Обработка сообщений WebSocket"""
        try:
            data = json.loads(message)

            # Обрабатываем ticker данные
            if 'topic' in data and 'tickers.' in data['topic']:
                await self._process_ticker_data(data)

            # Обрабатываем ответы на подписки
            elif 'op' in data and 'success' in data:
                if data['success']:
                    logger.debug("✅ WebSocket операция успешна")
                else:
                    logger.error(f"❌ WebSocket ошибка: {data.get('retMsg', 'Unknown')}")

        except json.JSONDecodeError:
            logger.error(f"❌ Невалидный JSON WebSocket: {message}")
        except Exception as e:
            logger.error(f"❌ Ошибка обработки WebSocket сообщения: {e}")

    async def _process_ticker_data(self, data: Dict):
        """Обработка данных ticker"""
        try:
            topic = data.get('topic', '')
            symbol = topic.replace('tickers.', '').replace('USDT', '')

            ticker_data = data.get('data', {})
            current_price = None

            # Получаем цену из данных Bybit
            if 'lastPrice' in ticker_data and ticker_data['lastPrice']:
                current_price = float(ticker_data['lastPrice'])

            if current_price is not None and self.position_manager:
                # Передаем обновление цены в PositionManager
                await self.position_manager.handle_price_update(symbol, current_price)

        except Exception as e:
            logger.error(f"❌ Ошибка обработки ticker данных: {e}")

    async def _update_subscriptions(self):
        """Обновление подписок WebSocket"""
        try:
            if not self.websocket:
                return

            # Получаем активные сигналы для подписки
            if hasattr(self.position_manager, 'database_manager') and self.position_manager.database_manager:
                active_signals = await self.position_manager.database_manager.get_active_signals()
                symbols_to_track = {s['symbol'] for s in active_signals}

                # Подписываемся на новые символы
                new_symbols = symbols_to_track - self.tracked_symbols
                if new_symbols:
                    await self._subscribe_to_symbols(list(new_symbols))

                # Отписываемся от старых символов
                old_symbols = self.tracked_symbols - symbols_to_track
                if old_symbols:
                    await self._unsubscribe_from_symbols(list(old_symbols))

                self.tracked_symbols = symbols_to_track

        except Exception as e:
            logger.error(f"❌ Ошибка обновления подписок: {e}")

    async def _subscribe_to_symbols(self, symbols: List[str]):
        """Подписка на символы в WebSocket"""
        if not symbols or not self.websocket:
            return

        try:
            subscription_args = [f"tickers.{symbol}USDT" for symbol in symbols]

            subscribe_message = {
                "op": "subscribe",
                "args": subscription_args
            }

            await self.websocket.send(json.dumps(subscribe_message))
            logger.info(f"✅ Подписка WebSocket на {len(symbols)} символов: {symbols}")

        except Exception as e:
            logger.error(f"❌ Ошибка подписки WebSocket: {e}")

    async def _unsubscribe_from_symbols(self, symbols: List[str]):
        """Отписка от символов в WebSocket"""
        if not symbols or not self.websocket:
            return

        try:
            subscription_args = [f"tickers.{symbol}USDT" for symbol in symbols]

            unsubscribe_message = {
                "op": "unsubscribe",
                "args": subscription_args
            }

            await self.websocket.send(json.dumps(unsubscribe_message))
            logger.info(f"❌ Отписка WebSocket от {len(symbols)} символов: {symbols}")

        except Exception as e:
            logger.error(f"❌ Ошибка отписки WebSocket: {e}")

    async def subscribe_to_symbol(self, symbol: str) -> bool:
        """Ручная подписка на символ"""
        try:
            if symbol not in self.tracked_symbols:
                self.tracked_symbols.add(symbol)
                await self._subscribe_to_symbols([symbol])
            return True
        except Exception as e:
            logger.error(f"❌ Ошибка подписки на {symbol}: {e}")
            return False
