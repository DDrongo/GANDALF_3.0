import asyncio
import statistics
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Tuple, Any, Set
from datetime import datetime, timedelta
from core.event_bus import Event, EventType, event_bus
from core.capital_manager import CapitalManager
from core.calculator import FibonacciCalculator
from data.database_manager import Signal, Trade, EntryStatus
from utils.logger import get_module_logger

logger = get_module_logger(__name__)


class PositionStatus(Enum):
    OPEN = "open"
    CLOSED = "closed"
    PENDING = "pending"


@dataclass
class Position:
    symbol: str
    direction: str
    entry_price: float
    quantity: float
    stop_loss: float
    take_profit: float
    status: PositionStatus
    opened_at: datetime
    closed_at: Optional[datetime] = None
    exit_price: Optional[float] = None
    pnl: Optional[float] = None
    pnl_percent: Optional[float] = None
    signal_id: Optional[int] = None
    entry_index: int = 0
    entry_capital: float = 0.0
    fib_level: float = 0.0
    entry_status: str = EntryStatus.PENDING.value
    volatility: float = 0.0
    key_swing_high: float = 0.0
    key_swing_low: float = 0.0
    key_swing_high_time: Optional[datetime] = None
    key_swing_low_time: Optional[datetime] = None
    adx_value: float = 0.0


@dataclass
class MultiEntrySetup:
    symbol: str
    direction: str
    signal_id: int
    swing_low: float
    swing_high: float
    key_swing_low: float
    key_swing_high: float
    fib_levels: List[float]
    entry_prices: List[float]
    entry_capitals: List[float]
    quantities: List[float]
    capital_distribution: List[float]
    activated_entries: List[bool]
    entry_statuses: List[str]
    stop_loss: float
    take_profits: List[float]
    total_signal_capital: float

    key_swing_low_time: Optional[datetime] = None
    key_swing_high_time: Optional[datetime] = None
    current_progress: str = "0/0"
    created_time: datetime = None
    total_quantity: float = 0.0
    average_price: float = 0.0
    is_completed: bool = False
    volatility: float = 0.0
    adx_value: float = 0.0

    def __post_init__(self):
        if self.created_time is None:
            self.created_time = datetime.now()


class PositionManager:
    def __init__(self, config, db_manager=None, api_client=None):
        self.config = config
        self.event_bus = event_bus
        self.db_manager = db_manager
        self.api_client = api_client
        self.logger = get_module_logger(__name__)

        self.positions: Dict[str, Position] = {}

        self.capital_manager = CapitalManager(config)
        self.fib_calculator = FibonacciCalculator(config)

        self.min_confidence = config.min_confidence

        self.multi_entry_setups: Dict[str, MultiEntrySetup] = {}
        self.active_multi_entries: Dict[str, List[Position]] = {}
        self.pending_entries: Dict[str, List[int]] = {}

        # 🆕 ПАМЯТЬ ДЛЯ ДЕДУПЛИКАЦИИ СИГНАЛОВ
        self._processed_signals: Set[str] = set()
        self._recently_processed_symbols: Dict[str, datetime] = {}

        self._register_event_handlers()

    def _register_event_handlers(self):
        """🎯 РЕГИСТРАЦИЯ ОБРАБОТЧИКОВ СОБЫТИЙ В EVENT BUS"""
        self.event_bus.subscribe(EventType.TREND_SETUP_FOUND, self.handle_trade_signal)
        self.event_bus.subscribe(EventType.PRICE_UPDATE, self.on_price_update)
        self.event_bus.subscribe(EventType.SIGNAL_CREATED, self.on_signal_created)

        self.logger.info("✅ PositionManager зарегистрирован в Event Bus со всеми обработчиками")

    async def on_price_update(self, event: Event):
        """🎯 ОБРАБОТКА ОБНОВЛЕНИЯ ЦЕНЫ ИЗ EVENT BUS"""
        try:
            symbol = event.data['symbol']
            current_price = event.data['price']

            self.logger.debug(f"📊 Получено обновление цены для {symbol}: ${current_price:.4f}")

            activated = await self.process_price_update(symbol, current_price)
            if activated:
                self.logger.info(f"🎯 Активирован LIMIT ордер для {symbol} по цене ${current_price:.4f}")

            await self._check_open_positions(symbol, current_price)

        except Exception as e:
            self.logger.error(f"❌ Ошибка обработки обновления цены: {e}")

    async def on_signal_created(self, event: Event):
        """🎯 ОБРАБОТКА СОЗДАНИЯ НОВОГО СИГНАЛА ИЗ EVENT BUS С ДЕДУПЛИКАЦИЕЙ"""
        try:
            self.logger.info("🎯 PositionManager: ПОЛУЧЕНО СОБЫТИЕ SIGNAL_CREATED")

            # 🆕 ПРОВЕРКА ДУБЛИКАТА СОБЫТИЯ
            event_hash = self._get_event_hash(event)
            if event_hash in self._processed_signals:
                self.logger.debug(f"⏭️ Пропуск дубликата события: {event_hash}")
                return
            self._processed_signals.add(event_hash)

            await self.handle_trade_signal(event)

        except Exception as e:
            self.logger.error(f"❌ Ошибка обработки нового сигнала: {e}")

    def _get_event_hash(self, event: Event) -> str:
        """🎯 СОЗДАНИЕ ХЕША ДЛЯ ДЕДУПЛИКАЦИИ СОБЫТИЙ"""
        import hashlib
        data = event.data
        key_parts = [
            f"type_{event.event_type.value}",
            f"source_{event.source}",
            f"symbol_{data.get('symbol', 'unknown')}",
            f"signal_{data.get('signal_id', 0)}"
        ]

        if 'setup' in data and hasattr(data['setup'], 'id'):
            key_parts.append(f"setup_{data['setup'].id}")

        key_string = "_".join(str(part) for part in key_parts)
        return hashlib.md5(key_string.encode()).hexdigest()

    async def _check_open_positions(self, symbol: str, current_price: float):
        """🎯 ПРОВЕРКА УСЛОВИЙ TP/SL ДЛЯ ОТКРЫТЫХ ПОЗИЦИЙ"""
        try:
            open_positions = self.get_open_positions()

            for position_key, position in open_positions.items():
                if position.symbol == symbol and position.status == PositionStatus.OPEN:
                    close_reason = None

                    if position.direction == "long":
                        if current_price <= position.stop_loss:
                            close_reason = "stop_loss"
                            self.logger.warning(f"🔻 STOP LOSS сработал для {position.symbol}: "
                                                f"{current_price:.4f} <= {position.stop_loss:.4f}")
                        elif current_price >= position.take_profit:
                            close_reason = "take_profit"
                            self.logger.info(f"🎯 TAKE PROFIT сработал для {position.symbol}: "
                                             f"{current_price:.4f} >= {position.take_profit:.4f}")

                    elif position.direction == "short":
                        if current_price >= position.stop_loss:
                            close_reason = "stop_loss"
                            self.logger.warning(f"🔻 STOP LOSS сработал для {position.symbol}: "
                                                f"{current_price:.4f} >= {position.stop_loss:.4f}")
                        elif current_price <= position.take_profit:
                            close_reason = "take_profit"
                            self.logger.info(f"🎯 TAKE PROFIT сработал для {position.symbol}: "
                                             f"{current_price:.4f} <= {position.take_profit:.4f}")

                    if close_reason:
                        await self._close_position(position_key, current_price, close_reason)

        except Exception as e:
            self.logger.error(f"❌ Ошибка проверки условий позиций: {e}")

    async def handle_trade_signal(self, event):
        """🎯 ОБРАБОТКА СИГНАЛА С УСИЛЕННОЙ ДЕДУПЛИКАЦИЕЙ"""
        self.logger.info("🎯 PositionManager: ОБРАБОТКА ТОРГОВОГО СИГНАЛА С ДЕДУПЛИКАЦИЕЙ")

        try:
            data = event.data
            setup = data.get('setup')

            if not setup:
                self.logger.error("❌ В событии отсутствует setup")
                return

            symbol = data.get('symbol', getattr(setup, 'symbol', 'UNKNOWN'))
            direction = data.get('direction', getattr(setup, 'direction', 'sideways'))
            signal_id = data.get('signal_id', getattr(setup, 'id', 0))
            entry_prices = data.get('entry_prices', getattr(setup, 'entry_prices', []))
            tp_prices = data.get('tp_prices', getattr(setup, 'tp_prices', []))
            sl_price = data.get('sl_price', getattr(setup, 'sl_price', 0))
            current_price = data.get('current_price', getattr(setup, 'current_price', 0))
            key_swing_high = data.get('key_swing_high', getattr(setup, 'key_swing_high', 0))
            key_swing_low = data.get('key_swing_low', getattr(setup, 'key_swing_low', 0))
            key_swing_high_time = data.get('key_swing_high_time', getattr(setup, 'key_swing_high_time', None))
            key_swing_low_time = data.get('key_swing_low_time', getattr(setup, 'key_swing_low_time', None))
            adx_value = data.get('adx_value', getattr(setup, 'adx_value', 0))

            # 🆕 УСИЛЕННАЯ ПРОВЕРКА ДУБЛИКАТОВ
            if await self._is_duplicate_signal(symbol):
                self.logger.warning(f"🚫 Пропуск дублирующего сигнала: {symbol}")
                return

            self.logger.info(f"📊 ДЕТАЛИ СИГНАЛА #{signal_id}: {symbol} {direction} "
                             f"| Ключевые точки: high=${key_swing_high:.4f}, low=${key_swing_low:.4f} | "
                             f"Временные метки: {'Есть' if key_swing_high_time else 'Нет'} | "
                             f"ADX: {adx_value:.1f}")

            if not self._should_open_position(setup, direction):
                self.logger.info("❌ Сигнал отклонен фильтрами")
                return

            multi_entry_setup = await self._create_multi_entry_setup(
                setup, entry_prices, tp_prices, sl_price,
                key_swing_high, key_swing_low, key_swing_high_time, key_swing_low_time, adx_value
            )

            if multi_entry_setup:
                if not self.capital_manager.can_open_signal(multi_entry_setup.total_signal_capital):
                    self.logger.warning(
                        f"⏸️ Недостаточно капитала для сигнала {symbol}: ${multi_entry_setup.total_signal_capital:.2f}")
                    return

                self.capital_manager.reserve_signal_capital(multi_entry_setup.total_signal_capital)

                signal = await self._create_signal_in_db(setup, multi_entry_setup)
                if not signal:
                    self.logger.error(f"❌ Не удалось сохранить сигнал в БД для {symbol}")
                    return

                multi_entry_setup.signal_id = signal.id
                self.multi_entry_setups[symbol] = multi_entry_setup
                self.active_multi_entries[symbol] = []
                self.pending_entries[symbol] = list(range(len(multi_entry_setup.entry_prices)))

                # 🆕 ДОБАВЛЯЕМ В ПАМЯТЬ ДЛЯ ДЕДУПЛИКАЦИИ
                self._recently_processed_symbols[symbol] = datetime.now()

                self.logger.info(f"✅ Мультивходовый сетап создан для {symbol}")
                self.logger.info(f"   💰 Капитал: ${multi_entry_setup.total_signal_capital:.2f}")
                self.logger.info(f"   📊 Распределение: {[f'{p:.0%}' for p in multi_entry_setup.capital_distribution]}")
                self.logger.info(f"   🎯 Цены ордеров: {[f'${p:.6f}' for p in multi_entry_setup.entry_prices]}")
                self.logger.info(f"   🎯 Take Profits: {[f'${p:.6f}' for p in multi_entry_setup.take_profits]}")
                self.logger.info(f"   🛑 Stop Loss: ${multi_entry_setup.stop_loss:.6f}")
                self.logger.info(
                    f"   📈 Ключевые точки: high=${multi_entry_setup.key_swing_high:.4f}, low=${multi_entry_setup.key_swing_low:.4f}")
                self.logger.info(f"   🕒 Временные метки: {'Есть' if multi_entry_setup.key_swing_high_time else 'Нет'}")
                self.logger.info(f"   📊 ADX: {multi_entry_setup.adx_value:.1f}")

                await self._place_limit_orders(symbol)

                await self.event_bus.publish(Event(
                    event_type=EventType.LIMIT_ORDER_ACTIVATED,
                    data={
                        'symbol': symbol,
                        'entry_prices': multi_entry_setup.entry_prices,
                        'direction': direction,
                        'signal_id': signal.id,
                        'tp_prices': multi_entry_setup.take_profits,
                        'sl_price': multi_entry_setup.stop_loss,
                        'key_swing_high': multi_entry_setup.key_swing_high,
                        'key_swing_low': multi_entry_setup.key_swing_low,
                        'key_swing_high_time': multi_entry_setup.key_swing_high_time,
                        'key_swing_low_time': multi_entry_setup.key_swing_low_time,
                        'adx_value': multi_entry_setup.adx_value
                    },
                    timestamp=datetime.now(),
                    source='position_manager'
                ))

            else:
                self.logger.error(f"❌ Не удалось создать мультивходовый сетап для {symbol}")

        except Exception as e:
            self.logger.error(f"❌ Ошибка обработки сигнала с временными метками: {e}")
            import traceback
            self.logger.error(f"❌ Traceback: {traceback.format_exc()}")

    async def _is_duplicate_signal(self, symbol: str) -> bool:
        """🎯 УСИЛЕННАЯ ПРОВЕРКА ДУБЛИКАТОВ СИГНАЛОВ"""
        try:
            # 🆕 ПРОВЕРКА В ПАМЯТИ
            if symbol in self.multi_entry_setups:
                self.logger.debug(f"⏭️ {symbol} | ПАМЯТЬ | Уже есть активный сетап")
                return True

            # 🆕 ПРОВЕРКА В ПАМЯТИ НЕДАВНИХ ОБРАБОТОК
            if symbol in self._recently_processed_symbols:
                time_diff = datetime.now() - self._recently_processed_symbols[symbol]
                if time_diff.total_seconds() < 300:  # 5 минут кэша
                    self.logger.debug(f"⏭️ {symbol} | КЭШ | Недавно обработан")
                    return True

            # 🆕 ПРОВЕРКА В БАЗЕ ДАННЫХ
            if self.db_manager:
                is_duplicate = await self.db_manager.check_existing_signal(symbol)
                if is_duplicate:
                    self.logger.debug(f"⏭️ {symbol} | БД | Уже есть активный сигнал")
                    return True

            return False

        except Exception as e:
            self.logger.error(f"❌ Ошибка проверки дубликатов для {symbol}: {e}")
            return True  # Блокируем при ошибке

    async def _create_multi_entry_setup(self, setup, entry_prices: List[float],
                                        tp_prices: List[float], sl_price: float,
                                        key_swing_high: float, key_swing_low: float,
                                        key_swing_high_time: datetime, key_swing_low_time: datetime,
                                        adx_value: float) -> Optional[MultiEntrySetup]:
        """🎯 СОЗДАЕМ МУЛЬТИВХОДОВЫЙ СЕТАП С ВРЕМЕННЫМИ МЕТКАМИ"""
        try:
            symbol = getattr(setup, 'symbol', 'UNKNOWN')
            direction = 'long' if getattr(setup, 'direction', 'sideways') == 'uptrend' else 'short'
            current_price = getattr(setup, 'current_price', 0)

            total_signal_capital = self.config.virtual_capital * (self.config.risk_per_trade / 100)

            entry_capitals = [total_signal_capital * dist for dist in self.config.entry_capital_distribution]

            volatility = await self._calculate_symbol_volatility(symbol)

            risk_adjusted_capitals = self._adjust_capital_for_volatility(entry_capitals, volatility)

            quantities = []
            for i, (capital, price) in enumerate(zip(risk_adjusted_capitals, entry_prices)):
                quantity = self.calculate_risk_adjusted_quantity(symbol, capital, price, volatility, i)
                quantities.append(quantity)

            if not tp_prices or len(tp_prices) != len(entry_prices):
                self.logger.warning(f"⚠️ Некорректные TP цены для {symbol}, используем расчет")
                tp_prices = self.calculate_take_profits(entry_prices, direction, key_swing_low, key_swing_high)

            if sl_price <= 0:
                self.logger.warning(f"⚠️ Некорректный SL для {symbol}, используем расчет")
                if direction == 'long':
                    sl_price = min(entry_prices) * self.config.sl_multiplier_long
                else:
                    sl_price = max(entry_prices) * self.config.sl_multiplier_short

            return MultiEntrySetup(
                symbol=symbol,
                direction=direction,
                signal_id=0,
                swing_low=getattr(setup, 'swing_low', current_price * 0.95),
                swing_high=getattr(setup, 'swing_high', current_price * 1.05),
                key_swing_low=key_swing_low,
                key_swing_high=key_swing_high,
                key_swing_low_time=key_swing_low_time,
                key_swing_high_time=key_swing_high_time,
                fib_levels=self.config.fib_levels,
                entry_prices=entry_prices,
                entry_capitals=risk_adjusted_capitals,
                quantities=quantities,
                capital_distribution=self.config.entry_capital_distribution,
                activated_entries=[False] * len(entry_prices),
                entry_statuses=[EntryStatus.PENDING.value] * len(entry_prices),
                stop_loss=sl_price,
                take_profits=tp_prices,
                total_signal_capital=total_signal_capital,
                volatility=volatility,
                adx_value=adx_value
            )

        except Exception as e:
            self.logger.error(f"❌ Ошибка создания мультивходового сетапа для {setup.symbol}: {e}")
            return None

    async def _calculate_symbol_volatility(self, symbol: str) -> float:
        """🎯 РЕАЛЬНЫЙ РАСЧЕТ ВОЛАТИЛЬНОСТИ СИМВОЛА"""
        try:
            self.logger.info(f"📊 Расчет реальной волатильности для {symbol}...")

            klines = await self._get_historical_klines(symbol, "1h", self.config.volatility_lookback)

            if not klines or len(klines) < 12:
                self.logger.warning(f"⚠️ Недостаточно данных для расчета волатильности {symbol}")
                return 8.0

            closes = []
            for kline in klines:
                try:
                    if len(kline) >= 5:
                        close_price = float(kline[4])
                        if close_price > 0:
                            closes.append(close_price)
                except (ValueError, IndexError, TypeError):
                    continue

            if len(closes) < 12:
                self.logger.warning(f"⚠️ Недостаточно валидных цен для {symbol}: {len(closes)}")
                return 8.0

            returns = []
            for i in range(1, len(closes)):
                try:
                    if closes[i - 1] > 0:
                        daily_return = (closes[i] / closes[i - 1]) - 1
                        returns.append(daily_return)
                except (ZeroDivisionError, IndexError):
                    continue

            if len(returns) < 10:
                self.logger.warning(f"⚠️ Не удалось рассчитать достаточную доходность для {symbol}")
                return 8.0

            try:
                volatility_daily = statistics.stdev(returns) if len(returns) > 1 else 0.01
            except statistics.StatisticsError:
                volatility_daily = 0.01

            annual_volatility = volatility_daily * (365 ** 0.5) * 100
            realistic_volatility = max(1.0, min(annual_volatility, 200.0))

            self.logger.info(f"📈 Реальная волатильность {symbol}: {realistic_volatility:.1f}% "
                             f"(на основе {len(returns)} периодов)")

            return realistic_volatility

        except Exception as e:
            self.logger.error(f"❌ Ошибка расчета волатильности для {symbol}: {e}")
            return 8.0

    async def _get_historical_klines(self, symbol: str, interval: str = "1h", limit: int = None) -> Optional[List]:
        """🎯 ПОЛУЧЕНИЕ РЕАЛЬНЫХ ИСТОРИЧЕСКИХ ДАННЫХ С БИРЖИ"""
        try:
            klines_limit = limit or self.config.klines_limit

            if self.api_client:
                self.logger.debug(f"📊 Запрос исторических данных {symbol} {interval} x{klines_limit}")
                klines_data = await self.api_client.get_market_klines(symbol, interval, klines_limit)

                if klines_data and len(klines_data) >= 10:
                    self.logger.debug(f"✅ Получено {len(klines_data)} исторических данных для {symbol}")
                    return klines_data
                else:
                    self.logger.warning(
                        f"⚠️ Мало исторических данных для {symbol}: {len(klines_data) if klines_data else 0}")

            return await self._get_klines_via_scanner(symbol, interval, klines_limit)

        except Exception as e:
            self.logger.error(f"❌ Ошибка получения исторических данных для {symbol}: {e}")
            return None

    async def _get_klines_via_scanner(self, symbol: str, interval: str, limit: int) -> Optional[List]:
        """Альтернативный способ получения данных через сканер"""
        try:
            from core.simple_scanner import SimpleScanner
            scanner = SimpleScanner(self.config)
            await scanner.initialize()

            klines = await scanner.get_klines_data(symbol, interval)
            await scanner.close()

            if klines and len(klines) > limit:
                return klines[-limit:]

            self.logger.debug(f"📊 Получено {len(klines) if klines else 0} данных через сканер для {symbol}")
            return klines

        except Exception as e:
            self.logger.error(f"❌ Ошибка получения данных через сканер для {symbol}: {e}")
            return None

    def _adjust_capital_for_volatility(self, entry_capitals: List[float], volatility: float) -> List[float]:
        """🎯 КОРРЕКТИРОВКА КАПИТАЛА С УЧЕТОМ РЕАЛЬНОЙ ВОЛАТИЛЬНОСТИ"""
        try:
            if volatility > 80:
                adjustment_factor = 0.4
                self.logger.warning(f"🚨 ВЫСОКАЯ ВОЛАТИЛЬНОСТЬ {volatility:.1f}%! Уменьшаем капитал на 60%")
            elif volatility > 50:
                adjustment_factor = 0.6
                self.logger.info(f"📉 Высокая волатильность {volatility:.1f}%. Уменьшаем капитал на 40%")
            elif volatility > 30:
                adjustment_factor = 0.8
                self.logger.info(f"📊 Средняя волатильность {volatility:.1f}%. Уменьшаем капитал на 20%")
            elif volatility > 15:
                adjustment_factor = 0.9
                self.logger.debug(f"📈 Низкая волатильность {volatility:.1f}%. Уменьшаем капитал на 10%")
            else:
                adjustment_factor = 1.0
                self.logger.debug(f"💎 Очень низкая волатильность {volatility:.1f}%. Капитал без изменений")

            adjusted_capitals = [capital * adjustment_factor for capital in entry_capitals]

            total_original = sum(entry_capitals)
            total_adjusted = sum(adjusted_capitals)
            reduction_pct = ((total_original - total_adjusted) / total_original) * 100

            self.logger.info(f"💰 Корректировка капитала: ${total_original:.2f} → ${total_adjusted:.2f} "
                             f"(снижение на {reduction_pct:.1f}%)")

            return adjusted_capitals

        except Exception as e:
            self.logger.error(f"❌ Ошибка корректировки капитала: {e}")
            return entry_capitals

    def calculate_risk_adjusted_quantity(self, symbol: str, capital: float, price: float,
                                         volatility: float, entry_index: int) -> float:
        """🎯 РАСЧЕТ РЕАЛИСТИЧНОГО КОЛИЧЕСТВА С УЧЕТОМ РЕАЛЬНОЙ ВОЛАТИЛЬНОСТИ"""
        try:
            min_notional = 5
            max_notional = 5000

            notional = min(max(capital, min_notional), max_notional)
            base_quantity = notional / price

            if volatility > 100:
                quantity = base_quantity * 0.5
                self.logger.warning(f"🚨 КРИТИЧЕСКАЯ ВОЛАТИЛЬНОСТЬ! Дополнительное уменьшение размера на 50%")
            elif volatility > 80:
                quantity = base_quantity * 0.7
            elif volatility > 50:
                quantity = base_quantity * 0.8
            elif volatility > 30:
                quantity = base_quantity * 0.9
            else:
                quantity = base_quantity

            if price < 0.01:
                quantity = round(quantity, 0)
            elif price < 0.1:
                quantity = round(quantity, 1)
            elif price < 1:
                quantity = round(quantity, 2)
            elif price < 10:
                quantity = round(quantity, 3)
            else:
                quantity = round(quantity, 4)

            min_quantity = 0.001
            if quantity < min_quantity:
                self.logger.warning(
                    f"⚠️ Количество {quantity} меньше минимального {min_quantity}. Увеличиваем до минимума")
                quantity = min_quantity

            calculated_notional = quantity * price

            self.logger.debug(f"📏 Расчет количества {symbol} вход #{entry_index + 1}: "
                              f"капитал ${capital:.2f}, цена ${price:.4f}, "
                              f"волатильность {volatility:.1f}% -> {quantity:.6f} (номинал ${calculated_notional:.2f})")

            return quantity

        except Exception as e:
            self.logger.error(f"❌ Ошибка расчета количества для {symbol}: {e}")
            return max(0.001, capital / price)

    def calculate_take_profits(self, entry_prices: List[float], direction: str,
                               swing_low: float, swing_high: float) -> List[float]:
        """🎯 РАСЧЕТ TAKE PROFIT УРОВНЕЙ С FIBONACCI"""
        self.logger.info(f"📐 Расчет TP для {direction.upper()}: "
                         f"swing_low=${swing_low:.4f}, swing_high=${swing_high:.4f}")

        take_profits = []

        try:
            multipliers = (self.config.tp_multipliers_long if direction == "long"
                           else self.config.tp_multipliers_short)

            for i, entry_price in enumerate(entry_prices):
                if i < len(multipliers):
                    if direction == "long":
                        tp_price = entry_price * multipliers[i]
                        tp_type = f"TP #{i + 1} ({multipliers[i]:.3f})"
                    else:
                        tp_price = entry_price * multipliers[i]
                        tp_type = f"TP #{i + 1} ({multipliers[i]:.3f})"
                else:
                    if direction == "long":
                        tp_price = entry_price * (1 + 0.02 * (i + 1))
                        tp_type = f"Резервный TP #{i + 1}"
                    else:
                        tp_price = entry_price * (1 - 0.02 * (i + 1))
                        tp_type = f"Резервный TP #{i + 1}"

                tp_price = round(tp_price, 6)
                take_profits.append(tp_price)

                self.logger.info(f"   🎯 Вход #{i + 1}: ${entry_price:.4f} → "
                                 f"TP ${tp_price:.4f} ({tp_type})")

        except Exception as e:
            self.logger.error(f"❌ Ошибка расчета TP: {e}")
            take_profits = []
            for i, entry_price in enumerate(entry_prices):
                if direction == "long":
                    tp_price = entry_price * self.config.tp_multipliers_long[0]
                else:
                    tp_price = entry_price * self.config.tp_multipliers_short[0]
                take_profits.append(round(tp_price, 6))

            self.logger.warning(f"🔄 Использован резервный расчет TP: {take_profits}")

        return take_profits

    async def _create_signal_in_db(self, setup, multi_entry_setup: MultiEntrySetup) -> Optional[Signal]:
        """Создание сигнала в БД С ВРЕМЕННЫМИ МЕТКАМИ"""
        try:
            if self.db_manager:
                existing_signal = await self.db_manager.check_existing_signal(setup.symbol)
                if existing_signal:
                    self.logger.warning(f"⏭️ Пропуск дублирующего сигнала в БД: {setup.symbol}")
                    return None

            signal = Signal(
                symbol=setup.symbol,
                direction='long' if setup.direction == 'uptrend' else 'short',
                status='active',
                signal_price=setup.current_price,
                current_price=setup.current_price,
                swing_low=multi_entry_setup.swing_low,
                swing_high=multi_entry_setup.swing_high,
                key_swing_low=multi_entry_setup.key_swing_low,
                key_swing_high=multi_entry_setup.key_swing_high,
                key_swing_low_time=multi_entry_setup.key_swing_low_time,
                key_swing_high_time=multi_entry_setup.key_swing_high_time,
                fib_levels=multi_entry_setup.fib_levels,
                entry_prices=multi_entry_setup.entry_prices,
                entry_capitals=multi_entry_setup.entry_capitals,
                quantities=multi_entry_setup.quantities,
                capital_distribution=multi_entry_setup.capital_distribution,
                activated_entries=multi_entry_setup.activated_entries,
                entry_statuses=multi_entry_setup.entry_statuses,
                total_signal_capital=multi_entry_setup.total_signal_capital,
                allocated_capital=multi_entry_setup.total_signal_capital,
                current_progress=multi_entry_setup.current_progress,
                confidence=setup.confidence,
                trend_direction=setup.direction,
                timeframe="1h",
                tp_prices=multi_entry_setup.take_profits,
                sl_price=multi_entry_setup.stop_loss,
                multi_entry_enabled=True,
                total_entries=len(multi_entry_setup.entry_prices),
                completed_entries=0,
                volatility=multi_entry_setup.volatility,
                adx_value=multi_entry_setup.adx_value
            )

            signal_id = await self.db_manager.save_signal(signal)
            signal.id = signal_id

            self.logger.info(f"💾 Сигнал сохранен в БД с временными метками: {setup.symbol} #{signal_id}")
            return signal

        except Exception as e:
            self.logger.error(f"❌ Ошибка сохранения сигнала в БД: {e}")
            return None

    async def _place_limit_orders(self, symbol: str):
        """🎯 ВЫСТАВЛЕНИЕ LIMIT ОРДЕРОВ (логически)"""
        if symbol not in self.multi_entry_setups:
            return

        setup = self.multi_entry_setups[symbol]

        self.logger.info(f"🎯 ВЫСТАВЛЕНЫ LIMIT ОРДЕРЫ ДЛЯ {symbol}:")
        for i, (price, capital, quantity, tp_price) in enumerate(
                zip(setup.entry_prices, setup.entry_capitals, setup.quantities, setup.take_profits)):
            status_icon = "⏳" if not setup.activated_entries[i] else "✅"
            profit_pct = ((tp_price - price) / price) * 100 if setup.direction == "long" else ((
                                                                                                       price - tp_price) / price) * 100
            self.logger.info(
                f"   {status_icon} Вход #{i + 1}: ${price:.6f} - ${capital:.2f} ({quantity:.6f}) → "
                f"TP: ${tp_price:.6f} ({profit_pct:+.1f}%)")

        for i in range(len(setup.entry_prices)):
            trade = Trade(
                signal_id=setup.signal_id,
                symbol=setup.symbol,
                direction=setup.direction,
                entry_price=setup.entry_prices[i],
                quantity=setup.quantities[i],
                stop_loss=setup.stop_loss,
                take_profit=setup.take_profits[i],
                status='pending',
                confidence=0.7,
                entry_index=i,
                capital_allocation=setup.capital_distribution[i],
                entry_capital=setup.entry_capitals[i],
                fib_level=setup.fib_levels[i],
                entry_status=EntryStatus.PENDING.value,
                volatility=setup.volatility,
                key_swing_high=setup.key_swing_high,
                key_swing_low=setup.key_swing_low,
                key_swing_high_time=setup.key_swing_high_time,
                key_swing_low_time=setup.key_swing_low_time,
                adx_value=setup.adx_value
            )
            await self.db_manager.save_trade(trade)

    async def process_price_update(self, symbol: str, current_price: float) -> bool:
        """🎯 Обработка обновления цены для активации LIMIT ордеров"""
        try:
            if symbol not in self.multi_entry_setups:
                return False

            setup = self.multi_entry_setups[symbol]
            activated_any = False

            time_since_setup = datetime.now() - setup.created_time
            if time_since_setup.total_seconds() > self.config.order_timeout_hours * 3600:
                await self.cancel_pending_orders(symbol)
                return False

            for entry_index in range(len(setup.entry_prices)):
                if not setup.activated_entries[entry_index]:
                    entry_price = setup.entry_prices[entry_index]

                    price_reached = self._is_price_target_reached(setup.direction, current_price, entry_price)

                    if price_reached:
                        self.logger.info(f"🎯 Цена достигнута для LIMIT ордера #{entry_index + 1} {symbol}: "
                                         f"${current_price:.4f} -> ${entry_price:.4f}")
                        await self._activate_limit_order(symbol, entry_index, current_price)
                        activated_any = True

            return activated_any

        except Exception as e:
            self.logger.error(f"❌ Ошибка обработки ценового обновления: {e}")
            return False

    async def cancel_pending_orders(self, symbol: str):
        """🎯 ОТМЕНА НЕИСПОЛНЕННЫХ ОРДЕРОВ ПРИ ТАЙМАУТЕ"""
        if symbol not in self.multi_entry_setups:
            return

        setup = self.multi_entry_setups[symbol]
        pending_indices = [i for i, activated in enumerate(setup.activated_entries) if not activated]

        if not pending_indices:
            return

        total_released = 0
        for index in pending_indices:
            entry_capital = setup.entry_capitals[index]
            self.capital_manager.release_entry_capital(entry_capital)
            total_released += entry_capital

            await self.db_manager.update_entry_status(setup.signal_id, index, EntryStatus.CANCELLED.value)
            self.logger.info(f"❌ Отмена неисполненного ордера #{index + 1} для {symbol}")

        self.logger.info(f"💰 Освобождено капитала: ${total_released:.2f} для {symbol}")

        active_count = sum(setup.activated_entries)
        if active_count == 0:
            del self.multi_entry_setups[symbol]
            if symbol in self.active_multi_entries:
                del self.active_multi_entries[symbol]
            if symbol in self.pending_entries:
                del self.pending_entries[symbol]

    def _is_price_target_reached(self, direction: str, current: float, target: float) -> bool:
        """🎯 ПРОВЕРКА ДОСТИЖЕНИЯ ЦЕЛЕВОЙ ЦЕНЫ С ДОПУСКОМ"""
        tolerance = target * (self.config.price_tolerance_pct / 100)

        if direction == 'long':
            return current <= target + tolerance
        else:
            return current >= target - tolerance

    async def _activate_limit_order(self, symbol: str, entry_index: int, current_price: float):
        """🎯 АКТИВАЦИЯ LIMIT ОРДЕРА"""
        try:
            if symbol not in self.multi_entry_setups:
                return

            setup = self.multi_entry_setups[symbol]

            if entry_index >= len(setup.entry_prices) or setup.activated_entries[entry_index]:
                return

            setup.activated_entries[entry_index] = True
            setup.entry_statuses[entry_index] = EntryStatus.ACTIVE.value

            activated_count = sum(setup.activated_entries)
            setup.current_progress = f"{activated_count}/{len(setup.entry_prices)}"

            if activated_count == len(setup.entry_prices):
                setup.is_completed = True

            await self.db_manager.update_signal_progress(
                setup.signal_id,
                setup.activated_entries,
                setup.entry_statuses,
                setup.current_progress
            )
            await self.db_manager.update_entry_status(setup.signal_id, entry_index, EntryStatus.ACTIVE.value)

            entry_capital = setup.entry_capitals[entry_index]
            self.capital_manager.release_entry_capital(entry_capital)

            position = Position(
                symbol=symbol,
                direction=setup.direction,
                entry_price=current_price,
                quantity=setup.quantities[entry_index],
                stop_loss=setup.stop_loss,
                take_profit=setup.take_profits[entry_index],
                status=PositionStatus.OPEN,
                opened_at=datetime.now(),
                signal_id=setup.signal_id,
                entry_index=entry_index,
                entry_capital=entry_capital,
                fib_level=setup.fib_levels[entry_index],
                entry_status=EntryStatus.ACTIVE.value,
                volatility=setup.volatility,
                key_swing_high=setup.key_swing_high,
                key_swing_low=setup.key_swing_low,
                key_swing_high_time=setup.key_swing_high_time,
                key_swing_low_time=setup.key_swing_low_time,
                adx_value=setup.adx_value
            )

            position_key = f"{symbol}_{entry_index}"
            self.positions[position_key] = position
            self.active_multi_entries[symbol].append(position)

            if symbol in self.pending_entries and entry_index in self.pending_entries[symbol]:
                self.pending_entries[symbol].remove(entry_index)

            self._update_multi_entry_stats(setup)

            await self.event_bus.publish(Event(
                event_type=EventType.POSITION_OPENED,
                data={
                    'symbol': symbol,
                    'direction': setup.direction,
                    'entry_price': current_price,
                    'quantity': setup.quantities[entry_index],
                    'stop_loss': setup.stop_loss,
                    'take_profit': setup.take_profits[entry_index],
                    'confidence': 0.7,
                    'signal_id': setup.signal_id,
                    'entry_index': entry_index,
                    'entry_capital': entry_capital,
                    'fib_level': setup.fib_levels[entry_index],
                    'volatility': setup.volatility,
                    'key_swing_high': setup.key_swing_high,
                    'key_swing_low': setup.key_swing_low,
                    'key_swing_high_time': setup.key_swing_high_time,
                    'key_swing_low_time': setup.key_swing_low_time,
                    'adx_value': setup.adx_value,
                    'position_data': {
                        'quantity': setup.quantities[entry_index],
                        'stop_loss': setup.stop_loss,
                        'take_profit': setup.take_profits[entry_index],
                        'calculated_size': setup.quantities[entry_index] * current_price,
                        'volatility': setup.volatility,
                        'key_swing_high': setup.key_swing_high,
                        'key_swing_low': setup.key_swing_low,
                        'key_swing_high_time': setup.key_swing_high_time,
                        'key_swing_low_time': setup.key_swing_low_time,
                        'adx_value': setup.adx_value
                    }
                },
                timestamp=datetime.now(),
                source='position_manager'
            ))

            self.logger.info(f"✅ АКТИВИРОВАН LIMIT ОРДЕР #{entry_index + 1} для {symbol}: "
                             f"цена ${current_price:.4f}, размер {setup.quantities[entry_index]:.6f}, "
                             f"капитал ${entry_capital:.2f}, TP ${setup.take_profits[entry_index]:.4f}, "
                             f"волатильность {setup.volatility:.1f}%, ADX {setup.adx_value:.1f}")

            progress = self.get_multi_entry_progress(symbol)
            self.logger.info(f"📊 Прогресс мультивходов {symbol}: {progress['progress']}")

        except Exception as e:
            self.logger.error(f"❌ Ошибка активации LIMIT ордера #{entry_index + 1} для {symbol}: {e}")

    def _update_multi_entry_stats(self, setup: MultiEntrySetup):
        active_positions = [p for p in self.active_multi_entries.get(setup.symbol, [])
                            if p.status == PositionStatus.OPEN]

        if not active_positions:
            return

        total_quantity = sum(p.quantity for p in active_positions)
        total_value = sum(p.quantity * p.entry_price for p in active_positions)

        setup.total_quantity = total_quantity
        setup.average_price = total_value / total_quantity if total_quantity > 0 else 0

    def get_multi_entry_progress(self, symbol: str) -> Dict:
        """📊 Получение прогресса по мультивходам"""
        if symbol not in self.multi_entry_setups:
            return {}

        setup = self.multi_entry_setups[symbol]
        activated_count = sum(setup.activated_entries)
        total_count = len(setup.activated_entries)

        return {
            'symbol': symbol,
            'direction': setup.direction,
            'progress': f"{activated_count}/{total_count}",
            'entry_prices': setup.entry_prices,
            'entry_capitals': setup.entry_capitals,
            'activated_entries': setup.activated_entries,
            'entry_statuses': setup.entry_statuses,
            'capital_distribution': setup.capital_distribution,
            'stop_loss': setup.stop_loss,
            'take_profits': setup.take_profits,
            'total_signal_capital': setup.total_signal_capital,
            'average_price': setup.average_price,
            'total_quantity': setup.total_quantity,
            'is_completed': setup.is_completed,
            'volatility': setup.volatility,
            'key_swing_high': setup.key_swing_high,
            'key_swing_low': setup.key_swing_low,
            'key_swing_high_time': setup.key_swing_high_time,
            'key_swing_low_time': setup.key_swing_low_time,
            'adx_value': setup.adx_value
        }

    def _should_open_position(self, setup, direction: str) -> bool:
        """🔍 Проверка возможности открытия позиции"""
        symbol = setup.symbol

        if setup.confidence < self.min_confidence:
            self.logger.debug(f"❌ Слишком низкая уверенность: {setup.confidence:.1%} < {self.min_confidence:.1%}")
            return False

        open_positions = len(self.get_open_positions())
        if open_positions >= self.config.max_open_positions:
            self.logger.debug(f"❌ Достигнут лимит позиций: {open_positions}/{self.config.max_open_positions}")
            return False

        if symbol in self.multi_entry_setups:
            self.logger.debug(f"❌ Уже есть активный сетап для {symbol}")
            return False

        return True

    def get_position_stats(self) -> Dict[str, Any]:
        open_positions = self.get_open_positions()
        closed_positions = [p for p in self.positions.values() if p.status == PositionStatus.CLOSED]

        total_pnl = sum(p.pnl or 0 for p in closed_positions)
        winning_trades = len([p for p in closed_positions if p.pnl and p.pnl > 0])
        win_rate = (winning_trades / len(closed_positions)) * 100 if closed_positions else 0

        multi_entry_stats = self._get_multi_entry_stats()

        return {
            'open_positions': len(open_positions),
            'closed_positions': len(closed_positions),
            'total_positions': len(self.positions),
            'total_pnl': total_pnl,
            'win_rate': win_rate,
            'multi_entry_setups': len(self.multi_entry_setups),
            'active_multi_entries': len(self.active_multi_entries),
            'pending_entries_count': sum(len(entries) for entries in self.pending_entries.values()),
            'multi_entry_stats': multi_entry_stats
        }

    def _get_multi_entry_stats(self) -> Dict[str, Any]:
        total_setups = len(self.multi_entry_setups)
        if total_setups == 0:
            return {}

        completed_entries = 0
        total_possible_entries = 0
        completed_setups = 0

        for setup in self.multi_entry_setups.values():
            activated_count = sum(setup.activated_entries)
            completed_entries += activated_count
            total_possible_entries += len(setup.activated_entries)
            if setup.is_completed:
                completed_setups += 1

        completion_rate = (completed_entries / total_possible_entries) * 100 if total_possible_entries > 0 else 0
        setup_completion_rate = (completed_setups / total_setups) * 100 if total_setups > 0 else 0

        return {
            'total_setups': total_setups,
            'completed_setups': completed_setups,
            'setup_completion_rate': setup_completion_rate,
            'completed_entries': completed_entries,
            'total_possible_entries': total_possible_entries,
            'completion_rate': completion_rate,
            'avg_entries_per_setup': completed_entries / total_setups if total_setups > 0 else 0
        }

    def get_open_positions_count(self) -> int:
        return len(self.get_open_positions())

    def get_portfolio_pnl(self) -> float:
        closed_positions = [p for p in self.positions.values() if p.status == PositionStatus.CLOSED]
        return sum(p.pnl or 0 for p in closed_positions)

    async def _find_recent_signal_id(self, symbol: str, direction: str) -> Optional[int]:
        try:
            if self.db_manager:
                recent_signals = await self.db_manager.get_recent_signals(20)
                for signal in recent_signals:
                    if signal.symbol == symbol and signal.direction == direction:
                        return signal.id
            return None
        except Exception as e:
            self.logger.error(f"❌ Ошибка поиска signal_id: {e}")
            return None

    def get_open_positions(self):
        return {f"{pos.symbol}_{getattr(pos, 'entry_index', 0)}": pos
                for pos in self.positions.values()
                if pos.status == PositionStatus.OPEN}

    async def _close_position(self, position_key: str, exit_price: float, reason: str):
        if position_key not in self.positions:
            return

        position = self.positions[position_key]
        position.status = PositionStatus.CLOSED
        position.closed_at = datetime.now()
        position.exit_price = exit_price

        if position.direction == "long":
            position.pnl = (exit_price - position.entry_price) * position.quantity
        else:
            position.pnl = (position.entry_price - exit_price) * position.quantity

        position.pnl_percent = (position.pnl / (position.entry_price * position.quantity)) * 100

        await self.event_bus.publish(Event(
            event_type=EventType.POSITION_CLOSED,
            data={
                'symbol': position.symbol,
                'direction': position.direction,
                'entry_price': position.entry_price,
                'exit_price': position.exit_price,
                'quantity': position.quantity,
                'pnl': position.pnl,
                'pnl_percent': position.pnl_percent,
                'reason': reason,
                'signal_id': position.signal_id,
                'entry_index': getattr(position, 'entry_index', 0),
                'entry_capital': getattr(position, 'entry_capital', 0),
                'take_profit': position.take_profit,
                'volatility': getattr(position, 'volatility', 0),
                'key_swing_high': getattr(position, 'key_swing_high', 0),
                'key_swing_low': getattr(position, 'key_swing_low', 0),
                'key_swing_high_time': getattr(position, 'key_swing_high_time', None),
                'key_swing_low_time': getattr(position, 'key_swing_low_time', None),
                'adx_value': getattr(position, 'adx_value', 0)
            },
            timestamp=datetime.now(),
            source='position_manager'
        ))

    async def close_all_positions(self):
        open_positions = self.get_open_positions()
        if open_positions:
            self.logger.info(f"🔒 Закрытие {len(open_positions)} открытых позиций...")
            for position_key, position in open_positions.items():
                await self._close_position(position_key, position.entry_price, "shutdown")