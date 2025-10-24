import logging
from typing import Dict
from core.component import Component
from config.settings import Settings

logger = logging.getLogger('gandalf.capital')

class CapitalManager(Component):
    """Менеджер капитала с поддержкой real/virtual сделок"""

    def __init__(self):
        super().__init__('capital', Settings.CAPITAL['enabled'])
        self.available_capital = Settings.CAPITAL['total_deposit']
        self.used_capital = 0
        self.max_active_signals = Settings.CAPITAL['max_active_signals']
        self.margin_per_signal = Settings.CAPITAL['margin_per_signal']
        self.active_signals_count = 0

    async def _initialize(self) -> bool:
        """Инициализация менеджера капитала"""
        if not self.enabled:
            self.logger.info("💰 CapitalManager: ВЫКЛЮЧЕН - капитал не ограничивается")
            return True

        self.logger.info(f"💰 CapitalManager: ${self.available_capital:.2f} доступно")
        return True

    async def _start(self) -> None:
        """Запуск менеджера капитала"""
        if self.enabled:
            self.logger.info("💰 CapitalManager запущен")

    async def _stop(self) -> None:
        """Остановка менеджера капитала"""
        if self.enabled:
            self.logger.info("💰 CapitalManager остановлен")

    async def get_entry_status(self, signal_id: int) -> str:
        """Определяет статус входа (real/virtual) БЕЗ блокировки"""
        if not self.enabled:
            return 'real'

        # Проверяем лимиты, но НЕ блокируем активацию
        can_trade = await self._check_capital_limits()
        return 'real' if can_trade else 'virtual'

    async def reserve_capital_for_entry(self, signal_id: int, entry_index: int, margin: float) -> bool:
        """Резервирует капитал ТОЛЬКО для real входов"""
        if not self.enabled:
            return True

        # 🔥 Резервируем только если можем
        if await self._check_capital_limits():
            self.used_capital += margin
            self.active_signals_count += 1
            self.logger.info(f"💰 Зарезервирован капитал ${margin:.2f} для входа {entry_index + 1} сигнала #{signal_id}")
            return True

        self.logger.warning(f"⚠️ Не удалось зарезервировать капитал для входа {entry_index + 1} сигнала #{signal_id}")
        return False

    async def _check_capital_limits(self) -> bool:
        """Проверка лимитов капитала (используется ТОЛЬКО для определения статуса)"""
        if (self.active_signals_count >= self.max_active_signals or
                self.used_capital >= self.available_capital):
            return False
        return True

    def get_status(self) -> Dict:
        """Статус менеджера капитала"""
        status = super().get_status()
        if self.enabled:
            status.update({
                'available_capital': self.available_capital,
                'used_capital': self.used_capital,
                'active_signals': self.active_signals_count,
                'max_signals': self.max_active_signals
            })
        return status
