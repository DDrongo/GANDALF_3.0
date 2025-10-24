#!/usr/bin/env python3
import os
import sys
from pathlib import Path


def deploy_complete_gandalf():
    """Развертывание ПОЛНОГО рабочего бота со всеми компонентами"""

    current_dir = Path(os.getcwd())
    print(f"📁 Текущая директория: {current_dir}")

    response = input("Развернуть ПОЛНЫЙ РАБОЧИЙ Gandalf 3.0 здесь? (y/n): ").strip().lower()
    if response not in ['y', 'yes', 'д', 'да']:
        print("❌ Отменено пользователем")
        return

    print("🚀 Начинаю развертывание ПОЛНОГО РАБОЧЕГО Gandalf 3.0...")

    # Создаем ВСЕ папки
    folders = [
        "core", "config", "database", "managers",
        "scanners", "trackers", "calculators", "ui",
        "strategies", "monitoring"
    ]

    for folder in folders:
        (current_dir / folder).mkdir(exist_ok=True)
        print(f"📁 Создана папка: {folder}")

    # Создаем ВСЕ файлы
    create_requirements(current_dir)
    create_main_file(current_dir)
    create_core_files(current_dir)
    create_config_files(current_dir)
    create_database_files(current_dir)
    create_manager_files(current_dir)
    create_scanner_files(current_dir)
    create_tracker_files(current_dir)
    create_calculator_files(current_dir)
    create_ui_files(current_dir)
    create_strategy_files(current_dir)
    create_monitoring_files(current_dir)

    print(f"\n🎉 ПОЛНЫЙ РАБОЧИЙ GANDALF 3.0 УСПЕШНО РАЗВЕРНУТ!")
    print("=" * 60)
    print("🚀 ДЛЯ ЗАПУСКА:")
    print("   1. pip install -r requirements.txt")
    print("   2. python main.py")
    print("=" * 60)


def create_requirements(current_dir):
    with open(current_dir / "requirements.txt", "w") as f:
        f.write("""aiohttp==3.9.1
aiosqlite==0.19.0
websockets==12.0
numpy==1.24.3
pytz==2023.3
colorama==0.4.6
python-telegram-bot==20.7
""")
    print("📄 Создан: requirements.txt")


def create_main_file(current_dir):
    with open(current_dir / "main.py", "w", encoding="utf-8") as f:
        f.write("""#!/usr/bin/env python3
import asyncio
import logging
import sys
from core.bot_core import GandalfBot
from database.models import DatabaseManager
from managers.capital_manager import CapitalManager
from managers.position_manager import PositionManager
from scanners.fibonacci_scanner import FibonacciScanner
from trackers.price_tracker import PriceTracker
from calculators.fibonacci_calculator import FibonacciCalculator
from ui.telegram_bot import TelegramBot
from monitoring.monitor import GandalfMonitor

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('gandalf_v3.log')
    ]
)

logger = logging.getLogger('gandalf')

async def main():
    \"\"\"Основная функция запуска ПОЛНОГО бота\"\"\"
    logger.info("🧙‍♂️ Запуск Gandalf Trading Bot 3.0 (ПОЛНАЯ РАБОЧАЯ ВЕРСИЯ)")

    # Создаем экземпляр бота
    bot = GandalfBot()

    try:
        # Регистрируем ВСЕ компоненты
        database = DatabaseManager()
        capital = CapitalManager()
        calculator = FibonacciCalculator()
        scanner = FibonacciScanner(calculator=calculator, database_manager=database)
        tracker = PriceTracker()
        telegram = TelegramBot()

        # PositionManager получает ссылки на другие менеджеры
        position = PositionManager(
            capital_manager=capital,
            database_manager=database,
            calculator=calculator,
            telegram_bot=telegram
        )

        # Настраиваем зависимости
        tracker.position_manager = position
        scanner.database_manager = database
        position.tracker = tracker

        # Регистрируем компоненты в боте
        bot.register_component('database', database)
        bot.register_component('capital', capital)
        bot.register_component('calculator', calculator)
        bot.register_component('scanner', scanner)
        bot.register_component('tracker', tracker)
        bot.register_component('position', position)
        bot.register_component('telegram', telegram)

        # Инициализируем бота
        if await bot.initialize():
            logger.info("✅ Все компоненты инициализированы, запускаем...")

            # Запускаем мониторинг в отдельной задаче
            monitor = GandalfMonitor(bot)
            monitor_task = asyncio.create_task(monitor.start_monitoring())

            # Запускаем основной бот
            await bot.start()

            # Останавливаем мониторинг при завершении
            monitor_task.cancel()
            try:
                await monitor_task
            except asyncio.CancelledError:
                pass

        else:
            logger.error("❌ Не удалось инициализировать бота")

    except KeyboardInterrupt:
        logger.info("🛑 Остановка по запросу пользователя")
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}")
        import traceback
        logger.error(traceback.format_exc())
    finally:
        await bot.stop()
        logger.info("👋 Gandalf Bot 3.0 завершил работу")

if __name__ == "__main__":
    asyncio.run(main())
""")
    print("📄 Создан: main.py")


def create_core_files(current_dir):
    # core/__init__.py
    with open(current_dir / "core" / "__init__.py", "w") as f:
        f.write("""# Core components
from .component import Component
from .bot_core import GandalfBot

__all__ = ['Component', 'GandalfBot']
""")

    # core/component.py
    with open(current_dir / "core" / "component.py", "w", encoding="utf-8") as f:
        f.write("""from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
import logging

class Component(ABC):
    \"\"\"Базовый класс для всех компонентов бота\"\"\"

    def __init__(self, name: str, enabled: bool = True):
        self.name = name
        self.enabled = enabled
        self.logger = logging.getLogger(f'gandalf.{name}')
        self._initialized = False
        self._running = False

    async def initialize(self) -> bool:
        \"\"\"Инициализация компонента\"\"\"
        if self._initialized:
            return True

        try:
            if self.enabled:
                success = await self._initialize()
                if success:
                    self._initialized = True
                    self.logger.info(f"✅ Инициализирован")
                return success
            return True
        except Exception as e:
            self.logger.error(f"❌ Ошибка инициализации: {e}")
            return False

    async def start(self) -> None:
        \"\"\"Запуск компонента\"\"\"
        if not self._initialized or self._running or not self.enabled:
            return

        try:
            self._running = True
            await self._start()
            self.logger.info(f"🚀 Запущен")
        except Exception as e:
            self.logger.error(f"❌ Ошибка запуска: {e}")
            self._running = False

    async def stop(self) -> None:
        \"\"\"Остановка компонента\"\"\"
        if not self._running:
            return

        try:
            await self._stop()
            self._running = False
            self.logger.info(f"🛑 Остановлен")
        except Exception as e:
            self.logger.error(f"❌ Ошибка остановки: {e}")

    @abstractmethod
    async def _initialize(self) -> bool:
        \"\"\"Внутренняя инициализация компонента\"\"\"
        pass

    @abstractmethod
    async def _start(self) -> None:
        \"\"\"Внутренний запуск компонента\"\"\"
        pass

    @abstractmethod  
    async def _stop(self) -> None:
        \"\"\"Внутренняя остановка компонента\"\"\"
        pass

    def get_status(self) -> Dict[str, Any]:
        \"\"\"Статус компонента для мониторинга\"\"\"
        return {
            "name": self.name,
            "enabled": self.enabled,
            "initialized": self._initialized,
            "running": self._running
        }
""")

    # core/bot_core.py
    with open(current_dir / "core" / "bot_core.py", "w", encoding="utf-8") as f:
        f.write("""import asyncio
import logging
from typing import Dict, List, Optional
from .component import Component

class GandalfBot:
    \"\"\"Главный класс бота Gandalf 3.0\"\"\"

    def __init__(self):
        self.components: Dict[str, Component] = {}
        self.logger = logging.getLogger('gandalf.core')
        self._running = False

    def register_component(self, name: str, component: Component) -> None:
        \"\"\"Регистрация компонента в боте\"\"\"
        if name in self.components:
            self.logger.warning(f"⚠️ Компонент {name} уже зарегистрирован")
            return

        self.components[name] = component
        self.logger.info(f"✅ Зарегистрирован компонент: {name}")

    async def initialize(self) -> bool:
        \"\"\"Инициализация всех компонентов\"\"\"
        self.logger.info("🔄 Инициализация Gandalf Bot 3.0...")

        # Инициализируем компоненты в правильном порядке
        init_order = ['database', 'capital', 'calculator', 'scanner', 'tracker', 'position', 'telegram']

        for name in init_order:
            if name in self.components:
                component = self.components[name]
                if not await component.initialize():
                    self.logger.error(f"❌ Не удалось инициализировать {name}")
                    return False

        self.logger.info("✅ Все компоненты инициализированы")
        return True

    async def start(self) -> None:
        \"\"\"Запуск бота\"\"\"
        if self._running:
            return

        self._running = True
        self.logger.info("🚀 Запуск Gandalf Bot 3.0...")

        # Запускаем компоненты
        tasks = []
        for name, component in self.components.items():
            if component.enabled:
                task = asyncio.create_task(
                    component.start(), 
                    name=f"component_{name}"
                )
                tasks.append(task)

        # Ожидаем завершения всех задач
        try:
            await asyncio.gather(*tasks, return_exceptions=True)
        except Exception as e:
            self.logger.error(f"❌ Ошибка в работе бота: {e}")
        finally:
            await self.stop()

    async def stop(self) -> None:
        \"\"\"Корректная остановка бота\"\"\"
        if not self._running:
            return

        self._running = False
        self.logger.info("🛑 Остановка Gandalf Bot 3.0...")

        # Останавливаем компоненты в обратном порядке
        stop_order = ['telegram', 'position', 'tracker', 'scanner', 'calculator', 'capital', 'database']

        for name in stop_order:
            if name in self.components:
                try:
                    await self.components[name].stop()
                except Exception as e:
                    self.logger.error(f"⚠️ Ошибка остановки {name}: {e}")

    def get_status(self) -> Dict:
        \"\"\"Получение статуса всех компонентов\"\"\"
        status = {
            "bot_running": self._running,
            "components": {}
        }

        for name, component in self.components.items():
            status["components"][name] = component.get_status()

        return status

    def get_component(self, name: str) -> Optional[Component]:
        \"\"\"Получение компонента по имени\"\"\"
        return self.components.get(name)

    def get_all_components(self) -> Dict[str, Component]:
        \"\"\"Получение всех компонентов\"\"\"
        return self.components
""")
    print("📄 Созданы: core файлы")


def create_config_files(current_dir):
    # config/__init__.py
    with open(current_dir / "config" / "__init__.py", "w") as f:
        f.write("""# Configuration module
from .settings import Settings

__all__ = ['Settings']
""")

    # config/settings.py
    with open(current_dir / "config" / "settings.py", "w", encoding="utf-8") as f:
        f.write("""import os
from typing import Dict, Any

class Settings:
    \"\"\"Настройки Gandalf Bot 3.0\"\"\"

    # Основные настройки
    BOT_NAME = "Gandalf Trading Bot 3.0"
    VERSION = "3.0.0"
    LOG_LEVEL = "INFO"

    # Режимы работы
    MODE = "PAPER_TRADING"  # PAPER_TRADING, BACKTEST, LIVE

    # Настройки капитала
    CAPITAL = {
        'enabled': True,
        'total_deposit': 1000.0,  # Виртуальный депозит
        'max_active_signals': 5,
        'margin_per_signal': 10.0,
        'risk_per_trade': 0.01,  # 1% риска на сделку
    }

    # Настройки сканера
    SCANNER = {
        'enabled': True,
        'scan_interval': 30,  # секунды
        'max_signals_per_hour': 10,
        'cooldown_minutes': 180,
        'min_volume': 100000,  # USDT
        'min_price_change': 1.0,  # %
        'top_coins_limit': 20,
    }

    # Настройки Fibonacci
    FIBONACCI = {
        'strategy': 'BALANCED',
        'entry_levels': [0.382, 0.500, 0.618],
        'tp_levels': [1.272, 1.618, 2.000],
        'min_swing_percent': 3.0,
    }

    # Bybit API
    BYBIT = {
        'rest_url': "https://api.bybit.com",
        'ws_url': "wss://stream.bybit.com/v5/public/linear", 
        'timeout': 10
    }

    # База данных
    DATABASE = {
        'path': 'gandalf_v3.db',
        'backup_enabled': True,
    }

    # Telegram уведомления
    TELEGRAM = {
        'enabled': True,
        'bot_token': "YOUR_BOT_TOKEN_HERE",
        'chat_id': "YOUR_CHAT_ID_HERE",
    }

    # Настройки трекера
    TRACKER = {
        'price_update_interval': 1.0,
        'reconnect_delay': 5,
    }

    @classmethod
    def validate(cls) -> bool:
        \"\"\"Валидация настроек\"\"\"
        try:
            if cls.CAPITAL['total_deposit'] <= 0:
                return False
            if cls.SCANNER['scan_interval'] < 5:
                return False
            if cls.FIBONACCI['min_swing_percent'] < 0.1:
                return False
            return True
        except Exception:
            return False

# Валидация при импорте
if not Settings.validate():
    raise ValueError("Invalid configuration settings")
""")
    print("📄 Созданы: config файлы")


def create_database_files(current_dir):
    # database/__init__.py
    with open(current_dir / "database" / "__init__.py", "w") as f:
        f.write("""from .models import DatabaseManager
__all__ = ['DatabaseManager']
""")

    # database/models.py
    with open(current_dir / "database" / "models.py", "w", encoding="utf-8") as f:
        f.write("""import aiosqlite
import json
import logging
from typing import Dict, List, Optional, Any
from core.component import Component
from config.settings import Settings

logger = logging.getLogger('gandalf.database')

class DatabaseManager(Component):
    \"\"\"Менеджер базы данных Gandalf 3.0\"\"\"

    def __init__(self):
        super().__init__('database', True)
        self.db_path = Settings.DATABASE['path']

    async def _initialize(self) -> bool:
        \"\"\"Инициализация базы данных\"\"\"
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
                self.logger.info(\"✅ База данных инициализирована\")
                return True

        except Exception as e:
            self.logger.error(f\"❌ Ошибка инициализации БД: {e}\")
            return False

    async def _start(self) -> None:
        \"\"\"Запуск менеджера БД\"\"\"
        self.logger.info(\"📊 Менеджер БД запущен\")

    async def _stop(self) -> None:
        \"\"\"Остановка менеджера БД\"\"\"
        self.logger.info(\"📊 Менеджер БД остановлен\")

    async def save_signal(self, signal_data: Dict[str, Any]) -> int:
        \"\"\"Сохранение сигнала в БД\"\"\"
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

                self.logger.info(f\"✅ Сигнал #{signal_id} сохранен для {signal_data['symbol']}\")
                return signal_id

        except Exception as e:
            self.logger.error(f\"❌ Ошибка сохранения сигнала: {e}\")
            return 0

    async def save_position(self, position_data: Dict[str, Any]) -> bool:
        \"\"\"Сохранение позиции в БД\"\"\"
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
                self.logger.info(f\"✅ Позиция сохранена для сигнала #{position_data['signal_id']}\")
                return True

        except Exception as e:
            self.logger.error(f\"❌ Ошибка сохранения позиции: {e}\")
            return False

    async def update_signal_status(self, signal_id: int, status: str) -> bool:
        \"\"\"Обновление статуса сигнала\"\"\"
        try:
            async with aiosqlite.connect(self.db_path) as conn:
                await conn.execute('''
                    UPDATE signals SET status = ?, updated_time = datetime('now')
                    WHERE id = ?
                ''', (status, signal_id))
                await conn.commit()
                return True
        except Exception as e:
            self.logger.error(f\"❌ Ошибка обновления статуса сигнала: {e}\")
            return False

    async def get_active_signals(self) -> List[Dict]:
        \"\"\"Получение активных сигналов\"\"\"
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
            self.logger.error(f\"❌ Ошибка получения активных сигналов: {e}\")
            return []
""")
    print("📄 Созданы: database файлы")


def create_manager_files(current_dir):
    # managers/__init__.py
    with open(current_dir / "managers" / "__init__.py", "w") as f:
        f.write("""from .capital_manager import CapitalManager
from .position_manager import PositionManager
__all__ = ['CapitalManager', 'PositionManager']
""")

    # managers/capital_manager.py
    with open(current_dir / "managers" / "capital_manager.py", "w", encoding="utf-8") as f:
        f.write("""import logging
from typing import Dict
from core.component import Component
from config.settings import Settings

logger = logging.getLogger('gandalf.capital')

class CapitalManager(Component):
    \"\"\"Менеджер капитала с поддержкой real/virtual сделок\"\"\"

    def __init__(self):
        super().__init__('capital', Settings.CAPITAL['enabled'])
        self.available_capital = Settings.CAPITAL['total_deposit']
        self.used_capital = 0
        self.max_active_signals = Settings.CAPITAL['max_active_signals']
        self.margin_per_signal = Settings.CAPITAL['margin_per_signal']
        self.active_signals_count = 0

    async def _initialize(self) -> bool:
        \"\"\"Инициализация менеджера капитала\"\"\"
        if not self.enabled:
            self.logger.info(\"💰 CapitalManager: ВЫКЛЮЧЕН - капитал не ограничивается\")
            return True

        self.logger.info(f\"💰 CapitalManager: ${self.available_capital:.2f} доступно\")
        return True

    async def _start(self) -> None:
        \"\"\"Запуск менеджера капитала\"\"\"
        if self.enabled:
            self.logger.info(\"💰 CapitalManager запущен\")

    async def _stop(self) -> None:
        \"\"\"Остановка менеджера капитала\"\"\"
        if self.enabled:
            self.logger.info(\"💰 CapitalManager остановлен\")

    async def get_entry_status(self, signal_id: int) -> str:
        \"\"\"Определяет статус входа (real/virtual) БЕЗ блокировки\"\"\"
        if not self.enabled:
            return 'real'

        # Проверяем лимиты, но НЕ блокируем активацию
        can_trade = await self._check_capital_limits()
        return 'real' if can_trade else 'virtual'

    async def reserve_capital_for_entry(self, signal_id: int, entry_index: int, margin: float) -> bool:
        \"\"\"Резервирует капитал ТОЛЬКО для real входов\"\"\"
        if not self.enabled:
            return True

        # 🔥 Резервируем только если можем
        if await self._check_capital_limits():
            self.used_capital += margin
            self.active_signals_count += 1
            self.logger.info(f\"💰 Зарезервирован капитал ${margin:.2f} для входа {entry_index + 1} сигнала #{signal_id}\")
            return True

        self.logger.warning(f\"⚠️ Не удалось зарезервировать капитал для входа {entry_index + 1} сигнала #{signal_id}\")
        return False

    async def _check_capital_limits(self) -> bool:
        \"\"\"Проверка лимитов капитала (используется ТОЛЬКО для определения статуса)\"\"\"
        if (self.active_signals_count >= self.max_active_signals or
                self.used_capital >= self.available_capital):
            return False
        return True

    def get_status(self) -> Dict:
        \"\"\"Статус менеджера капитала\"\"\"
        status = super().get_status()
        if self.enabled:
            status.update({
                'available_capital': self.available_capital,
                'used_capital': self.used_capital,
                'active_signals': self.active_signals_count,
                'max_signals': self.max_active_signals
            })
        return status
""")

    # managers/position_manager.py
    with open(current_dir / "managers" / "position_manager.py", "w", encoding="utf-8") as f:
        f.write("""import logging
import asyncio
from typing import Dict, List, Optional
from core.component import Component
from config.settings import Settings

logger = logging.getLogger('gandalf.position')

class PositionManager(Component):
    \"\"\"Менеджер позиций - активирует ВСЕ входы с правильным статусом\"\"\"

    def __init__(self, capital_manager=None, database_manager=None, calculator=None, telegram_bot=None):
        super().__init__('position', True)
        self.capital_manager = capital_manager
        self.database_manager = database_manager
        self.calculator = calculator
        self.telegram_bot = telegram_bot
        self.tracker = None
        self.active_signals = {}

    async def _initialize(self) -> bool:
        \"\"\"Инициализация менеджера позиций\"\"\"
        self.logger.info(\"💼 PositionManager инициализирован\")
        return True

    async def _start(self) -> None:
        \"\"\"Запуск менеджера позиций\"\"\"
        self.logger.info(\"💼 PositionManager запущен\")

    async def _stop(self) -> None:
        \"\"\"Остановка менеджера позиций\"\"\"
        self.logger.info(\"💼 PositionManager остановлен\")

    async def handle_price_update(self, symbol: str, current_price: float):
        \"\"\"Обработка обновления цены - основная логика активации входов\"\"\"
        try:
            # Получаем активные сигналы для этого символа
            active_signals = await self.database_manager.get_active_signals()
            symbol_signals = [s for s in active_signals if s['symbol'] == symbol]

            for signal in symbol_signals:
                signal_id = signal['id']
                entry_prices = signal.get('entry_prices', [])

                # Проверяем активацию каждого входа
                for i, entry_price in enumerate(entry_prices):
                    if await self._should_activate_entry(signal, i, current_price):
                        await self.activate_entry(signal_id, i, current_price)

        except Exception as e:
            logger.error(f\"❌ Ошибка обработки цены для {symbol}: {e}\")

    async def _should_activate_entry(self, signal: Dict, entry_index: int, current_price: float) -> bool:
        \"\"\"Проверяет, должен ли активироваться вход\"\"\"
        try:
            entry_price = signal.get('entry_prices', [])[entry_index]
            direction = signal['direction']

            # Проверяем достижение цены входа
            if direction == \"BUY\":
                return current_price <= entry_price
            else:  # SELL
                return current_price >= entry_price

        except Exception as e:
            logger.error(f\"❌ Ошибка проверки активации входа: {e}\")
            return False

    async def activate_entry(self, signal_id: int, entry_index: int, price: float):
        \"\"\"✅ ВСЕГДА активирует вход, определяет статус real/virtual\"\"\"
        try:
            # 🔥 КЛЮЧЕВОЙ МОМЕНТ: Определяем статус ТОЛЬКО при активации
            capital_status = 'real'
            margin = 0
            volume = 0

            if self.capital_manager and self.capital_manager.enabled:
                capital_status = await self.capital_manager.get_entry_status(signal_id)

                # 🔥 ТОЛЬКО для real сделок резервируем капитал
                if capital_status == 'real':
                    margin = self.capital_manager.margin_per_signal * 0.25  # 25% на первый вход
                    volume = margin * 10  # Упрощенный расчет объема

                    # Резервируем капитал
                    await self.capital_manager.reserve_capital_for_entry(signal_id, entry_index, margin)

            # 🔥 ВСЕГДА создаем запись о входе (реальную или виртуальную)
            position_data = {
                'signal_id': signal_id,
                'entry_index': entry_index,
                'entry_price': price,
                'entry_type': 'limit',
                'capital_status': capital_status,
                'margin': margin,
                'volume': volume
            }

            # Сохраняем в БД
            if self.database_manager:
                await self.database_manager.save_position(position_data)

            # Отправляем уведомление
            if self.telegram_bot:
                await self.telegram_bot.notify_entry_activation(signal_id, entry_index, price, capital_status)

            self.logger.info(
                f\"💼 АКТИВИРОВАН вход {entry_index + 1} для #{signal_id}: Статус: {capital_status}, Цена: {price:.4f}\")

        except Exception as e:
            self.logger.error(f\"❌ Ошибка активации входа: {e}\")
""")
    print("📄 Созданы: manager файлы")


def create_scanner_files(current_dir):
    # scanners/__init__.py
    with open(current_dir / "scanners" / "__init__.py", "w") as f:
        f.write("""from .fibonacci_scanner import FibonacciScanner
__all__ = ['FibonacciScanner']
""")

    # scanners/fibonacci_scanner.py
    with open(current_dir / "scanners" / "fibonacci_scanner.py", "w", encoding="utf-8") as f:
        f.write("""import asyncio
import logging
import aiohttp
import numpy as np
from typing import Dict, List, Optional
from core.component import Component
from config.settings import Settings

logger = logging.getLogger('gandalf.scanner')

class FibonacciScanner(Component):
    \"\"\"РАБОЧИЙ сканер Fibonacci сигналов\"\"\"

    def __init__(self, calculator=None, database_manager=None):
        super().__init__('scanner', Settings.SCANNER['enabled'])
        self.calculator = calculator
        self.database_manager = database_manager
        self.session = None
        self.scan_interval = Settings.SCANNER['scan_interval']
        self._shutdown = False

    async def _initialize(self) -> bool:
        \"\"\"Инициализация сканера\"\"\"
        if not self.enabled:
            return True

        self.session = aiohttp.ClientSession()
        self.logger.info(\"🔍 FibonacciScanner инициализирован\")
        return True

    async def _start(self) -> None:
        \"\"\"Запуск сканера\"\"\"
        if not self.enabled:
            return

        self.logger.info(\"🔍 FibonacciScanner запущен\")

        # Основной цикл сканирования
        while not self._shutdown:
            try:
                await self._scan_market()
                await asyncio.sleep(self.scan_interval)
            except Exception as e:
                logger.error(f\"❌ Ошибка сканирования: {e}\")
                await asyncio.sleep(10)

    async def _stop(self) -> None:
        \"\"\"Остановка сканера\"\"\"
        self._shutdown = True
        if self.session:
            await self.session.close()
        self.logger.info(\"🔍 FibonacciScanner остановлен\")

    async def _scan_market(self) -> None:
        \"\"\"Сканирование рынка на поиск Fibonacci setup'ов\"\"\"
        try:
            # Получаем данные с Bybit
            market_data = await self._get_market_data()
            if not market_data:
                return

            # Фильтруем монеты по объему
            filtered_coins = self._filter_coins_by_volume(market_data)

            # Анализируем каждую монету
            for coin in filtered_coins[:Settings.SCANNER['top_coins_limit']]:
                await self._analyze_coin(coin)

        except Exception as e:
            logger.error(f\"❌ Ошибка сканирования рынка: {e}\")

    async def _get_market_data(self) -> List[Dict]:
        \"\"\"Получение рыночных данных с Bybit\"\"\"
        try:
            async with self.session.get(
                    f\"{Settings.BYBIT['rest_url']}/v5/market/tickers\",
                    params={'category': 'linear'},
                    timeout=Settings.BYBIT['timeout']
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('retCode') == 0:
                        return [
                            coin for coin in data.get('result', {}).get('list', [])
                            if coin['symbol'].endswith('USDT')
                        ]
            return []
        except Exception as e:
            logger.error(f\"❌ Ошибка получения рыночных данных: {e}\")
            return []

    def _filter_coins_by_volume(self, market_data: List[Dict]) -> List[Dict]:
        \"\"\"Фильтрация монет по объему\"\"\"
        min_volume = Settings.SCANNER['min_volume']
        filtered = [
            coin for coin in market_data
            if float(coin.get('volume24h', 0)) >= min_volume
        ]
        return sorted(filtered, key=lambda x: float(x.get('turnover24h', 0)), reverse=True)

    async def _analyze_coin(self, coin_data: Dict) -> None:
        \"\"\"Анализ отдельной монеты на Fibonacci setup\"\"\"
        try:
            symbol = coin_data['symbol'].replace('USDT', '')
            current_price = float(coin_data.get('lastPrice', 0))

            # Получаем исторические данные для анализа
            klines = await self._get_klines(symbol)
            if not klines or len(klines) < 50:
                return

            # Анализируем тренд и находим экстремумы
            prices = [float(k['close']) for k in klines]

            if self.calculator:
                # Находим swing points
                swing_low, swing_high = self.calculator.find_swing_points(prices)

                if swing_low > 0 and swing_high > 0:
                    # Определяем направление
                    direction = \"BUY\" if current_price > (swing_low + swing_high) / 2 else \"SELL\"

                    # Рассчитываем Fibonacci уровни
                    fib_levels = self.calculator.calculate_levels(swing_low, swing_high, direction)

                    # Проверяем минимальное движение
                    if fib_levels['movement_percent'] >= Settings.FIBONACCI['min_swing_percent']:
                        # Создаем сигнал
                        signal_data = {
                            'symbol': symbol,
                            'direction': direction,
                            'current_price': current_price,
                            'swing_low': swing_low,
                            'swing_high': swing_high,
                            'movement_percent': fib_levels['movement_percent'],
                            'entry_prices': fib_levels['entry_prices'],
                            'tp_prices': fib_levels['tp_prices'],
                            'sl_price': fib_levels['sl_price']
                        }

                        # Сохраняем сигнал в БД
                        if self.database_manager:
                            signal_id = await self.database_manager.save_signal(signal_data)
                            if signal_id:
                                logger.info(f\"🎯 Найден Fibonacci сигнал #{signal_id} для {symbol} {direction}\")

        except Exception as e:
            logger.error(f\"❌ Ошибка анализа {coin_data.get('symbol', 'unknown')}: {e}\")

    async def _get_klines(self, symbol: str, interval: str = \"15\", limit: int = 100) -> Optional[List[Dict]]:
        \"\"\"Получение исторических данных\"\"\"
        try:
            async with self.session.get(
                    f\"{Settings.BYBIT['rest_url']}/v5/market/kline\",
                    params={
                        'category': 'linear',
                        'symbol': f\"{symbol}USDT\",
                        'interval': interval,
                        'limit': limit
                    },
                    timeout=Settings.BYBIT['timeout']
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('retCode') == 0:
                        klines_data = data.get('result', {}).get('list', [])

                        formatted_klines = []
                        for k in klines_data[::-1]:  # Реверсируем чтобы получить от старых к новым
                            try:
                                kline = {
                                    'timestamp': int(k[0]),
                                    'open': float(k[1]),
                                    'high': float(k[2]),
                                    'low': float(k[3]),
                                    'close': float(k[4]),
                                    'volume': float(k[5])
                                }
                                formatted_klines.append(kline)
                            except (ValueError, IndexError):
                                continue

                        return formatted_klines
            return None
        except Exception as e:
            logger.debug(f\"⚠️ Ошибка получения klines для {symbol}: {e}\")
            return None
""")
    print("📄 Созданы: scanner файлы")


def create_tracker_files(current_dir):
    # trackers/__init__.py
    with open(current_dir / "trackers" / "__init__.py", "w") as f:
        f.write("""from .price_tracker import PriceTracker
__all__ = ['PriceTracker']
""")

    # trackers/price_tracker.py
    with open(current_dir / "trackers" / "price_tracker.py", "w", encoding="utf-8") as f:
        f.write("""import asyncio
import logging
import websockets
import json
from typing import Dict, Set, Optional, List
from core.component import Component
from config.settings import Settings

logger = logging.getLogger('gandalf.tracker')

class PriceTracker(Component):
    \"\"\"Трекер цен через WebSocket с реальным подключением к Bybit\"\"\"

    def __init__(self):
        super().__init__('tracker', True)
        self.websocket = None
        self.position_manager = None
        self.tracked_symbols: Set[str] = set()
        self._shutdown = False
        self.reconnect_delay = Settings.TRACKER['reconnect_delay']

    async def _initialize(self) -> bool:
        \"\"\"Инициализация трекера\"\"\"
        self.logger.info(\"📡 PriceTracker инициализирован\")
        return True

    async def _start(self) -> None:
        \"\"\"Запуск трекера с WebSocket подключением\"\"\"
        self.logger.info(\"📡 PriceTracker запущен\")

        while not self._shutdown:
            try:
                await self._run_websocket()
            except Exception as e:
                logger.error(f\"❌ WebSocket ошибка: {e}, переподключение через {self.reconnect_delay}сек\")
                await asyncio.sleep(self.reconnect_delay)

    async def _stop(self) -> None:
        \"\"\"Остановка трекера\"\"\"
        self._shutdown = True
        if self.websocket:
            await self.websocket.close()
        self.logger.info(\"📡 PriceTracker остановлен\")

    async def _run_websocket(self):
        \"\"\"Основной цикл WebSocket подключения\"\"\"
        try:
            async with websockets.connect(
                    Settings.BYBIT['ws_url'],
                    ping_interval=20,
                    ping_timeout=10,
                    close_timeout=10
            ) as websocket:
                self.websocket = websocket
                self.logger.info(\"✅ WebSocket подключен к Bybit\")

                # Подписываемся на отслеживаемые символы
                await self._update_subscriptions()

                # Слушаем сообщения
                async for message in websocket:
                    if self._shutdown:
                        break
                    await self._handle_websocket_message(message)

        except websockets.exceptions.ConnectionClosed as e:
            logger.warning(f\"🔌 WebSocket соединение закрыто: {e}\")
        except Exception as e:
            logger.error(f\"❌ WebSocket ошибка: {e}\")

    async def _handle_websocket_message(self, message: str):
        \"\"\"Обработка сообщений WebSocket\"\"\"
        try:
            data = json.loads(message)

            # Обрабатываем ticker данные
            if 'topic' in data and 'tickers.' in data['topic']:
                await self._process_ticker_data(data)

            # Обрабатываем ответы на подписки
            elif 'op' in data and 'success' in data:
                if data['success']:
                    logger.debug(\"✅ WebSocket операция успешна\")
                else:
                    logger.error(f\"❌ WebSocket ошибка: {data.get('retMsg', 'Unknown')}\")

        except json.JSONDecodeError:
            logger.error(f\"❌ Невалидный JSON WebSocket: {message}\")
        except Exception as e:
            logger.error(f\"❌ Ошибка обработки WebSocket сообщения: {e}\")

    async def _process_ticker_data(self, data: Dict):
        \"\"\"Обработка данных ticker\"\"\"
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
            logger.error(f\"❌ Ошибка обработки ticker данных: {e}\")

    async def _update_subscriptions(self):
        \"\"\"Обновление подписок WebSocket\"\"\"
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
            logger.error(f\"❌ Ошибка обновления подписок: {e}\")

    async def _subscribe_to_symbols(self, symbols: List[str]):
        \"\"\"Подписка на символы в WebSocket\"\"\"
        if not symbols or not self.websocket:
            return

        try:
            subscription_args = [f\"tickers.{symbol}USDT\" for symbol in symbols]

            subscribe_message = {
                \"op\": \"subscribe\",
                \"args\": subscription_args
            }

            await self.websocket.send(json.dumps(subscribe_message))
            logger.info(f\"✅ Подписка WebSocket на {len(symbols)} символов: {symbols}\")

        except Exception as e:
            logger.error(f\"❌ Ошибка подписки WebSocket: {e}\")

    async def _unsubscribe_from_symbols(self, symbols: List[str]):
        \"\"\"Отписка от символов в WebSocket\"\"\"
        if not symbols or not self.websocket:
            return

        try:
            subscription_args = [f\"tickers.{symbol}USDT\" for symbol in symbols]

            unsubscribe_message = {
                \"op\": \"unsubscribe\",
                \"args\": subscription_args
            }

            await self.websocket.send(json.dumps(unsubscribe_message))
            logger.info(f\"❌ Отписка WebSocket от {len(symbols)} символов: {symbols}\")

        except Exception as e:
            logger.error(f\"❌ Ошибка отписки WebSocket: {e}\")

    async def subscribe_to_symbol(self, symbol: str) -> bool:
        \"\"\"Ручная подписка на символ\"\"\"
        try:
            if symbol not in self.tracked_symbols:
                self.tracked_symbols.add(symbol)
                await self._subscribe_to_symbols([symbol])
            return True
        except Exception as e:
            logger.error(f\"❌ Ошибка подписки на {symbol}: {e}\")
            return False
""")
    print("📄 Созданы: tracker файлы")


def create_calculator_files(current_dir):
    # calculators/__init__.py
    with open(current_dir / "calculators" / "__init__.py", "w") as f:
        f.write("""from .fibonacci_calculator import FibonacciCalculator
__all__ = ['FibonacciCalculator']
""")

    # calculators/fibonacci_calculator.py
    with open(current_dir / "calculators" / "fibonacci_calculator.py", "w", encoding="utf-8") as f:
        f.write("""import logging
import numpy as np
from typing import Dict, List, Tuple
from config.settings import Settings

logger = logging.getLogger('gandalf.calculator')

class FibonacciCalculator:
    \"\"\"Калькулятор Fibonacci уровней\"\"\"

    def __init__(self):
        self.retracement_levels = Settings.FIBONACCI['entry_levels']
        self.extension_levels = Settings.FIBONACCI['tp_levels']

    def calculate_levels(self, swing_low: float, swing_high: float, direction: str) -> Dict:
        \"\"\"Расчет Fibonacci уровней для сигнала\"\"\"
        try:
            price_range = swing_high - swing_low

            if direction == \"BUY\":
                # Для BUY: входы на откатах, TP на расширениях
                entry_prices = [
                    swing_high - (price_range * level)
                    for level in self.retracement_levels
                ]
                tp_prices = [
                    swing_high + (price_range * (level - 1))
                    for level in self.extension_levels
                ]
                sl_price = swing_low * 0.99  # SL ниже swing_low
            else:  # SELL
                # Для SELL: входы на откатах, TP на расширениях
                entry_prices = [
                    swing_low + (price_range * level)
                    for level in self.retracement_levels
                ]
                tp_prices = [
                    swing_low - (price_range * (level - 1))
                    for level in self.extension_levels
                ]
                sl_price = swing_high * 1.01  # SL выше swing_high

            return {
                'entry_prices': entry_prices[:3],  # Берем первые 3 уровня
                'tp_prices': tp_prices[:3],
                'sl_price': sl_price,
                'swing_low': swing_low,
                'swing_high': swing_high,
                'price_range': price_range,
                'movement_percent': (price_range / swing_low) * 100
            }

        except Exception as e:
            logger.error(f\"❌ Ошибка расчета Fibonacci: {e}\")
            return {
                'entry_prices': [],
                'tp_prices': [],
                'sl_price': 0,
                'swing_low': swing_low,
                'swing_high': swing_high,
                'price_range': 0,
                'movement_percent': 0
            }

    def find_swing_points(self, prices: List[float], window: int = 5) -> Tuple[float, float]:
        \"\"\"Поиск экстремумов для Fibonacci анализа\"\"\"
        try:
            if len(prices) < window * 2:
                return 0.0, 0.0

            swing_lows = []
            swing_highs = []

            for i in range(window, len(prices) - window):
                if prices[i] == min(prices[i - window:i + window + 1]):
                    swing_lows.append(prices[i])
                if prices[i] == max(prices[i - window:i + window + 1]):
                    swing_highs.append(prices[i])

            if not swing_lows or not swing_highs:
                return 0.0, 0.0

            return min(swing_lows), max(swing_highs)

        except Exception as e:
            logger.error(f\"❌ Ошибка поиска экстремумов: {e}\")
            return 0.0, 0.0

    def validate_signal(self, signal_data: Dict) -> bool:
        \"\"\"Валидация Fibonacci сигнала\"\"\"
        try:
            movement_percent = signal_data.get('movement_percent', 0)
            entry_prices = signal_data.get('entry_prices', [])
            tp_prices = signal_data.get('tp_prices', [])

            # Проверяем минимальное движение
            if movement_percent < Settings.FIBONACCI['min_swing_percent']:
                return False

            # Проверяем наличие уровней
            if len(entry_prices) < 3 or len(tp_prices) < 3:
                return False

            # Проверяем логику цен
            direction = signal_data.get('direction', 'BUY')
            current_price = signal_data.get('current_price', 0)

            if direction == \"BUY\":
                if not all(price < current_price for price in entry_prices):
                    return False
            else:  # SELL
                if not all(price > current_price for price in entry_prices):
                    return False

            return True

        except Exception as e:
            logger.error(f\"❌ Ошибка валидации сигнала: {e}\")
            return False
""")
    print("📄 Созданы: calculator файлы")


def create_ui_files(current_dir):
    # ui/__init__.py
    with open(current_dir / "ui" / "__init__.py", "w") as f:
        f.write("""from .telegram_bot import TelegramBot
__all__ = ['TelegramBot']
""")

    # ui/telegram_bot.py
    with open(current_dir / "ui" / "telegram_bot.py", "w", encoding="utf-8") as f:
        f.write("""import logging
import aiohttp
from core.component import Component
from config.settings import Settings

logger = logging.getLogger('gandalf.telegram')

class TelegramBot(Component):
    \"\"\"Telegram бот для уведомлений с реальной отправкой сообщений\"\"\"

    def __init__(self):
        super().__init__('telegram', Settings.TELEGRAM['enabled'])
        self.bot_token = Settings.TELEGRAM['bot_token']
        self.chat_id = Settings.TELEGRAM['chat_id']
        self.session = None

    async def _initialize(self) -> bool:
        \"\"\"Инициализация Telegram бота\"\"\"
        if not self.enabled:
            self.logger.info(\"📱 TelegramBot: ВЫКЛЮЧЕН\")
            return True

        if not self.bot_token or not self.chat_id:
            self.logger.warning(\"⚠️ TelegramBot: не указаны bot_token или chat_id\")
            self.enabled = False
            return True

        try:
            self.session = aiohttp.ClientSession()

            # Проверяем доступность бота
            url = f\"https://api.telegram.org/bot{self.bot_token}/getMe\"
            async with self.session.get(url, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('ok'):
                        bot_name = data['result']['first_name']
                        self.logger.info(f\"📱 TelegramBot подключен: {bot_name}\")
                        return True

            self.logger.error(\"❌ Не удалось подключиться к Telegram Bot API\")
            self.enabled = False
            return True

        except Exception as e:
            self.logger.error(f\"❌ Ошибка инициализации TelegramBot: {e}\")
            self.enabled = False
            return True

    async def _start(self) -> None:
        \"\"\"Запуск Telegram бота\"\"\"
        if self.enabled:
            self.logger.info(\"📱 TelegramBot запущен\")

    async def _stop(self) -> None:
        \"\"\"Остановка Telegram бота\"\"\"
        if self.session:
            await self.session.close()
        if self.enabled:
            self.logger.info(\"📱 TelegramBot остановлен\")

    async def _send_message(self, text: str) -> bool:
        \"\"\"Отправка сообщения в Telegram\"\"\"
        if not self.enabled:
            return False

        try:
            url = f\"https://api.telegram.org/bot{self.bot_token}/sendMessage\"
            payload = {
                'chat_id': self.chat_id,
                'text': text,
                'parse_mode': 'HTML'
            }

            async with self.session.post(url, json=payload, timeout=10) as response:
                result = await response.json()
                if result.get('ok'):
                    return True
                else:
                    logger.error(f\"❌ Telegram API ошибка: {result.get('description')}\")
                    return False

        except Exception as e:
            logger.error(f\"❌ Ошибка отправки Telegram сообщения: {e}\")
            return False

    async def notify_signal(self, signal_data: dict) -> bool:
        \"\"\"Уведомление о новом сигнале\"\"\"
        try:
            symbol = signal_data.get('symbol', 'Unknown')
            direction = signal_data.get('direction', 'Unknown')
            price = signal_data.get('current_price', 0)
            signal_id = signal_data.get('id', 'Unknown')
            movement_percent = signal_data.get('movement_percent', 0)

            message = (
                f\"🎯 <b>НОВЫЙ СИГНАЛ #{signal_id}</b>\\n\"
                f\"Символ: {symbol}\\n\"
                f\"Направление: {direction}\\n\"
                f\"Цена: {price:.4f}\\n\"
                f\"Движение: {movement_percent:.2f}%\\n\"
                f\"Время: {self._get_current_time()}\"
            )

            success = await self._send_message(message)
            if success:
                logger.info(f\"📱 Уведомление о сигнале #{signal_id} отправлено\")
            return success

        except Exception as e:
            logger.error(f\"❌ Ошибка уведомления о сигнале: {e}\")
            return False

    async def notify_entry_activation(self, signal_id: int, entry_index: int, price: float, capital_status: str):
        \"\"\"Уведомление об активации входа\"\"\"
        try:
            status_text = \"REAL 💰\" if capital_status == 'real' else \"VIRTUAL ⚡\"

            message = (
                f\"💼 <b>АКТИВИРОВАН ВХОД</b>\\n\"
                f\"Сигнал: #{signal_id}\\n\"
                f\"Вход: {entry_index + 1}\\n\"
                f\"Цена: {price:.4f}\\n\"
                f\"Статус: {status_text}\\n\"
                f\"Время: {self._get_current_time()}\"
            )

            success = await self._send_message(message)
            if success:
                logger.info(f\"📱 Уведомление о входе {entry_index + 1} сигнала #{signal_id} отправлено\")

        except Exception as e:
            logger.error(f\"❌ Ошибка уведомления о активации входа: {e}\")

    async def notify_take_profit(self, signal_id: int, tp_index: int, price: float, pnl: float):
        \"\"\"Уведомление о срабатывании Take Profit\"\"\"
        try:
            pnl_text = f\"+{pnl:.2f}%\" if pnl > 0 else f\"{pnl:.2f}%\"

            message = (
                f\"🎉 <b>TAKE PROFIT АКТИВИРОВАН</b>\\n\"
                f\"Сигнал: #{signal_id}\\n\"
                f\"TP: {tp_index + 1}\\n\"
                f\"Цена: {price:.4f}\\n\"
                f\"P&L: {pnl_text}\\n\"
                f\"Время: {self._get_current_time()}\"
            )

            await self._send_message(message)

        except Exception as e:
            logger.error(f\"❌ Ошибка уведомления о TP: {e}\")

    async def notify_stop_loss(self, signal_id: int, price: float, pnl: float, reason: str):
        \"\"\"Уведомление о срабатывании Stop Loss\"\"\"
        try:
            pnl_text = f\"+{pnl:.2f}%\" if pnl > 0 else f\"{pnl:.2f}%\"

            message = (
                f\"🛑 <b>STOP LOSS АКТИВИРОВАН</b>\\n\"
                f\"Сигнал: #{signal_id}\\n\"
                f\"Цена: {price:.4f}\\n\"
                f\"P&L: {pnl_text}\\n\"
                f\"Причина: {reason}\\n\"
                f\"Время: {self._get_current_time()}\"
            )

            await self._send_message(message)

        except Exception as e:
            logger.error(f\"❌ Ошибка уведомления о SL: {e}\")

    def _get_current_time(self):
        \"\"\"Получение текущего времени для уведомлений\"\"\"
        from datetime import datetime
        return datetime.now().strftime('%Y-%m-%d %H:%M:%S')
""")
    print("📄 Созданы: ui файлы")


def create_strategy_files(current_dir):
    # strategies/__init__.py
    with open(current_dir / "strategies" / "__init__.py", "w") as f:
        f.write("""from .fibonacci_strategy import FibonacciStrategy
__all__ = ['FibonacciStrategy']
""")

    # strategies/fibonacci_strategy.py
    with open(current_dir / "strategies" / "fibonacci_strategy.py", "w", encoding="utf-8") as f:
        f.write("""import logging
from typing import Dict, List
from config.settings import Settings

logger = logging.getLogger('gandalf.strategy')

class FibonacciStrategy:
    \"\"\"Fibonacci торговая стратегия\"\"\"

    def __init__(self):
        self.name = \"Fibonacci Retracement\"
        self.description = \"Стратегия на основе Fibonacci уровней\"

    def analyze_market_structure(self, prices: List[float]) -> Dict:
        \"\"\"Анализ рыночной структуры\"\"\"
        try:
            if len(prices) < 20:
                return {'trend': 'NEUTRAL', 'strength': 0}

            # Простой анализ тренда
            short_ma = sum(prices[-5:]) / 5
            long_ma = sum(prices[-20:]) / 20

            if short_ma > long_ma:
                trend = 'BULLISH'
                strength = (short_ma - long_ma) / long_ma * 100
            else:
                trend = 'BEARISH'
                strength = (long_ma - short_ma) / long_ma * 100

            return {
                'trend': trend,
                'strength': abs(strength),
                'short_ma': short_ma,
                'long_ma': long_ma
            }

        except Exception as e:
            logger.error(f\"❌ Ошибка анализа структуры рынка: {e}\")
            return {'trend': 'NEUTRAL', 'strength': 0}

    def validate_setup(self, symbol: str, current_price: float, fib_levels: Dict, market_structure: Dict) -> bool:
        \"\"\"Валидация Fibonacci setup'а\"\"\"
        try:
            # Проверяем минимальное движение
            if fib_levels['movement_percent'] < Settings.FIBONACCI['min_swing_percent']:
                return False

            # Проверяем силу тренда
            if market_structure['strength'] < 2.0:  # Минимум 2% разницы между MA
                return False

            # Проверяем логику цен для направления
            direction = fib_levels.get('direction', 'BUY')
            if direction == \"BUY\":
                # Для BUY тренд должен быть BULLISH
                if market_structure['trend'] != 'BULLISH':
                    return False
            else:
                # Для SELL тренд должен быть BEARISH
                if market_structure['trend'] != 'BEARISH':
                    return False

            return True

        except Exception as e:
            logger.error(f\"❌ Ошибка валидации setup'а: {e}\")
            return False
""")
    print("📄 Созданы: strategy файлы")


def create_monitoring_files(current_dir):
    # monitoring/__init__.py
    with open(current_dir / "monitoring" / "__init__.py", "w") as f:
        f.write("""from .monitor import GandalfMonitor
__all__ = ['GandalfMonitor']
""")

    # monitoring/monitor.py
    with open(current_dir / "monitoring" / "monitor.py", "w", encoding="utf-8") as f:
        f.write("""import asyncio
import logging
import aiosqlite
from typing import Dict, List
from config.settings import Settings

logger = logging.getLogger('gandalf.monitor')

class GandalfMonitor:
    \"\"\"Мониторинг состояния бота в реальном времени\"\"\"

    def __init__(self, bot):
        self.bot = bot
        self.db_path = Settings.DATABASE['path']
        self._shutdown = False

    async def start_monitoring(self):
        \"\"\"Запуск мониторинга\"\"\"
        logger.info(\"📊 Мониторинг запущен\")

        while not self._shutdown:
            try:
                await self._display_status()
                await asyncio.sleep(5)  # Обновление каждые 5 секунд
            except Exception as e:
                logger.error(f\"❌ Ошибка мониторинга: {e}\")
                await asyncio.sleep(10)

    async def _display_status(self):
        \"\"\"Отображение статуса системы\"\"\"
        try:
            # Получаем статус бота
            bot_status = self.bot.get_status()

            # Получаем статистику из БД
            db_stats = await self._get_database_stats()

            # Формируем отчет
            report = self._format_status_report(bot_status, db_stats)

            # Выводим отчет
            print(\"\\033c\", end=\"\")  # Очищаем экран
            print(report)

        except Exception as e:
            logger.error(f\"❌ Ошибка отображения статуса: {e}\")

    async def _get_database_stats(self) -> Dict:
        \"\"\"Получение статистики из базы данных\"\"\"
        try:
            async with aiosqlite.connect(self.db_path) as conn:
                # Общая статистика
                cursor = await conn.execute(\"SELECT COUNT(*) FROM signals\")
                total_signals = (await cursor.fetchone())[0]

                cursor = await conn.execute(\"SELECT COUNT(*) FROM signals WHERE status = 'active'\")
                active_signals = (await cursor.fetchone())[0]

                cursor = await conn.execute(\"SELECT COUNT(*) FROM signals WHERE status = 'pending'\")
                pending_signals = (await cursor.fetchone())[0]

                cursor = await conn.execute(\"SELECT COUNT(*) FROM positions WHERE status = 'active'\")
                active_positions = (await cursor.fetchone())[0]

                cursor = await conn.execute(
                    \"SELECT SUM(margin) FROM positions WHERE status = 'active' AND capital_status = 'real'\")
                used_margin = (await cursor.fetchone())[0] or 0

                return {
                    'total_signals': total_signals,
                    'active_signals': active_signals,
                    'pending_signals': pending_signals,
                    'active_positions': active_positions,
                    'used_margin': used_margin
                }

        except Exception as e:
            logger.error(f\"❌ Ошибка получения статистики БД: {e}\")
            return {}

    def _format_status_report(self, bot_status: Dict, db_stats: Dict) -> str:
        \"\"\"Форматирование отчета о статусе\"\"\"
        report = []
        report.append(\"🧙‍♂️ GANDALF TRADING BOT 3.0 - МОНИТОРИНГ\")
        report.append(\"=\" * 50)

        # Статус бота
        report.append(\"📊 СТАТУС СИСТЕМЫ:\")
        report.append(f\"   Бот: {'🟢 ЗАПУЩЕН' if bot_status['bot_running'] else '🔴 ОСТАНОВЛЕН'}\")

        # Компоненты
        report.append(\"   Компоненты:\")
        for name, component in bot_status['components'].items():
            status_icon = \"🟢\" if component['running'] else \"🟡\" if component['initialized'] else \"🔴\"
            enabled_icon = \"✅\" if component['enabled'] else \"❌\"
            report.append(
                f\"     {status_icon} {name}: {enabled_icon} {'Запущен' if component['running'] else 'Инициализирован' if component['initialized'] else 'Выключен'}\")

        # Статистика БД
        report.append(\"\")
        report.append(\"📈 СТАТИСТИКА:\")
        report.append(f\"   Всего сигналов: {db_stats.get('total_signals', 0)}\")
        report.append(f\"   Активных сигналов: {db_stats.get('active_signals', 0)}\")
        report.append(f\"   Ожидающих сигналов: {db_stats.get('pending_signals', 0)}\")
        report.append(f\"   Активных позиций: {db_stats.get('active_positions', 0)}\")
        report.append(f\"   Использовано маржи: ${db_stats.get('used_margin', 0):.2f}\")

        # Капитал
        capital_component = self.bot.get_component('capital')
        if capital_component:
            capital_status = capital_component.get_status()
            if capital_status['enabled']:
                report.append(\"\")
                report.append(\"💰 КАПИТАЛ:\")
                report.append(f\"   Доступно: ${capital_status.get('available_capital', 0):.2f}\")
                report.append(f\"   Использовано: ${capital_status.get('used_capital', 0):.2f}\")
                report.append(
                    f\"   Активных сигналов: {capital_status.get('active_signals', 0)}/{capital_status.get('max_signals', 0)}\")

        report.append(\"\")
        report.append(\"🕒 Последнее обновление: \" + self._get_current_time())
        report.append(\"ℹ️  Для выхода: Ctrl+C\")

        return \"\\n\".join(report)

    def _get_current_time(self):
        \"\"\"Получение текущего времени\"\"\"
        from datetime import datetime
        return datetime.now().strftime('%H:%M:%S')

    def stop(self):
        \"\"\"Остановка мониторинга\"\"\"
        self._shutdown = True
        logger.info(\"📊 Мониторинг остановлен\")
""")
    print("📄 Созданы: monitoring файлы")


if __name__ == "__main__":
    deploy_complete_gandalf()