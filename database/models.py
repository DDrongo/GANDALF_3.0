import aiosqlite
import json
import logging
from typing import Dict, List, Optional, Any
from core.component import Component
from config.settings import Settings

logger = logging.getLogger('gandalf.database')

class DatabaseManager(Component):
    """Менеджер базы данных Gandalf 3.0"""

    def __init__(self):
        super().__init__('database', True)
        self.db_path = Settings.DATABASE['path']

    async def _initialize(self) -> bool:
        """Инициализация базы данных"""
        try:
            async with aiosqlite.connect(self.db_path) as conn:
                # Таблица сигналов
                await conn.execute('''
                    CREATE TABLE IF NOT EXISTS signals (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        symbol TEXT NOT NULL,
                        direction TEXT NOT NULL,
                        status TEXT DEFAULT 'pending',
                        signal_price REAL NOT NULL,
                        current_price REAL NOT NULL,
                        swing_low REAL NOT NULL,
                        swing_high REAL NOT NULL,
                        movement_percent REAL NOT NULL,
                        entry_prices_json TEXT NOT NULL,
                        tp_prices_json TEXT NOT NULL,
                        sl_price REAL NOT NULL,
                        capital_status TEXT DEFAULT 'available',
                        created_time TEXT DEFAULT (datetime('now')),
                        updated_time TEXT DEFAULT (datetime('now'))
                    )
                ''')

                # Таблица позиций
                await conn.execute('''
                    CREATE TABLE IF NOT EXISTS positions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        signal_id INTEGER NOT NULL,
                        entry_index INTEGER NOT NULL,
                        entry_price REAL NOT NULL,
                        entry_type TEXT NOT NULL,
                        status TEXT DEFAULT 'active',
                        capital_status TEXT DEFAULT 'real',
                        margin REAL DEFAULT 0,
                        volume REAL DEFAULT 0,
                        activated_time TEXT DEFAULT (datetime('now')),
                        closed_time TEXT,
                        close_price REAL,
                        close_reason TEXT,
                        pnl REAL DEFAULT 0,
                        FOREIGN KEY (signal_id) REFERENCES signals (id)
                    )
                ''')

                await conn.commit()
                self.logger.info("✅ База данных инициализирована")
                return True

        except Exception as e:
            self.logger.error(f"❌ Ошибка инициализации БД: {e}")
            return False

    async def _start(self) -> None:
        """Запуск менеджера БД"""
        self.logger.info("📊 Менеджер БД запущен")

    async def _stop(self) -> None:
        """Остановка менеджера БД"""
        self.logger.info("📊 Менеджер БД остановлен")

    async def save_signal(self, signal_data: Dict[str, Any]) -> int:
        """Сохранение сигнала в БД"""
        try:
            async with aiosqlite.connect(self.db_path) as conn:
                cursor = await conn.execute('''
                    INSERT INTO signals (
                        symbol, direction, signal_price, current_price,
                        swing_low, swing_high, movement_percent,
                        entry_prices_json, tp_prices_json, sl_price
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    signal_data['symbol'],
                    signal_data['direction'],
                    signal_data.get('current_price', 0),
                    signal_data.get('current_price', 0),
                    signal_data.get('swing_low', 0),
                    signal_data.get('swing_high', 0),
                    signal_data.get('movement_percent', 0),
                    json.dumps(signal_data.get('entry_prices', [])),
                    json.dumps(signal_data.get('tp_prices', [])),
                    signal_data.get('sl_price', 0)
                ))

                signal_id = cursor.lastrowid
                await conn.commit()

                self.logger.info(f"✅ Сигнал #{signal_id} сохранен для {signal_data['symbol']}")
                return signal_id

        except Exception as e:
            self.logger.error(f"❌ Ошибка сохранения сигнала: {e}")
            return 0

    async def save_position(self, position_data: Dict[str, Any]) -> bool:
        """Сохранение позиции в БД"""
        try:
            async with aiosqlite.connect(self.db_path) as conn:
                await conn.execute('''
                    INSERT INTO positions (
                        signal_id, entry_index, entry_price, entry_type,
                        capital_status, margin, volume
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    position_data['signal_id'],
                    position_data['entry_index'],
                    position_data['entry_price'],
                    position_data.get('entry_type', 'limit'),
                    position_data.get('capital_status', 'real'),
                    position_data.get('margin', 0),
                    position_data.get('volume', 0)
                ))

                await conn.commit()
                self.logger.info(f"✅ Позиция сохранена для сигнала #{position_data['signal_id']}")
                return True

        except Exception as e:
            self.logger.error(f"❌ Ошибка сохранения позиции: {e}")
            return False

    async def update_signal_status(self, signal_id: int, status: str) -> bool:
        """Обновление статуса сигнала"""
        try:
            async with aiosqlite.connect(self.db_path) as conn:
                await conn.execute('''
                    UPDATE signals SET status = ?, updated_time = datetime('now')
                    WHERE id = ?
                ''', (status, signal_id))
                await conn.commit()
                return True
        except Exception as e:
            self.logger.error(f"❌ Ошибка обновления статуса сигнала: {e}")
            return False

    async def get_active_signals(self) -> List[Dict]:
        """Получение активных сигналов"""
        try:
            async with aiosqlite.connect(self.db_path) as conn:
                conn.row_factory = aiosqlite.Row
                cursor = await conn.execute('''
                    SELECT * FROM signals 
                    WHERE status IN ('pending', 'active')
                    ORDER BY created_time DESC
                ''')
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]
        except Exception as e:
            self.logger.error(f"❌ Ошибка получения активных сигналов: {e}")
            return []
