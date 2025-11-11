import asyncio
import aiohttp
import json
import pandas as pd
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from core.event_bus import Event, EventType, event_bus
from core.trend_analyzer import TrendAnalyzer
from utils.logger import get_module_logger

logger = get_module_logger(__name__)


@dataclass
class SimpleSignal:
    symbol: str
    direction: str
    current_price: float
    confidence: float
    volume_24h: float
    price_change_24h: float
    timestamp: datetime

    # 🆕 ПОЛНЫЕ ДАННЫЕ ДЛЯ LIMIT ОРДЕРОВ С ВРЕМЕННЫМИ МЕТКАМИ
    swing_high: Optional[float] = None
    swing_low: Optional[float] = None
    fib_levels: Optional[Dict] = None
    entry_prices: Optional[List[float]] = None
    analysis_details: Optional[Dict] = None
    id: Optional[int] = None
    tp_prices: Optional[List[float]] = None
    sl_price: Optional[float] = None
    key_swing_high: Optional[float] = None
    key_swing_low: Optional[float] = None
    key_swing_high_time: Optional[datetime] = None
    key_swing_low_time: Optional[datetime] = None
    adx_value: Optional[float] = None


class SimpleScanner:
    def __init__(self, config):
        self.config = config
        self.base_url = "https://api.bybit.com/v5/market"
        self.session = None
        self.last_scan_time = None
        self.logger = get_module_logger(__name__)
        self.signal_counter = 0

        self.trend_analyzer = TrendAnalyzer(self.config)
        self.event_bus = event_bus
        self._register_event_handlers()

        # 🆕 ПАМЯТЬ ДЛЯ ДЕДУПЛИКАЦИИ
        self._recently_published_signals = {}
        self._cleanup_counter = 0

    async def initialize(self):
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10))
        logger.info("✅ SimpleScanner инициализирован с TrendAnalyzer и Event Bus интеграцией")
        logger.info(f"🎯 Настройки сканера: ADX={self.config.min_adx}, "
                    f"Объем=${self.config.min_volume_usd:,.0f}, "
                    f"Импульс={self.config.min_price_change_pct}%")

    def _register_event_handlers(self):
        self.event_bus.subscribe(EventType.SCAN_STARTED, self.on_scan_started)
        self.event_bus.subscribe(EventType.SCAN_COMPLETED, self.on_scan_completed)
        logger.info("✅ SimpleScanner зарегистрирован в Event Bus")

    async def on_scan_started(self, event: Event):
        self.logger.info("🔍 Получен сигнал начала сканирования от системы")

    async def on_scan_completed(self, event: Event):
        self.logger.info("✅ Получен сигнал завершения сканирования от системы")

    async def get_top_coins(self, limit: int = 20) -> List[Dict]:
        try:
            async with self.session.get(
                    f"{self.base_url}/tickers",
                    params={'category': 'linear'}
            ) as response:
                if response.status != 200:
                    logger.error(f"❌ HTTP ошибка: {response.status}")
                    return []

                data = await response.json()

                if data.get('retCode') == 0:
                    all_coins = [
                        coin for coin in data['result']['list']
                        if coin['symbol'].endswith('USDT')
                    ]

                    filtered_coins = []
                    for coin in all_coins:
                        try:
                            price = float(coin['lastPrice'])
                            volume = float(coin.get('volume24h', 0))

                            if (price > 0.001 and
                                    self.config.min_volume_filter <= volume <= 1000000000 and
                                    not any(x in coin['symbol'] for x in self.config.excluded_meme_coins)):
                                filtered_coins.append(coin)

                        except (ValueError, KeyError):
                            continue

                    sorted_coins = sorted(
                        filtered_coins,
                        key=lambda x: float(x.get('volume24h', 0)),
                        reverse=True
                    )

                    logger.info(f"📊 Получено {len(sorted_coins[:limit])} нормальных монет с биржи")
                    logger.info(f"🎯 Исключено мемкоинов: {self.config.excluded_meme_coins}")
                    return sorted_coins[:limit]
                else:
                    logger.error(f"❌ API Error: {data.get('retMsg', 'Unknown error')}")
                    return []

        except asyncio.TimeoutError:
            logger.error("❌ Таймаут подключения к бирже")
            return []
        except Exception as e:
            logger.error(f"❌ Критическая ошибка получения данных: {e}")
            return []

    async def get_klines_data(self, symbol: str, timeframe: str = "1h") -> Optional[List]:
        try:
            interval_map = {'1h': '60', '4h': '240'}
            interval = interval_map.get(timeframe, '60')

            async with self.session.get(
                    f"{self.base_url}/kline",
                    params={'category': 'linear', 'symbol': symbol, 'interval': interval, 'limit': 50}
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get('result', {}).get('list', [])
                else:
                    return None
        except Exception as e:
            logger.debug(f"⚠️ Ошибка получения klines для {symbol}: {e}")
            return None

    def _klines_to_dataframe(self, klines: List) -> pd.DataFrame:
        try:
            if isinstance(klines[0], list) and len(klines[0]) >= 7:
                df = pd.DataFrame(klines, columns=[
                    'timestamp', 'open', 'high', 'low', 'close', 'volume', 'time'
                ])
            else:
                logger.error(f"❌ Неизвестный формат klines: {type(klines[0])}")
                return pd.DataFrame()

            numeric_columns = ['open', 'high', 'low', 'close', 'volume']
            for col in numeric_columns:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')

            if 'close' in df.columns:
                df = df.dropna(subset=['close'])

            if 'timestamp' in df.columns:
                df = df.sort_values('timestamp')

            return df

        except Exception as e:
            self.logger.error(f"❌ Ошибка конвертации klines: {e}")
            return pd.DataFrame()

    def calculate_adx(self, df: pd.DataFrame, period: int = None) -> float:
        try:
            adx_period = period or self.config.atr_period

            if len(df) < adx_period * 2:
                return 0.0

            df['high_low'] = df['high'] - df['low']
            df['high_prev_close'] = abs(df['high'] - df['close'].shift(1))
            df['low_prev_close'] = abs(df['low'] - df['close'].shift(1))

            df['tr'] = df[['high_low', 'high_prev_close', 'low_prev_close']].max(axis=1)

            df['plus_dm'] = 0.0
            df['minus_dm'] = 0.0

            for i in range(1, len(df)):
                high_diff = df['high'].iloc[i] - df['high'].iloc[i - 1]
                low_diff = df['low'].iloc[i - 1] - df['low'].iloc[i]

                if high_diff > low_diff and high_diff > 0:
                    df.loc[df.index[i], 'plus_dm'] = high_diff
                if low_diff > high_diff and low_diff > 0:
                    df.loc[df.index[i], 'minus_dm'] = low_diff

            df['tr_smooth'] = df['tr'].rolling(window=adx_period).mean()
            df['plus_dm_smooth'] = df['plus_dm'].rolling(window=adx_period).mean()
            df['minus_dm_smooth'] = df['minus_dm'].rolling(window=adx_period).mean()

            df['plus_di'] = 100 * (df['plus_dm_smooth'] / df['tr_smooth'])
            df['minus_di'] = 100 * (df['minus_dm_smooth'] / df['tr_smooth'])

            df['dx'] = 100 * abs(df['plus_di'] - df['minus_di']) / (df['plus_di'] + df['minus_di']).replace(0, 1)
            adx = df['dx'].rolling(window=adx_period).mean().iloc[-1]

            return adx if not pd.isna(adx) else 0.0

        except Exception as e:
            self.logger.error(f"❌ Ошибка расчета ADX: {e}")
            return 0.0

    def passes_adx_filter(self, klines: List, min_adx: float = None) -> Tuple[bool, float]:
        try:
            adx_threshold = min_adx or self.config.min_adx

            if len(klines) < 28:
                return False, 0.0

            df = self._klines_to_dataframe(klines)
            if df.empty:
                return False, 0.0

            adx_value = self.calculate_adx(df)

            self.logger.debug(f"📊 ADX для анализа: {adx_value:.1f} (min: {adx_threshold})")

            return adx_value >= adx_threshold, adx_value

        except Exception as e:
            self.logger.error(f"❌ Ошибка ADX фильтра: {e}")
            return False, 0.0

    def passes_momentum_filter(self, price_change: float, volume: float) -> bool:
        return (abs(price_change) >= self.config.min_price_change_pct and
                volume >= self.config.min_volume_usd)

    def _passes_basic_checks(self, coin: Dict) -> bool:
        required_fields = ['lastPrice', 'symbol', 'volume24h', 'price24hPcnt']
        for field in required_fields:
            if field not in coin:
                return False
        return True

    async def _analyze_with_trend_analyzer(self, klines: List) -> Optional[Dict]:
        try:
            trend_result = self.trend_analyzer.analyze_trend(klines)

            if not trend_result:
                return None

            quality_checks = {
                'min_confidence': self.config.quality_min_confidence,
                'min_strength': self.config.quality_min_strength,
                'min_structure_quality': self.config.quality_min_structure,
                'min_volume_ratio': self.config.quality_min_volume_ratio,
                'min_swing_points': self.config.quality_min_swing_points
            }

            if (trend_result['confidence'] >= quality_checks['min_confidence'] and
                    trend_result['strength'] >= quality_checks['min_strength'] and
                    trend_result['structure_quality'] >= quality_checks['min_structure_quality'] and
                    trend_result['volume_ratio'] >= quality_checks['min_volume_ratio'] and
                    trend_result['swing_points_count'] >= quality_checks['min_swing_points']):
                return trend_result

            return None

        except Exception as e:
            self.logger.error(f"❌ Ошибка TrendAnalyzer: {e}")
            return None

    def calculate_fibonacci_levels(self, swing_high: float, swing_low: float,
                                   primary_trend: str) -> Dict:
        try:
            if swing_high <= swing_low:
                self.logger.warning(f"⚠️ Некорректные ключевые точки: high={swing_high:.4f}, low={swing_low:.4f}")
                return self._get_default_fib_levels()

            distance = swing_high - swing_low

            fib_config = self.config.fib_levels

            fib_levels = {
                'swing_high': swing_high,
                'swing_low': swing_low,
                'fib_382': swing_high - (distance * fib_config[0]),
                'fib_500': swing_high - (distance * fib_config[1]),
                'fib_618': swing_high - (distance * fib_config[2]),
            }

            return fib_levels

        except Exception as e:
            self.logger.error(f"❌ Критическая ошибка расчета Fibonacci: {e}")
            return self._get_default_fib_levels()

    def _get_default_fib_levels(self) -> Dict:
        return {
            'swing_high': 1.0,
            'swing_low': 0.9,
            'fib_382': 0.962,
            'fib_500': 0.950,
            'fib_618': 0.938
        }

    def calculate_entry_prices(self, fib_levels: Dict, primary_trend: str, current_price: float) -> List[float]:
        fib_prices = [
            fib_levels['fib_382'],
            fib_levels['fib_500'],
            fib_levels['fib_618']
        ]

        if primary_trend == "uptrend":
            valid_prices = [price for price in fib_prices if price < current_price]

            if not valid_prices:
                self.logger.warning(
                    f"⚠️ Нет подходящих цен для LONG: все Fib уровни выше текущей цены ${current_price:.4f}")
                valid_prices = [
                    current_price * (1 - 0.02),
                    current_price * (1 - 0.035),
                    current_price * (1 - 0.05)
                ]

            # 🆕 ГАРАНТИРУЕМ УНИКАЛЬНОСТЬ ЦЕН
            rounded_prices = []
            for price in valid_prices:
                rounded = self._round_price(price)
                # Добавляем микро-смещение если цена уже есть
                while rounded in rounded_prices:
                    rounded += 0.000001
                rounded_prices.append(rounded)

            return sorted(rounded_prices, reverse=True)

        else:
            valid_prices = [price for price in fib_prices if price > current_price]

            if not valid_prices:
                self.logger.warning(
                    f"⚠️ Нет подходящих цен для SHORT: все Fib уровни ниже текущей цены ${current_price:.4f}")
                valid_prices = [
                    current_price * (1 + 0.02),
                    current_price * (1 + 0.035),
                    current_price * (1 + 0.05)
                ]

            # 🆕 ГАРАНТИРУЕМ УНИКАЛЬНОСТЬ ЦЕН
            rounded_prices = []
            for price in valid_prices:
                rounded = self._round_price(price)
                # Добавляем микро-смещение если цена уже есть
                while rounded in rounded_prices:
                    rounded -= 0.000001
                rounded_prices.append(rounded)

            return sorted(rounded_prices)

    def _round_price(self, price: float) -> float:
        """🎯 ПРАВИЛЬНОЕ ОКРУГЛЕНИЕ ЦЕН"""
        if price >= 1000:
            return round(price, 2)
        elif price >= 100:
            return round(price, 3)
        elif price >= 10:
            return round(price, 4)
        elif price >= 1:
            return round(price, 5)
        else:
            return round(price, 6)

    def _calculate_take_profits(self, direction: str, entry_prices: List[float],
                                swing_low: float, swing_high: float) -> List[float]:
        try:
            take_profits = []

            multipliers = (self.config.tp_multipliers_long if direction == "long"
                           else self.config.tp_multipliers_short)

            for i, entry_price in enumerate(entry_prices):
                if i < len(multipliers):
                    if direction == "long":
                        tp_price = entry_price * multipliers[i]
                    else:
                        tp_price = entry_price * multipliers[i]
                else:
                    if direction == "long":
                        tp_price = entry_price * (1 + 0.02 * (i + 1))
                    else:
                        tp_price = entry_price * (1 - 0.02 * (i + 1))

                take_profits.append(round(tp_price, 6))

            return take_profits

        except Exception as e:
            self.logger.error(f"❌ Ошибка расчета TP: {e}")
            if direction == "long":
                return [price * self.config.tp_multipliers_long[0] for price in entry_prices]
            else:
                return [price * self.config.tp_multipliers_short[0] for price in entry_prices]

    def _calculate_stop_loss(self, direction: str, entry_prices: List[float]) -> float:
        try:
            if direction == "long":
                sl_price = min(entry_prices) * self.config.sl_multiplier_long
            else:
                sl_price = max(entry_prices) * self.config.sl_multiplier_short

            return round(sl_price, 6)
        except Exception as e:
            self.logger.error(f"❌ Ошибка расчета SL: {e}")
            if direction == "long":
                return entry_prices[0] * self.config.sl_multiplier_long
            else:
                return entry_prices[0] * self.config.sl_multiplier_short

    def _passes_quality_check(self, trend_result: Dict, entry_prices: List[float]) -> bool:
        quality_score = 0
        max_score = 5

        if trend_result['strength'] > self.config.quality_min_strength:
            quality_score += 1

        if trend_result['confidence'] > self.config.quality_min_confidence:
            quality_score += 1

        if trend_result['structure_quality'] > self.config.quality_min_structure:
            quality_score += 1

        if trend_result['volume_ratio'] > self.config.quality_min_volume_ratio:
            quality_score += 1

        if len(entry_prices) >= 2:
            quality_score += 1

        quality_ratio = quality_score / max_score
        passes = quality_ratio >= 0.6

        self.logger.debug(f"📊 Качество сигнала: {quality_score}/{max_score} ({quality_ratio:.1%})")

        return passes

    async def analyze_trend_with_details(self, coin: Dict) -> Optional[SimpleSignal]:
        symbol = coin['symbol']
        current_price = float(coin['lastPrice'])
        price_change = float(coin.get('price24hPcnt', 0)) * 100
        volume = float(coin.get('volume24h', 0))

        try:
            # 🆕 ПРОВЕРКА ДУБЛИКАТА ПЕРЕД АНАЛИЗОМ
            if await self._is_duplicate_signal(symbol):
                self.logger.debug(f"⏭️ {symbol} | ДУБЛИКАТ | Пропуск анализа")
                return None

            if not self._passes_basic_checks(coin):
                self.logger.debug(f"⏭️ {symbol} | БАЗА | Пропуск")
                return None

            if not self.passes_momentum_filter(price_change, volume):
                self.logger.debug(f"⏭️ {symbol} | ОБЪЕМ | Пропуск: {price_change:+.1f}%, ${volume:,.0f}")
                return None

            klines = await self.get_klines_data(symbol, "1h")
            if not klines or len(klines) < 28:
                self.logger.debug(f"⏭️ {symbol} | ДАННЫЕ | Мало свечей: {len(klines) if klines else 0}")
                return None

            adx_passed, adx_value = self.passes_adx_filter(klines, self.config.min_adx)
            if not adx_passed:
                self.logger.debug(f"⏭️ {symbol} | ADX | Слабый тренд: {adx_value:.1f}")
                return None

            trend_result = await self._analyze_with_trend_analyzer(klines)
            if not trend_result or trend_result['direction'] == 'sideways':
                dir_info = trend_result['direction'] if trend_result else 'N/A'
                conf_info = trend_result['confidence'] if trend_result else 0
                self.logger.debug(f"⏭️ {symbol} | ТРЕНД | {dir_info} | conf:{conf_info:.2f}")
                return None

            fib_levels = self.calculate_fibonacci_levels(
                trend_result['key_swing_high'],
                trend_result['key_swing_low'],
                trend_result['direction']
            )
            entry_prices = self.calculate_entry_prices(fib_levels, trend_result['direction'], current_price)

            if not entry_prices:
                self.logger.debug(f"⏭️ {symbol} | FIB | Нет точек входа")
                return None

            quality_passed = self._passes_quality_check(trend_result, entry_prices)
            if not quality_passed:
                self.logger.debug(f"⏭️ {symbol} | КАЧЕСТВО | strength:{trend_result['strength']:.2f}")
                return None

            tp_prices = self._calculate_take_profits(trend_result['direction'], entry_prices,
                                                     trend_result['key_swing_low'], trend_result['key_swing_high'])
            sl_price = self._calculate_stop_loss(trend_result['direction'], entry_prices)

            signal = self.create_signal(
                coin, trend_result, fib_levels, entry_prices,
                {}, tp_prices, sl_price, adx_value
            )

            self._log_compact_signal(signal, trend_result)
            return signal

        except Exception as e:
            self.logger.error(f"❌ {symbol} | ОШИБКА | {str(e)}")
            return None

    async def _is_duplicate_signal(self, symbol: str) -> bool:
        """🎯 ПРОВЕРКА ДУБЛИКАТОВ СИГНАЛОВ"""
        try:
            # 🆕 ПРОВЕРКА В ПАМЯТИ
            if symbol in self._recently_published_signals:
                time_diff = datetime.now() - self._recently_published_signals[symbol]
                if time_diff.total_seconds() < 300:  # 5 минут кэша
                    return True

            # 🆕 ПРОВЕРКА В БАЗЕ ДАННЫХ
            from data.database_manager import DatabaseManager
            db_manager = DatabaseManager(self.config)

            if not await db_manager.initialize():
                self.logger.error("❌ Не удалось инициализировать БД для проверки дубликатов")
                return True  # Блокируем при ошибке

            exists = await db_manager.check_existing_signal(symbol)
            await db_manager.close()

            return exists

        except Exception as e:
            self.logger.error(f"❌ Ошибка проверки дубликата {symbol}: {e}")
            return True  # Блокируем при ошибке

    def _log_compact_signal(self, signal: SimpleSignal, trend_result: Dict):
        direction_icon = "📈" if signal.direction == "uptrend" else "📉"

        self.logger.info(f"🎯 {direction_icon} СИГНАЛ #{signal.id} {signal.symbol}")
        self.logger.info(
            f"   📊 {signal.direction.upper()} | ADX: {signal.adx_value:.1f} | Уверенность: {signal.confidence:.2f}")
        self.logger.info(f"   💰 Входы: {len(signal.entry_prices)} ордера")
        for i, (entry, tp) in enumerate(zip(signal.entry_prices, signal.tp_prices)):
            profit_pct = ((tp - entry) / entry) * 100 if signal.direction == "uptrend" else ((entry - tp) / entry) * 100
            self.logger.info(f"      #{i + 1}: ${entry:.6f} → TP ${tp:.6f} ({profit_pct:+.1f}%)")
        self.logger.info(f"   🛑 Stop Loss: ${signal.sl_price:.6f}")

    def create_signal(self, coin: Dict, trend_result: Dict, fib_levels: Dict,
                      entry_prices: List[float], analysis_details: Dict,
                      tp_prices: List[float], sl_price: float, adx_value: float) -> SimpleSignal:
        self.signal_counter += 1

        signal = SimpleSignal(
            id=self.signal_counter,
            symbol=coin['symbol'],
            direction=trend_result['direction'],
            current_price=float(coin['lastPrice']),
            confidence=trend_result['confidence'],
            volume_24h=float(coin.get('volume24h', 0)),
            price_change_24h=float(coin.get('price24hPcnt', 0)) * 100,
            timestamp=datetime.now(),
            swing_high=trend_result['swing_high'],
            swing_low=trend_result['swing_low'],
            key_swing_high=trend_result['key_swing_high'],
            key_swing_low=trend_result['key_swing_low'],
            key_swing_high_time=trend_result.get('key_swing_high_time'),
            key_swing_low_time=trend_result.get('key_swing_low_time'),
            fib_levels=fib_levels,
            entry_prices=entry_prices,
            analysis_details=analysis_details,
            tp_prices=tp_prices,
            sl_price=sl_price,
            adx_value=adx_value
        )

        return signal

    async def scan_for_signals(self) -> List[SimpleSignal]:
        self.logger.info("🔍 СКАНИРОВАНИЕ | Запуск с усиленной дедупликацией...")
        self.logger.info(f"🎯 Параметры сканирования: ADX≥{self.config.min_adx}, "
                         f"Объем≥${self.config.min_volume_usd:,.0f}, "
                         f"Импульс≥{self.config.min_price_change_pct}%")

        await event_bus.publish(Event(
            event_type=EventType.SCAN_STARTED,
            data={'timestamp': datetime.now(), 'scanner': 'simple_scanner'},
            timestamp=datetime.now(),
            source='simple_scanner'
        ))

        signals = []

        # 🆕 ОЧИСТКА ПАМЯТИ КАЖДЫЕ 10 ЦИКЛОВ
        self._cleanup_counter += 1
        if self._cleanup_counter >= 10:
            self._cleanup_recent_signals()
            self._cleanup_counter = 0

        top_coins = await self.get_top_coins(self.config.max_liquid_symbols)

        if not top_coins:
            self.logger.warning("⚠️ Не удалось получить реальные данные с биржи")
            return signals

        self.logger.info(f"📊 Анализ {len(top_coins)} монет...")

        # 🆕 ПРОВЕРКА АКТИВНЫХ СИГНАЛОВ ИЗ БД
        active_symbols = await self._get_active_symbols_from_db()

        analyzed_count = 0
        for coin in top_coins:
            symbol = coin['symbol']

            # 🆕 УСИЛЕННАЯ ПРОВЕРКА ДЕДУПЛИКАЦИИ
            if symbol in active_symbols:
                self.logger.debug(f"⏭️ {symbol} | БД | Уже есть активный сигнал")
                continue

            signal = await self.analyze_trend_with_details(coin)
            if signal:
                # 🆕 ДОБАВЛЯЕМ В ПАМЯТЬ ПЕРЕД публикацией
                self._recently_published_signals[symbol] = datetime.now()

                signals.append(signal)

                # 🆕 Публикация события
                await event_bus.publish(Event(
                    event_type=EventType.SIGNAL_CREATED,
                    data={
                        'setup': signal,
                        'signal_id': signal.id,
                        'symbol': signal.symbol,
                        'direction': signal.direction,
                        'entry_prices': signal.entry_prices,
                        'tp_prices': signal.tp_prices,
                        'sl_price': signal.sl_price,
                        'current_price': signal.current_price,
                        'confidence': signal.confidence,
                        'key_swing_high': signal.key_swing_high,
                        'key_swing_low': signal.key_swing_low,
                        'key_swing_high_time': signal.key_swing_high_time,
                        'key_swing_low_time': signal.key_swing_low_time,
                        'adx_value': signal.adx_value
                    },
                    timestamp=datetime.now(),
                    source='simple_scanner'
                ))

            analyzed_count += 1

        await event_bus.publish(Event(
            event_type=EventType.SCAN_COMPLETED,
            data={
                'timestamp': datetime.now(),
                'scanner': 'simple_scanner',
                'signals_found': len(signals),
                'coins_analyzed': len(top_coins)
            },
            timestamp=datetime.now(),
            source='simple_scanner'
        ))

        self.logger.info(f"📊 СКАНИРОВАНИЕ | Завершено | Сигналов: {len(signals)}/{len(top_coins)}")
        return signals

    async def _get_active_symbols_from_db(self) -> set:
        """🎯 НАДЕЖНОЕ ПОЛУЧЕНИЕ АКТИВНЫХ СИМВОЛОВ ИЗ БД"""
        try:
            from data.database_manager import DatabaseManager

            # 🆕 ПЕРЕДАЕМ КОНФИГ!
            db_manager = DatabaseManager(self.config)

            if not await db_manager.initialize():
                self.logger.error("❌ Не удалось инициализировать БД для проверки дубликатов")
                return {'ALL_SYMBOLS_BLOCKED'}  # Блокируем все при ошибке

            active_signals = await db_manager.get_active_signals()
            active_symbols = {signal.symbol for signal in active_signals}

            await db_manager.close()

            self.logger.debug(f"📊 Найдено активных сигналов в БД: {len(active_symbols)}")
            return active_symbols

        except Exception as e:
            self.logger.error(f"❌ Критическая ошибка получения активных символов из БД: {e}")
            return {'ALL_SYMBOLS_BLOCKED'}  # Блокируем все при ошибке

    def _cleanup_recent_signals(self):
        """Очистка устаревших записей из памяти"""
        from datetime import datetime, timedelta
        cutoff_time = datetime.now() - timedelta(minutes=30)
        old_count = len(self._recently_published_signals)

        self._recently_published_signals = {
            symbol: timestamp
            for symbol, timestamp in self._recently_published_signals.items()
            if timestamp > cutoff_time
        }

        if old_count > len(self._recently_published_signals):
            self.logger.debug(
                f"🧹 Очищено {old_count - len(self._recently_published_signals)} устаревших сигналов из памяти")

    async def close(self):
        if self.session:
            await self.session.close()
            self.logger.info("🔒 SimpleScanner закрыт")