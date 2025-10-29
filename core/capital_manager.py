# core/capital_manager.py
"""
Менеджер капитала и риск-менеджмента - ОБНОВЛЕННАЯ ВЕРСИЯ
"""

import logging
from typing import Dict, List, Optional
from datetime import datetime
from dataclasses import dataclass

from core.event_bus import Event, EventType, event_bus


@dataclass
class DailyStats:
    """Дневная статистика торговли"""
    date: str
    starting_balance: float
    ending_balance: float
    total_pnl: float
    trades_count: int
    winning_trades: int
    losing_trades: int
    max_drawdown: float
    fees_paid: float = 0.0


class CapitalManager:
    """
    Менеджер капитала для контроля рисков и управления деньгами
    """

    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)

        # Инициализация капитала
        self.total_capital = config.virtual_capital
        self.available_capital = config.virtual_capital
        self.allocated_capital = 0.0
        self.realized_pnl = 0.0
        self.unrealized_pnl = 0.0

        # Статистика
        self.daily_stats: Dict[str, DailyStats] = {}
        self.trade_history: List[Dict] = []

        # Подписка на события
        event_bus.subscribe(EventType.POSITION_OPENED, self.on_position_opened)
        event_bus.subscribe(EventType.POSITION_CLOSED, self.on_position_closed)  # ДОБАВИЛИ ПОДПИСКУ

    async def on_position_opened(self, event: Event) -> None:
        """Обработка открытия позиции"""
        try:
            data = event.data
            symbol = data['symbol']

            # Расчет выделенного капитала
            allocated = data['quantity'] * data['entry_price']
            self.allocated_capital += allocated
            self.available_capital -= allocated

            self.logger.info(f"💰 Выделен капитал для {symbol}: ${allocated:.2f}")
            self.logger.info(f"📊 Капитал: Доступно ${self.available_capital:.2f}, "
                             f"Выделено ${self.allocated_capital:.2f}")

        except Exception as e:
            self.logger.error(f"❌ Ошибка обработки открытия позиции: {e}")

    async def on_position_closed(self, event: Event) -> None:
        """Обработка закрытия позиции - НОВЫЙ МЕТОД"""
        try:
            data = event.data
            symbol = data['symbol']
            pnl = data['pnl']

            # Расчет возвращаемого капитала
            allocated = data['quantity'] * data['entry_price']

            # Возвращаем выделенный капитал и добавляем PnL
            self.allocated_capital -= allocated
            self.available_capital += allocated + pnl
            self.realized_pnl += pnl

            self.logger.info(f"💰 Возвращен капитал для {symbol}: ${allocated:.2f}")
            self.logger.info(f"📈 Зафиксирован PnL: ${pnl:.2f}")
            self.logger.info(f"📊 Капитал: Доступно ${self.available_capital:.2f}, "
                             f"Выделено ${self.allocated_capital:.2f}")

        except Exception as e:
            self.logger.error(f"❌ Ошибка обработки закрытия позиции: {e}")

    def can_open_position(self, symbol: str, required_capital: float) -> bool:
        """Проверка возможности открытия позиции"""
        # Проверка доступного капитала
        if self.available_capital < required_capital:
            self.logger.warning(f"❌ Недостаточно капитала для {symbol}. "
                                f"Нужно: ${required_capital:.2f}, Доступно: ${self.available_capital:.2f}")
            return False

        # Проверка максимального риска на портфель
        portfolio_risk = self.allocated_capital / self.total_capital
        max_risk = 0.8  # Максимум 80% капитала в позициях

        if portfolio_risk > max_risk:
            self.logger.warning(f"⚠️ Достигнут лимит риска портфеля: {portfolio_risk:.1%}")
            return False

        return True

    def calculate_position_size(self, symbol: str, entry_price: float, confidence: float) -> float:
        """Расчет размера позиции на основе риск-менеджмента"""
        # Базовый риск на сделку (1% от капитала)
        base_risk_amount = self.total_capital * 0.01

        # Корректировка на основе уверенности
        confidence_multiplier = min(confidence / 0.7, 1.5)  # Максимум +50% при высокой уверенности
        risk_amount = base_risk_amount * confidence_multiplier

        # Расчет количества
        quantity = risk_amount / entry_price

        self.logger.debug(f"📏 Расчет позиции {symbol}: цена ${entry_price:.2f}, "
                          f"уверенность {confidence:.1%}, размер {quantity:.6f}")

        return quantity

    def get_capital_stats(self) -> Dict[str, float]:
        """Получение статистики капитала"""
        return {
            'total_capital': self.total_capital,
            'available_capital': self.available_capital,
            'allocated_capital': self.allocated_capital,
            'realized_pnl': self.realized_pnl,
            'unrealized_pnl': self.unrealized_pnl,
            'portfolio_risk_ratio': self.allocated_capital / self.total_capital if self.total_capital > 0 else 0
        }

    def get_risk_metrics(self) -> Dict[str, float]:
        """Получение метрик риска"""
        return {
            'max_position_risk': 0.01,  # 1% на позицию
            'max_portfolio_risk': 0.8,  # 80% всего капитала
            'current_portfolio_risk': self.allocated_capital / self.total_capital,
            'available_risk_capacity': 0.8 - (self.allocated_capital / self.total_capital)
        }