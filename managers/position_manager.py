import logging
import asyncio
from typing import Dict, List, Optional
from core.component import Component
from config.settings import Settings

logger = logging.getLogger('gandalf.position')

class PositionManager(Component):
    """Менеджер позиций - активирует ВСЕ входы с правильным статусом"""

    def __init__(self, capital_manager=None, database_manager=None, calculator=None, telegram_bot=None):
        super().__init__('position', True)
        self.capital_manager = capital_manager
        self.database_manager = database_manager
        self.calculator = calculator
        self.telegram_bot = telegram_bot
        self.tracker = None
        self.active_signals = {}

    async def _initialize(self) -> bool:
        """Инициализация менеджера позиций"""
        self.logger.info("💼 PositionManager инициализирован")
        return True

    async def _start(self) -> None:
        """Запуск менеджера позиций"""
        self.logger.info("💼 PositionManager запущен")

    async def _stop(self) -> None:
        """Остановка менеджера позиций"""
        self.logger.info("💼 PositionManager остановлен")

    async def handle_price_update(self, symbol: str, current_price: float):
        """Обработка обновления цены - основная логика активации входов"""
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
            logger.error(f"❌ Ошибка обработки цены для {symbol}: {e}")

    async def _should_activate_entry(self, signal: Dict, entry_index: int, current_price: float) -> bool:
        """Проверяет, должен ли активироваться вход"""
        try:
            entry_price = signal.get('entry_prices', [])[entry_index]
            direction = signal['direction']

            # Проверяем достижение цены входа
            if direction == "BUY":
                return current_price <= entry_price
            else:  # SELL
                return current_price >= entry_price

        except Exception as e:
            logger.error(f"❌ Ошибка проверки активации входа: {e}")
            return False

    async def activate_entry(self, signal_id: int, entry_index: int, price: float):
        """✅ ВСЕГДА активирует вход, определяет статус real/virtual"""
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
                f"💼 АКТИВИРОВАН вход {entry_index + 1} для #{signal_id}: Статус: {capital_status}, Цена: {price:.4f}")

        except Exception as e:
            self.logger.error(f"❌ Ошибка активации входа: {e}")
