
import asyncio
from typing import List, Optional, Dict, Any
from datetime import datetime
from dataclasses import dataclass
from core.event_bus import Event, EventType, event_bus
from data.api_client import BybitAPIClient
from core.trend_analyzer import TrendAnalyzer
from utils.logger import get_module_logger


@dataclass
class TrendSetup:
    symbol: str
    trend_direction: str
    trend_strength: float
    confidence: float
    current_price: float
    swing_low: float
    swing_high: float
    timeframe: str
    volume_ratio: float = 1.0
    created_time: datetime = None

    def __post_init__(self):
        if self.created_time is None:
            self.created_time = datetime.now()


class SignalScanner:
    def __init__(self, event_bus, config):
        self.event_bus = event_bus
        self.config = config
        self.logger = get_module_logger(__name__)
        self.trend_analyzer = TrendAnalyzer()
        self.api_client: Optional[BybitAPIClient] = None
        self.is_scanning = False
        self.scan_task = None

    async def initialize(self):
        try:
            # Для тестового режима создаем клиент даже без API ключей
            if self.config.bybit_testnet and (not self.config.bybit_api_key or not self.config.bybit_api_secret):
                self.logger.warning("⚠️ API ключи не указаны, но используется TESTNET режим")
                self.api_client = BybitAPIClient(self.config)
            else:
                self.api_client = BybitAPIClient(self.config)

            if await self.api_client.test_connection():
                self.logger.info("✅ Scanner: API клиент инициализирован")
                return True
            else:
                self.logger.warning("⚠️ Scanner: Не удалось подключиться к API, но сканер продолжит работу")
                return True  # Возвращаем True чтобы бот продолжал работу
        except Exception as e:
            self.logger.warning(f"⚠️ Ошибка инициализации сканера: {e}, но сканер продолжит работу")
            return True  # Возвращаем True чтобы бот продолжал работу

    async def start_scanning(self):
        if self.is_scanning:
            return
        self.is_scanning = True
        self.logger.info("🔍 Запуск сканирования ТОП пар по ликвидности...")
        self.scan_task = asyncio.create_task(self._scanning_loop())

    async def _scanning_loop(self):
        while self.is_scanning:
            try:
                # Проверяем доступность API клиента
                if not self.api_client:
                    self.logger.warning("⏸️ API клиент не доступен, пропускаем сканирование")
                    await asyncio.sleep(30)
                    continue

                await self.scan_trend_setups()
                await asyncio.sleep(self.config.scan_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"❌ Ошибка в цикле сканирования: {e}")
                await asyncio.sleep(30)

    async def scan_trend_setups(self) -> List[TrendSetup]:
        self.logger.info("🔍 Сканирование ТОП пар по ликвидности...")
        all_setups = []

        # Получаем ТОП пар по ликвидности
        top_symbols = await self.get_top_liquid_symbols()
        if not top_symbols:
            self.logger.warning("⚠️ Не удалось получить ТОП пар")
            return []

        self.logger.info(f"📊 Анализ {len(top_symbols)} ТОП пар: {', '.join(top_symbols)}")

        for symbol in top_symbols:
            for timeframe in self.config.timeframes:
                try:
                    # Получаем РЕАЛЬНЫЕ данные
                    klines = await self.get_analysis_data(symbol, timeframe)
                    if not klines or len(klines) < 20:
                        continue

                    # Анализируем тренд
                    trend_analysis = self.trend_analyzer.analyze_trend(klines)
                    trend_direction = trend_analysis['direction']
                    trend_strength = trend_analysis['strength']
                    confidence = trend_analysis['confidence']

                    # Фильтруем по силе тренда и уверенности
                    if (trend_strength >= self.config.min_trend_strength and
                            confidence >= self.config.min_confidence):
                        setup = TrendSetup(
                            symbol=symbol,
                            trend_direction=trend_direction,
                            trend_strength=trend_strength,
                            confidence=confidence,
                            current_price=trend_analysis['current_price'],
                            swing_low=trend_analysis['swing_low'],
                            swing_high=trend_analysis['swing_high'],
                            timeframe=timeframe,
                            volume_ratio=trend_analysis['volume_ratio']
                        )

                        all_setups.append(setup)
                        self.logger.info(f"🎯 НАЙДЕН СЕТАП: {symbol} {timeframe} {trend_direction} "
                                         f"(сила: {trend_strength:.2f}, уверенность: {confidence:.1%})")

                        # Публикуем событие
                        await self.event_bus.publish(Event(
                            event_type=EventType.TREND_SETUP_FOUND,
                            data={'setup': setup},
                            timestamp=datetime.now(),
                            source='scanner'
                        ))

                except Exception as e:
                    self.logger.error(f"❌ Ошибка анализа {symbol} {timeframe}: {e}")

        self.logger.info(f"📊 Сканирование завершено. Найдено сетапов: {len(all_setups)}")
        return all_setups

    async def get_top_liquid_symbols(self) -> List[str]:
        """Получение ТОП пар по объему торгов за 24ч"""
        try:
            self.logger.info("📈 Получение ТОП пар по ликвидности...")

            # Проверяем доступность API
            if not self.api_client:
                self.logger.warning("⚠️ API клиент не доступен для получения символов")
                # Возвращаем тестовые символы для демонстрации
                return ['BTCUSDT', 'ETHUSDT', 'ADAUSDT', 'BNBUSDT', 'XRPUSDT']

            # Получаем все USDT пары
            all_symbols = await self.api_client.get_symbols()
            if not all_symbols:
                self.logger.warning("⚠️ Не удалось получить список символов, используем тестовые")
                return ['BTCUSDT', 'ETHUSDT', 'ADAUSDT', 'BNBUSDT', 'XRPUSDT']

            # Собираем данные об объемах
            symbols_with_volume = []
            for symbol_info in all_symbols:
                try:
                    symbol = symbol_info.get('symbol', '')
                    # Фильтруем только USDT пары
                    if symbol and symbol.endswith('USDT'):
                        # Получаем данные тикера для объема
                        ticker = await self.api_client.get_ticker(symbol)
                        if ticker and 'volume24h' in ticker:
                            volume_str = ticker['volume24h']
                            if volume_str and volume_str != '0':
                                volume = float(volume_str)
                                # Фильтруем по минимальному объему
                                if volume >= self.config.min_24h_volume:
                                    symbols_with_volume.append((symbol, volume))
                except Exception as e:
                    self.logger.debug(f"⚠️ Пропуск символа {symbol_info.get('symbol')}: {e}")
                    continue

            # Сортируем по убыванию объема и берем ТОП
            symbols_with_volume.sort(key=lambda x: x[1], reverse=True)
            top_symbols = [symbol for symbol, volume in symbols_with_volume[:self.config.max_liquid_symbols]]

            self.logger.info(
                f"📊 ТОП {len(top_symbols)} пар по ликвидности (объем > ${self.config.min_24h_volume:,.0f})")
            for i, (symbol, volume) in enumerate(symbols_with_volume[:10]):
                self.logger.info(f"   {i + 1}. {symbol}: ${volume:,.0f}")

            return top_symbols

        except Exception as e:
            self.logger.error(f"❌ Ошибка получения ТОП пар: {e}")
            # Возвращаем тестовые символы для демонстрации
            return ['BTCUSDT', 'ETHUSDT', 'ADAUSDT', 'BNBUSDT', 'XRPUSDT']

    async def get_analysis_data(self, symbol: str, timeframe: str) -> Optional[List]:
        """Получение РЕАЛЬНЫХ рыночных данных"""
        try:
            if not self.api_client:
                self.logger.warning(f"⚠️ API клиент не доступен для {symbol}")
                return None

            # Конвертируем timeframe в интервал API
            interval_map = {'5m': '5', '15m': '15', '1h': '60', '4h': '240', '1d': 'D'}
            interval = interval_map.get(timeframe, '60')

            # Получаем реальные данные
            raw_klines = await self.api_client.get_market_klines(symbol, interval, self.config.klines_limit)
            if not raw_klines:
                self.logger.warning(f"⚠️ Не удалось получить данные для {symbol} {timeframe}")
                return None

            # Форматируем данные для анализатора
            formatted_data = []
            for kline in raw_klines:
                try:
                    timestamp = int(kline[0])
                    open_price = float(kline[1])
                    high_price = float(kline[2])
                    low_price = float(kline[3])
                    close_price = float(kline[4])
                    volume = float(kline[5])

                    formatted_data.append([
                        timestamp, open_price, high_price, low_price, close_price, volume, timestamp
                    ])
                except (ValueError, IndexError) as e:
                    continue

            self.logger.debug(f"✅ Получено {len(formatted_data)} свечей для {symbol} {timeframe}")
            return formatted_data

        except Exception as e:
            self.logger.error(f"❌ Ошибка получения данных для {symbol}: {e}")
            return None

    async def stop_scanning(self):
        self.is_scanning = False
        if self.scan_task and not self.scan_task.done():
            self.scan_task.cancel()
            try:
                await self.scan_task
            except asyncio.CancelledError:
                pass
        if self.api_client:
            await self.api_client.close()
        self.logger.info("🛑 Сканирование остановлено")


