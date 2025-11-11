import aiosqlite
import json
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path
from dataclasses import dataclass
from enum import Enum
from utils.logger import get_module_logger

logger = get_module_logger(__name__)


class SignalStatus(Enum):
    PENDING = "pending"
    ACTIVE = "active"
    COMPLETED = "completed"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class PositionStatus(Enum):
    PENDING = "pending"
    ACTIVE = "active"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class EntryStatus(Enum):
    PENDING = "pending"
    ACTIVE = "active"
    FILLED = "filled"
    CANCELLED = "cancelled"


@dataclass
class Signal:
    id: Optional[int] = None
    symbol: str = ""
    direction: str = ""
    status: str = SignalStatus.PENDING.value
    signal_price: float = 0.0
    current_price: float = 0.0

    swing_low: float = 0.0
    swing_high: float = 0.0
    key_swing_low: float = 0.0
    key_swing_high: float = 0.0
    key_swing_low_time: Optional[datetime] = None
    key_swing_high_time: Optional[datetime] = None

    fib_levels: List[float] = None
    entry_prices: List[float] = None
    entry_capitals: List[float] = None
    quantities: List[float] = None
    capital_distribution: List[float] = None
    activated_entries: List[bool] = None
    entry_statuses: List[str] = None

    total_signal_capital: float = 0.0
    allocated_capital: float = 0.0
    current_progress: str = "0/0"

    confidence: float = 0.0
    trend_direction: str = ""
    timeframe: str = ""
    tp_prices: List[float] = None
    sl_price: float = 0.0
    multi_entry_enabled: bool = True
    total_entries: int = 1
    completed_entries: int = 0
    created_time: Optional[datetime] = None
    updated_time: Optional[datetime] = None
    volatility: float = 0.0
    adx_value: float = 0.0

    def __post_init__(self):
        if self.fib_levels is None:
            self.fib_levels = []
        if self.entry_prices is None:
            self.entry_prices = []
        if self.entry_capitals is None:
            self.entry_capitals = []
        if self.quantities is None:
            self.quantities = []
        if self.capital_distribution is None:
            self.capital_distribution = [1.0]
        if self.activated_entries is None:
            self.activated_entries = [False]
        if self.entry_statuses is None:
            self.entry_statuses = [EntryStatus.PENDING.value]
        if self.tp_prices is None:
            self.tp_prices = []
        if self.created_time is None:
            self.created_time = datetime.now()
        if self.updated_time is None:
            self.updated_time = datetime.now()


@dataclass
class Trade:
    id: Optional[int] = None
    signal_id: int = 0
    symbol: str = ""
    direction: str = ""
    entry_price: float = 0.0
    exit_price: Optional[float] = None
    quantity: float = 0.0
    stop_loss: float = 0.0
    take_profit: float = 0.0
    status: str = PositionStatus.PENDING.value
    pnl: float = 0.0
    pnl_percent: float = 0.0
    entry_index: int = 0
    capital_allocation: float = 1.0
    entry_capital: float = 0.0
    fib_level: float = 0.0
    entry_status: str = EntryStatus.PENDING.value
    opened_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    confidence: float = 0.0
    volatility: float = 0.0
    key_swing_high: float = 0.0
    key_swing_low: float = 0.0
    adx_value: float = 0.0

    def __post_init__(self):
        if self.opened_at is None:
            self.opened_at = datetime.now()


class DatabaseManager:
    def __init__(self, config, db_path: str = "gandalf_trading.db"):
        self.config = config
        self.db_path = db_path
        self.connection: Optional[aiosqlite.Connection] = None

    async def initialize(self):
        try:
            self.connection = await aiosqlite.connect(self.db_path)
            self.connection.row_factory = aiosqlite.Row
            await self._create_tables()
            logger.info(f"✅ База данных инициализирована: {self.db_path} (конфиг: {self.config.operation_mode.value})")
            return True
        except Exception as e:
            logger.error(f"❌ Ошибка инициализации БД: {e}")
            return False

    async def _create_tables(self):
        await self.connection.execute("""
            CREATE TABLE IF NOT EXISTS signals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                direction TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                signal_price REAL NOT NULL,
                current_price REAL NOT NULL,

                swing_low REAL NOT NULL,
                swing_high REAL NOT NULL,
                key_swing_low REAL NOT NULL,
                key_swing_high REAL NOT NULL,
                key_swing_low_time DATETIME,
                key_swing_high_time DATETIME,
                fib_levels_json TEXT,
                entry_prices_json TEXT,
                entry_capitals_json TEXT,
                quantities_json TEXT,
                capital_distribution_json TEXT,
                activated_entries_json TEXT,
                entry_statuses_json TEXT,

                total_signal_capital REAL DEFAULT 0,
                allocated_capital REAL DEFAULT 0,
                current_progress TEXT DEFAULT '0/0',

                confidence REAL NOT NULL,
                trend_direction TEXT,
                timeframe TEXT,
                tp_prices_json TEXT,
                sl_price REAL,
                multi_entry_enabled BOOLEAN DEFAULT TRUE,
                total_entries INTEGER DEFAULT 1,
                completed_entries INTEGER DEFAULT 0,
                volatility REAL DEFAULT 0,
                adx_value REAL DEFAULT 0,
                created_time DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_time DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await self.connection.execute("""
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                signal_id INTEGER NOT NULL,
                symbol TEXT NOT NULL,
                direction TEXT NOT NULL,
                entry_price REAL NOT NULL,
                exit_price REAL,
                quantity REAL NOT NULL,
                stop_loss REAL NOT NULL,
                take_profit REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                pnl REAL DEFAULT 0,
                pnl_percent REAL DEFAULT 0,
                confidence REAL NOT NULL,
                entry_index INTEGER DEFAULT 0,
                capital_allocation REAL DEFAULT 1.0,
                entry_capital REAL DEFAULT 0,
                fib_level REAL DEFAULT 0,
                entry_status TEXT DEFAULT 'pending',
                volatility REAL DEFAULT 0,
                key_swing_high REAL DEFAULT 0,
                key_swing_low REAL DEFAULT 0,
                adx_value REAL DEFAULT 0,
                opened_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                closed_at DATETIME,
                FOREIGN KEY (signal_id) REFERENCES signals (id)
            )
        """)

        await self.connection.execute("""
            CREATE TABLE IF NOT EXISTS price_updates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                price REAL NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await self.connection.execute("""
            CREATE TABLE IF NOT EXISTS statistics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                total_trades INTEGER DEFAULT 0,
                profitable_trades INTEGER DEFAULT 0,
                total_pnl REAL DEFAULT 0,
                win_rate REAL DEFAULT 0,
                best_trade_pnl REAL DEFAULT 0,
                worst_trade_pnl REAL DEFAULT 0,
                average_trade_pnl REAL DEFAULT 0,
                multi_entry_trades INTEGER DEFAULT 0,
                multi_entry_success_rate REAL DEFAULT 0,
                calculated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await self.connection.execute("""
            CREATE TABLE IF NOT EXISTS tp_analytics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                direction TEXT NOT NULL,
                entry_price REAL NOT NULL,
                take_profit REAL NOT NULL,
                exit_price REAL,
                tp_hit BOOLEAN DEFAULT FALSE,
                pnl_percent REAL DEFAULT 0,
                volatility REAL DEFAULT 0,
                adx_value REAL DEFAULT 0,
                timeframe TEXT,
                created_time DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await self.connection.execute("CREATE INDEX IF NOT EXISTS idx_signals_symbol ON signals(symbol)")
        await self.connection.execute("CREATE INDEX IF NOT EXISTS idx_signals_status ON signals(status)")
        await self.connection.execute("CREATE INDEX IF NOT EXISTS idx_signals_created ON signals(created_time)")
        await self.connection.execute("CREATE INDEX IF NOT EXISTS idx_trades_signal_id ON trades(signal_id)")
        await self.connection.execute("CREATE INDEX IF NOT EXISTS idx_trades_status ON trades(status)")
        await self.connection.execute("CREATE INDEX IF NOT EXISTS idx_trades_entry_index ON trades(entry_index)")
        await self.connection.execute("CREATE INDEX IF NOT EXISTS idx_tp_analytics_symbol ON tp_analytics(symbol)")
        await self.connection.execute("CREATE INDEX IF NOT EXISTS idx_tp_analytics_tp_hit ON tp_analytics(tp_hit)")

        await self.connection.commit()
        logger.info("✅ Таблицы базы данных созданы с поддержкой временных меток ключевых точек")

    async def check_existing_signal(self, symbol: str) -> bool:
        """🎯 ПРОСТАЯ И НАДЕЖНАЯ ПРОВЕРКА СУЩЕСТВУЮЩЕГО АКТИВНОГО СИГНАЛА"""
        try:
            cursor = await self.connection.execute("""
                SELECT COUNT(*) as count FROM signals 
                WHERE symbol = ? AND status IN ('pending', 'active')
            """, (symbol,))

            row = await cursor.fetchone()
            exists = row['count'] > 0 if row else False

            if exists:
                logger.info(f"🚫 ДУБЛИКАТ: {symbol} уже есть активный сигнал в БД")

            return exists

        except Exception as e:
            logger.error(f"❌ Ошибка проверки дубликатов: {e}")
            return True  # 🆕 При ошибке считаем что дубликат ЕСТЬ (безопаснее)

    async def save_signal(self, signal: Signal) -> int:
        try:
            # 🆕 ГАРАНТИРУЕМ ЧТО TP СОХРАНЯЮТСЯ В БД
            if not signal.tp_prices and signal.entry_prices:
                if signal.direction == "long":
                    signal.tp_prices = [price * 1.02 for price in signal.entry_prices]
                else:
                    signal.tp_prices = [price * 0.98 for price in signal.entry_prices]
                logger.info(f"🔄 Авторасчет TP для {signal.symbol}: {signal.tp_prices}")

            cursor = await self.connection.execute("""
                INSERT INTO signals (
                    symbol, direction, status, signal_price, current_price,
                    swing_low, swing_high, key_swing_low, key_swing_high,
                    key_swing_low_time, key_swing_high_time,
                    fib_levels_json, entry_prices_json,
                    entry_capitals_json, quantities_json, capital_distribution_json,
                    activated_entries_json, entry_statuses_json, total_signal_capital,
                    allocated_capital, current_progress, confidence, trend_direction,
                    timeframe, tp_prices_json, sl_price, multi_entry_enabled,
                    total_entries, completed_entries, volatility, adx_value
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                signal.symbol,
                signal.direction,
                signal.status,
                signal.signal_price,
                signal.current_price,
                signal.swing_low,
                signal.swing_high,
                signal.key_swing_low,
                signal.key_swing_high,
                signal.key_swing_low_time,
                signal.key_swing_high_time,
                json.dumps(signal.fib_levels),
                json.dumps(signal.entry_prices),
                json.dumps(signal.entry_capitals),
                json.dumps(signal.quantities),
                json.dumps(signal.capital_distribution),
                json.dumps(signal.activated_entries),
                json.dumps(signal.entry_statuses),
                signal.total_signal_capital,
                signal.allocated_capital,
                signal.current_progress,
                signal.confidence,
                signal.trend_direction,
                signal.timeframe,
                json.dumps(signal.tp_prices),
                signal.sl_price,
                signal.multi_entry_enabled,
                signal.total_entries,
                signal.completed_entries,
                signal.volatility,
                signal.adx_value
            ))

            signal_id = cursor.lastrowid
            await self.connection.commit()
            logger.info(f"✅ Сигнал сохранен: {signal.symbol} #{signal_id} с временными метками ключевых точек")
            return signal_id

        except Exception as e:
            logger.error(f"❌ Ошибка сохранения сигнала: {e}")
            raise

    async def update_signal_progress(self, signal_id: int, activated_entries: List[bool],
                                     entry_statuses: List[str], current_progress: str):
        try:
            await self.connection.execute("""
                UPDATE signals 
                SET activated_entries_json = ?, entry_statuses_json = ?, 
                    current_progress = ?, updated_time = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (json.dumps(activated_entries), json.dumps(entry_statuses),
                  current_progress, signal_id))

            await self.connection.commit()
            logger.debug(f"📊 Прогресс сигнала #{signal_id} обновлен: {current_progress}")

        except Exception as e:
            logger.error(f"❌ Ошибка обновления прогресса сигнала: {e}")

    async def update_entry_status(self, signal_id: int, entry_index: int, status: str):
        try:
            cursor = await self.connection.execute(
                "SELECT entry_statuses_json FROM signals WHERE id = ?", (signal_id,))
            row = await cursor.fetchone()

            if row and row['entry_statuses_json']:
                entry_statuses = json.loads(row['entry_statuses_json'])
                if entry_index < len(entry_statuses):
                    entry_statuses[entry_index] = status

                    await self.connection.execute("""
                        UPDATE signals 
                        SET entry_statuses_json = ?, updated_time = CURRENT_TIMESTAMP
                        WHERE id = ?
                    """, (json.dumps(entry_statuses), signal_id))

                    await self.connection.commit()
                    logger.debug(f"📝 Статус входа #{entry_index + 1} сигнала #{signal_id} обновлен: {status}")

        except Exception as e:
            logger.error(f"❌ Ошибка обновления статуса входа: {e}")

    async def save_trade(self, trade: Trade) -> int:
        try:
            cursor = await self.connection.execute("""
                INSERT INTO trades (
                    signal_id, symbol, direction, entry_price, exit_price,
                    quantity, stop_loss, take_profit, status, pnl, pnl_percent, confidence,
                    entry_index, capital_allocation, entry_capital, fib_level, entry_status, 
                    volatility, key_swing_high, key_swing_low, adx_value, opened_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                trade.signal_id,
                trade.symbol,
                trade.direction,
                trade.entry_price,
                trade.exit_price,
                trade.quantity,
                trade.stop_loss,
                trade.take_profit,
                trade.status,
                trade.pnl,
                trade.pnl_percent,
                trade.confidence,
                trade.entry_index,
                trade.capital_allocation,
                trade.entry_capital,
                trade.fib_level,
                trade.entry_status,
                trade.volatility,
                trade.key_swing_high,
                trade.key_swing_low,
                trade.adx_value,
                trade.opened_at or datetime.now()
            ))

            trade_id = cursor.lastrowid
            await self.connection.commit()
            logger.info(f"✅ Сделка сохранена: {trade.symbol} #{trade_id} (вход #{trade.entry_index + 1})")
            return trade_id

        except Exception as e:
            logger.error(f"❌ Ошибка сохранения сделки: {e}")
            return 0

    async def save_tp_analytics(self, symbol: str, direction: str, entry_price: float,
                                take_profit: float, exit_price: float = None,
                                volatility: float = 0, adx_value: float = 0, timeframe: str = "1h"):
        """🎯 СОХРАНЕНИЕ ДАННЫХ ДЛЯ АНАЛИТИКИ TP С ADX"""
        try:
            tp_hit = exit_price is not None and (
                    (direction == "long" and exit_price >= take_profit) or
                    (direction == "short" and exit_price <= take_profit)
            )

            pnl_percent = 0
            if exit_price is not None:
                if direction == "long":
                    pnl_percent = ((exit_price - entry_price) / entry_price) * 100
                else:
                    pnl_percent = ((entry_price - exit_price) / entry_price) * 100

            await self.connection.execute("""
                INSERT INTO tp_analytics (
                    symbol, direction, entry_price, take_profit, exit_price,
                    tp_hit, pnl_percent, volatility, adx_value, timeframe
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                symbol, direction, entry_price, take_profit, exit_price,
                tp_hit, pnl_percent, volatility, adx_value, timeframe
            ))

            await self.connection.commit()
            logger.debug(f"📊 Аналитика TP сохранена для {symbol}: TP hit = {tp_hit}, ADX = {adx_value:.1f}")

        except Exception as e:
            logger.error(f"❌ Ошибка сохранения аналитики TP: {e}")

    async def get_tp_performance_stats(self) -> Dict[str, Any]:
        """🎯 СТАТИСТИКА ЭФФЕКТИВНОСТИ TP СТРАТЕГИЙ С ADX"""
        try:
            cursor = await self.connection.execute("""
                SELECT 
                    COUNT(*) as total_trades,
                    SUM(CASE WHEN tp_hit = 1 THEN 1 ELSE 0 END) as tp_hits,
                    AVG(pnl_percent) as avg_pnl_percent,
                    AVG(volatility) as avg_volatility,
                    AVG(adx_value) as avg_adx_value,
                    AVG(CASE WHEN direction = 'long' THEN take_profit / entry_price - 1 
                          ELSE 1 - take_profit / entry_price END) * 100 as avg_tp_target_percent
                FROM tp_analytics 
                WHERE exit_price IS NOT NULL
            """)

            row = await cursor.fetchone()

            if row and row['total_trades'] > 0:
                tp_hit_rate = (row['tp_hits'] / row['total_trades']) * 100
            else:
                tp_hit_rate = 0

            return {
                'total_trades': row['total_trades'] if row else 0,
                'tp_hits': row['tp_hits'] if row else 0,
                'tp_hit_rate': tp_hit_rate,
                'avg_pnl_percent': row['avg_pnl_percent'] or 0,
                'avg_volatility': row['avg_volatility'] or 0,
                'avg_adx_value': row['avg_adx_value'] or 0,
                'avg_tp_target_percent': row['avg_tp_target_percent'] or 0
            }

        except Exception as e:
            logger.error(f"❌ Ошибка расчета статистики TP: {e}")
            return {}

    async def get_active_signals(self) -> List[Signal]:
        try:
            cursor = await self.connection.execute("""
                SELECT * FROM signals 
                WHERE status IN ('pending', 'active')
                ORDER BY created_time DESC
            """)

            rows = await cursor.fetchall()
            signals = []

            for row in rows:
                try:
                    signal = self._row_to_signal(row)
                    signals.append(signal)
                except Exception as e:
                    logger.error(f"❌ Ошибка конвертации строки в сигнал: {e}")
                    continue

            return signals

        except Exception as e:
            logger.error(f"❌ Ошибка получения активных сигналов: {e}")
            return []

    async def get_signal_with_entries(self, signal_id: int) -> Optional[Signal]:
        try:
            cursor = await self.connection.execute(
                "SELECT * FROM signals WHERE id = ?", (signal_id,))
            row = await cursor.fetchone()

            if row:
                return self._row_to_signal(row)
            return None

        except Exception as e:
            logger.error(f"❌ Ошибка получения сигнала #{signal_id}: {e}")
            return None

    def _row_to_signal(self, row) -> Signal:
        signal = Signal(
            id=row['id'],
            symbol=row['symbol'],
            direction=row['direction'],
            status=row['status'],
            signal_price=row['signal_price'],
            current_price=row['current_price'],
            swing_low=row['swing_low'],
            swing_high=row['swing_high'],
            key_swing_low=row['key_swing_low'],
            key_swing_high=row['key_swing_high'],
            key_swing_low_time=row['key_swing_low_time'],
            key_swing_high_time=row['key_swing_high_time'],
            confidence=row['confidence'],
            trend_direction=row['trend_direction'],
            timeframe=row['timeframe'],
            sl_price=row['sl_price'],
            multi_entry_enabled=bool(row['multi_entry_enabled']),
            total_entries=row['total_entries'],
            completed_entries=row['completed_entries'],
            total_signal_capital=row['total_signal_capital'],
            allocated_capital=row['allocated_capital'],
            current_progress=row['current_progress'],
            volatility=row['volatility'] if 'volatility' in row.keys() else 0,
            adx_value=row['adx_value'] if 'adx_value' in row.keys() else 0
        )

        if row['fib_levels_json']:
            signal.fib_levels = json.loads(row['fib_levels_json'])
        else:
            signal.fib_levels = []

        if row['entry_prices_json']:
            signal.entry_prices = json.loads(row['entry_prices_json'])
        else:
            signal.entry_prices = []

        if row['entry_capitals_json']:
            signal.entry_capitals = json.loads(row['entry_capitals_json'])
        else:
            signal.entry_capitals = []

        if row['quantities_json']:
            signal.quantities = json.loads(row['quantities_json'])
        else:
            signal.quantities = []

        if row['capital_distribution_json']:
            signal.capital_distribution = json.loads(row['capital_distribution_json'])
        else:
            signal.capital_distribution = [1.0]

        if row['activated_entries_json']:
            signal.activated_entries = json.loads(row['activated_entries_json'])
        else:
            signal.activated_entries = [False] * len(signal.entry_prices) if signal.entry_prices else [False]

        if row['entry_statuses_json']:
            signal.entry_statuses = json.loads(row['entry_statuses_json'])
        else:
            signal.entry_statuses = ['pending'] * len(signal.entry_prices) if signal.entry_prices else ['pending']

        if row['tp_prices_json']:
            signal.tp_prices = json.loads(row['tp_prices_json'])
        else:
            if signal.entry_prices:
                if signal.direction == "long":
                    signal.tp_prices = [price * 1.02 for price in signal.entry_prices]
                else:
                    signal.tp_prices = [price * 0.98 for price in signal.entry_prices]
            else:
                signal.tp_prices = []

        if not row['tp_prices_json'] and signal.tp_prices:
            logger.warning(f"🔄 TP восстановлены для сигнала {signal.symbol}: {signal.tp_prices}")

        return signal

    async def get_open_trades(self) -> List[Trade]:
        try:
            cursor = await self.connection.execute("""
                SELECT * FROM trades 
                WHERE status = 'active'
                ORDER BY opened_at DESC
            """)

            rows = await cursor.fetchall()
            trades = []

            for row in rows:
                trade = Trade(
                    id=row['id'],
                    signal_id=row['signal_id'],
                    symbol=row['symbol'],
                    direction=row['direction'],
                    entry_price=row['entry_price'],
                    exit_price=row['exit_price'],
                    quantity=row['quantity'],
                    stop_loss=row['stop_loss'],
                    take_profit=row['take_profit'],
                    status=row['status'],
                    pnl=row['pnl'],
                    pnl_percent=row['pnl_percent'],
                    confidence=row['confidence'],
                    entry_index=row['entry_index'],
                    capital_allocation=row['capital_allocation'],
                    entry_capital=row['entry_capital'],
                    fib_level=row['fib_level'],
                    entry_status=row['entry_status'],
                    volatility=row.get('volatility', 0),
                    key_swing_high=row.get('key_swing_high', 0),
                    key_swing_low=row.get('key_swing_low', 0),
                    adx_value=row.get('adx_value', 0)
                )
                trades.append(trade)

            return trades

        except Exception as e:
            logger.error(f"❌ Ошибка получения открытых сделок: {e}")
            return []

    async def get_trades_by_signal(self, signal_id: int) -> List[Trade]:
        try:
            cursor = await self.connection.execute("""
                SELECT * FROM trades 
                WHERE signal_id = ?
                ORDER BY entry_index, opened_at
            """, (signal_id,))

            rows = await cursor.fetchall()
            trades = []

            for row in rows:
                trade = Trade(
                    id=row['id'],
                    signal_id=row['signal_id'],
                    symbol=row['symbol'],
                    direction=row['direction'],
                    entry_price=row['entry_price'],
                    exit_price=row['exit_price'],
                    quantity=row['quantity'],
                    stop_loss=row['stop_loss'],
                    take_profit=row['take_profit'],
                    status=row['status'],
                    pnl=row['pnl'],
                    pnl_percent=row['pnl_percent'],
                    confidence=row['confidence'],
                    entry_index=row['entry_index'],
                    capital_allocation=row['capital_allocation'],
                    entry_capital=row['entry_capital'],
                    fib_level=row['fib_level'],
                    entry_status=row['entry_status'],
                    volatility=row.get('volatility', 0),
                    key_swing_high=row.get('key_swing_high', 0),
                    key_swing_low=row.get('key_swing_low', 0),
                    adx_value=row.get('adx_value', 0)
                )
                trades.append(trade)

            return trades

        except Exception as e:
            logger.error(f"❌ Ошибка получения сделок для сигнала #{signal_id}: {e}")
            return []

    async def save_price_update(self, symbol: str, price: float):
        try:
            await self.connection.execute("""
                INSERT INTO price_updates (symbol, price) VALUES (?, ?)
            """, (symbol, price))

            await self.connection.commit()

        except Exception as e:
            logger.error(f"❌ Ошибка сохранения цены: {e}")

    async def get_trading_statistics(self) -> Dict[str, Any]:
        try:
            cursor = await self.connection.execute("""
                SELECT 
                    COUNT(*) as total_trades,
                    SUM(CASE WHEN pnl > 0 THEN 1 ELSE 0 END) as profitable_trades,
                    SUM(pnl) as total_pnl,
                    AVG(pnl) as average_pnl,
                    MAX(pnl) as best_trade,
                    MIN(pnl) as worst_trade,
                    SUM(CASE WHEN entry_index > 0 THEN 1 ELSE 0 END) as multi_entry_trades
                FROM trades 
                WHERE status = 'closed'
            """)

            stats_row = await cursor.fetchone()

            if stats_row and stats_row['total_trades'] > 0:
                win_rate = (stats_row['profitable_trades'] / stats_row['total_trades']) * 100
                multi_entry_rate = (stats_row['multi_entry_trades'] / stats_row['total_trades']) * 100
            else:
                win_rate = 0
                multi_entry_rate = 0

            cursor = await self.connection.execute("""
                SELECT 
                    COUNT(*) as total_multi_signals,
                    AVG(completed_entries) as avg_completed_entries,
                    AVG(total_entries) as avg_total_entries
                FROM signals 
                WHERE multi_entry_enabled = TRUE
            """)

            multi_stats = await cursor.fetchone()

            tp_stats = await self.get_tp_performance_stats()

            statistics = {
                'total_trades': stats_row['total_trades'] if stats_row else 0,
                'profitable_trades': stats_row['profitable_trades'] if stats_row else 0,
                'total_pnl': stats_row['total_pnl'] or 0,
                'average_pnl': stats_row['average_pnl'] or 0,
                'best_trade': stats_row['best_trade'] or 0,
                'worst_trade': stats_row['worst_trade'] or 0,
                'win_rate': win_rate,
                'multi_entry_trades': stats_row['multi_entry_trades'] if stats_row else 0,
                'multi_entry_rate': multi_entry_rate,
                'total_multi_signals': multi_stats['total_multi_signals'] if multi_stats else 0,
                'avg_completed_entries': multi_stats['avg_completed_entries'] or 0,
                'avg_total_entries': multi_stats['avg_total_entries'] or 0,
                'tp_performance': tp_stats,
                'calculated_at': datetime.now()
            }

            await self.connection.execute("""
                INSERT INTO statistics (
                    total_trades, profitable_trades, total_pnl, win_rate,
                    best_trade_pnl, worst_trade_pnl, average_trade_pnl,
                    multi_entry_trades, multi_entry_success_rate
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                statistics['total_trades'],
                statistics['profitable_trades'],
                statistics['total_pnl'],
                statistics['win_rate'],
                statistics['best_trade'],
                statistics['worst_trade'],
                statistics['average_pnl'],
                statistics['multi_entry_trades'],
                statistics['multi_entry_rate']
            ))

            await self.connection.commit()

            return statistics

        except Exception as e:
            logger.error(f"❌ Ошибка расчета статистики: {e}")
            return {}

    async def get_recent_signals(self, limit: int = 20) -> List[Signal]:
        try:
            cursor = await self.connection.execute("""
                SELECT * FROM signals 
                ORDER BY created_time DESC 
                LIMIT ?
            """, (limit,))

            rows = await cursor.fetchall()
            signals = []

            for row in rows:
                signal = self._row_to_signal(row)
                signals.append(signal)

            return signals

        except Exception as e:
            logger.error(f"❌ Ошибка получения сигналов: {e}")
            return []

    async def close(self):
        if self.connection:
            await self.connection.close()
            logger.info("🔒 Соединение с БД закрыто")