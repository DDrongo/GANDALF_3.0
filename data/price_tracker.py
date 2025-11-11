import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime
from dataclasses import dataclass
from core.event_bus import Event, EventType, event_bus
from core.position_manager import Position, PositionStatus
from data.api_client import BybitAPIClient
from utils.logger import get_module_logger


@dataclass
class PriceUpdate:
    symbol: str
    price: float
    timestamp: datetime
    volume: float = 0.0


class PriceTracker:
    def __init__(self, event_bus, config, position_manager=None):
        self.event_bus = event_bus
        self.config = config  # 🆕 СОХРАНЯЕМ КОНФИГ
        self.position_manager = position_manager
        self.logger = get_module_logger(__name__)

        self.api_client: Optional[BybitAPIClient] = None
        self.current_prices: Dict[str, float] = {}
        self.is_tracking = False
        self.tracking_task = None
        self.update_counter = 0
        self.error_count = 0

        self._register_event_handlers()

    async def initialize(self):
        try:
            self.api_client = BybitAPIClient(self.config)  # 🆕 ПЕРЕДАЕМ КОНФИГ
            if await self.api_client.test_connection():
                self.logger.info(
                    f"✅ PriceTracker: API клиент инициализирован для РЕАЛЬНЫХ цен (timeout: {self.config.timeout}s)")
                return True
            else:
                self.logger.warning("⚠️ PriceTracker: Проблемы с подключением к API")
                return False
        except Exception as e:
            self.logger.error(f"❌ Ошибка инициализации PriceTracker: {e}")
            return False

    def _register_event_handlers(self):
        """🎯 РЕГИСТРАЦИЯ ОБРАБОТЧИКОВ СОБЫТИЙ В EVENT BUS"""
        self.event_bus.subscribe(EventType.POSITION_OPENED, self.on_position_opened)
        self.event_bus.subscribe(EventType.POSITION_CLOSED, self.on_position_closed)
        self.event_bus.subscribe(EventType.SIGNAL_CREATED, self.on_signal_created)
        self.logger.info("✅ PriceTracker зарегистрирован в Event Bus")

    async def on_position_opened(self, event: Event):
        """Обработка открытия позиции - начинаем отслеживание"""
        symbol = event.data['symbol']
        entry_price = event.data['entry_price']
        if symbol not in self.current_prices:
            self.current_prices[symbol] = entry_price
        self.logger.info(f"🎯 Начато отслеживание позиции: {symbol}")

    async def on_position_closed(self, event: Event) -> None:
        """Обработка закрытия позиции"""
        symbol = event.data['symbol']
        self.logger.debug(f"📝 PriceTracker: прекращено отслеживание {symbol}")

    async def on_signal_created(self, event: Event):
        """🎯 ОБРАБОТКА СОЗДАНИЯ НОВОГО СИГНАЛА - НАЧИНАЕМ ОТСЛЕЖИВАНИЕ"""
        try:
            setup = event.data['setup']
            symbol = setup.symbol

            if symbol not in self.current_prices:
                # Получаем текущую цену для нового символа
                current_price = await self._get_real_price(symbol)
                if current_price:
                    self.current_prices[symbol] = current_price
                    self.logger.info(f"🎯 Начато отслеживание цены для нового сигнала: {symbol} @ ${current_price:.4f}")
                else:
                    self.logger.warning(f"⚠️ Не удалось получить цену для нового сигнала: {symbol}")

        except Exception as e:
            self.logger.error(f"❌ Ошибка обработки нового сигнала: {e}")

    async def start_tracking(self):
        """Запуск отслеживания цен"""
        if self.is_tracking:
            return

        await self.initialize()
        self.is_tracking = True
        self.logger.info(f"🚀 Запуск Price Tracker с РЕАЛЬНЫМИ ценами (интервал: {self.config.price_update_interval}s)")
        self.tracking_task = asyncio.create_task(self._tracking_loop())

    async def _tracking_loop(self):
        """🎯 ОСНОВНОЙ ЦИКЛ ОТСЛЕЖИВАНИЯ С EVENT BUS"""
        self.update_counter = 0

        while self.is_tracking:
            try:
                symbols_to_track = set()

                # 🆕 БЕЗОПАСНАЯ ПРОВЕРКА position_manager
                if self.position_manager:
                    # Добавляем символы из активных позиций
                    open_positions = self.position_manager.get_open_positions()
                    if open_positions:
                        symbols_to_track.update(pos.symbol for pos in open_positions.values())

                    # Добавляем символы из pending LIMIT ордеров
                    if hasattr(self.position_manager, 'multi_entry_setups'):
                        pending_symbols = list(self.position_manager.multi_entry_setups.keys())
                        symbols_to_track.update(pending_symbols)
                else:
                    # 🆕 РЕЗЕРВНАЯ ЛОГИКА ЕСЛИ position_manager НЕДОСТУПЕН
                    self.logger.debug("⚠️ PositionManager недоступен, отслеживаем все активные сигналы")
                    # Можно добавить логику получения символов из базы данных

                if symbols_to_track:
                    await self._update_real_prices(list(symbols_to_track))

                    # Публикуем события обновления цены
                    for symbol in symbols_to_track:
                        if symbol in self.current_prices:
                            current_price = self.current_prices[symbol]
                            await self.event_bus.publish(Event(
                                event_type=EventType.PRICE_UPDATE,
                                data={
                                    'symbol': symbol,
                                    'price': current_price,
                                    'timestamp': datetime.now()
                                },
                                timestamp=datetime.now(),
                                source='price_tracker'
                            ))

                    # 🆕 УБИРАЕМ ВЫЗОВ _log_tracking_status который требует position_manager
                    if self.update_counter % 10 == 0:
                        self.logger.info(f"📊 PriceTracker: отслеживается {len(symbols_to_track)} символов")

                    self.update_counter += 1
                else:
                    if self.update_counter % 30 == 0:
                        self.logger.debug("📊 Нет активных позиций для отслеживания")
                    await asyncio.sleep(5)
                    self.update_counter += 1
                    continue

                # 🆕 ИСПОЛЬЗУЕМ ИНТЕРВАЛ ИЗ КОНФИГА
                await asyncio.sleep(self.config.price_update_interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                self.error_count += 1
                self.logger.error(f"❌ Ошибка в Price Tracker: {e}")
                await asyncio.sleep(5)

    async def _update_real_prices(self, symbols: List[str]):
        """Обновление реальных цен для списка символов"""
        for symbol in symbols:
            try:
                real_price = await self._get_real_price(symbol)
                if real_price:
                    self.current_prices[symbol] = real_price
                    self.logger.debug(f"📈 Обновлена цена {symbol}: ${real_price:.4f}")
            except Exception as e:
                self.logger.error(f"❌ Ошибка обновления цены {symbol}: {e}")

    async def _get_real_price(self, symbol: str) -> Optional[float]:
        """Получение реальной цены с биржи"""
        try:
            if not self.api_client:
                return None

            ticker_data = await self.api_client.get_ticker(symbol)
            if not ticker_data:
                return None

            if 'list' in ticker_data and ticker_data['list']:
                ticker_info = ticker_data['list'][0]
                last_price_str = ticker_info.get('lastPrice')

                if last_price_str:
                    try:
                        price = float(last_price_str)
                        if self._is_realistic_price(symbol, price):
                            return price
                        else:
                            self.logger.warning(f"🚨 Нереальная цена для {symbol}: ${price:.4f}")
                            return None
                    except ValueError as e:
                        self.logger.error(f"❌ Ошибка конвертации цены '{last_price_str}' для {symbol}: {e}")
                        return None

            return None

        except Exception as e:
            self.logger.error(f"❌ Ошибка получения цены {symbol}: {e}")
            return None

    def _is_realistic_price(self, symbol: str, price: float) -> bool:
        """Проверка реалистичности цены"""
        # 🆕 ИСПОЛЬЗУЕМ КОНФИГ ДЛЯ ПРОВЕРКИ РЕАЛИСТИЧНОСТИ ЦЕН
        if self.config.price_tolerance_pct <= 0:
            return True

        realistic_ranges = {
            'BTCUSDT': (10000, 200000),
            'ETHUSDT': (500, 20000),
            'ADAUSDT': (0.1, 10),
            'BNBUSDT': (100, 5000),
            'XRPUSDT': (0.1, 10),
            'SOLUSDT': (10, 1000)
        }
        min_price, max_price = realistic_ranges.get(symbol, (0, float('inf')))
        return min_price <= price <= max_price

    def _calculate_unrealized_pnl(self, position: Position, current_price: float) -> float:
        """Расчет незакрытого PnL"""
        if position.direction == "long":
            return (current_price - position.entry_price) * position.quantity
        else:
            return (position.entry_price - current_price) * position.quantity

    async def stop_tracking(self):
        """Остановка отслеживания"""
        self.is_tracking = False

        if self.tracking_task and not self.tracking_task.done():
            self.tracking_task.cancel()
            try:
                await self.tracking_task
            except asyncio.CancelledError:
                pass

        if self.api_client:
            await self.api_client.close()

        self.logger.info("🛑 Price Tracker остановлен")

    def get_current_price(self, symbol: str) -> Optional[float]:
        """Получение текущей цены символа"""
        return self.current_prices.get(symbol)

    def get_portfolio_unrealized_pnl(self) -> float:
        """Расчет общего незакрытого PnL портфеля"""
        if not self.position_manager:
            return 0.0

        total_pnl = 0.0
        open_positions = self.position_manager.get_open_positions()

        for symbol, position in open_positions.items():
            if symbol in self.current_prices:
                pnl = self._calculate_unrealized_pnl(position, self.current_prices[symbol])
                total_pnl += pnl

        return total_pnl

    def get_tracking_stats(self) -> Dict[str, Any]:
        """Получение статистики отслеживания"""
        open_positions_count = 0
        multi_entry_setups_count = 0

        if self.position_manager:
            open_positions = self.position_manager.get_open_positions()
            open_positions_count = len(open_positions)

            if hasattr(self.position_manager, 'multi_entry_setups'):
                multi_entry_setups_count = len(self.position_manager.multi_entry_setups)

        return {
            'is_tracking': self.is_tracking,
            'update_counter': self.update_counter,
            'tracked_symbols': len(self.current_prices),
            'open_positions': open_positions_count,
            'unrealized_pnl': self.get_portfolio_unrealized_pnl(),
            'multi_entry_setups': multi_entry_setups_count,
            'using_real_prices': self.api_client is not None,
            'error_count': self.error_count,
            'config_timeout': self.config.timeout,  # 🆕 ДОБАВЛЯЕМ ИНФО О КОНФИГЕ
            'config_price_interval': self.config.price_update_interval
        }

    async def health_check(self) -> Dict[str, Any]:
        """🆕 ПРОВЕРКА ЗДОРОВЬЯ ТРЕКЕРА"""
        return {
            'is_tracking': self.is_tracking,
            'symbols_tracked': len(self.current_prices),
            'api_connected': self.api_client is not None,
            'last_update': datetime.now(),
            'errors_count': self.error_count,
            'update_counter': self.update_counter,
            'config_timeout': self.config.timeout,
            'config_price_interval': self.config.price_update_interval
        }