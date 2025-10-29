from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional
import logging
from datetime import datetime
from core.event_bus import Event, EventType, event_bus
from core.capital_manager import CapitalManager


class PositionStatus(Enum):
    OPEN = "open"
    CLOSED = "closed"
    PENDING = "pending"


class OrderType(Enum):
    MARKET = "market"
    LIMIT = "limit"


@dataclass
class Position:
    symbol: str
    direction: str  # "long" or "short"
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


class PositionManager:
    def __init__(self, config):
        self.config = config
        self.event_bus = event_bus
        self.positions: Dict[str, Position] = {}
        self.logger = logging.getLogger(__name__)

        # ДОБАВЛЯЕМ Capital Manager
        self.capital_manager = CapitalManager(config)

        # Минимальная уверенность для открытия позиции
        self.min_confidence = 0.7  # 70%

        # Регистрируем обработчики событий
        self._register_event_handlers()

    def _register_event_handlers(self):
        """Регистрируем обработчики событий"""
        self.event_bus.subscribe(EventType.TREND_SETUP_FOUND, self.handle_trade_signal)

    async def handle_trade_signal(self, event):
        """Обработка торгового сигнала от Scanner"""
        setup = event.data['setup']

        # Фильтрация сигналов
        if not self._should_open_position(setup):
            return

        self.logger.info(
            f"📈 Получен торговый сигнал: {setup.symbol} {setup.trend_direction} (уверенность: {setup.confidence:.1%})")

        # Преобразуем сетап в торговый сигнал
        signal = {
            'symbol': setup.symbol,
            'direction': 'long' if setup.trend_direction == 'uptrend' else 'short',
            'entry_price': setup.current_price,
            'confidence': setup.confidence
        }

        # Проверяем, нет ли уже открытой позиции по этому символу
        if signal['symbol'] in self.positions:
            existing_position = self.positions[signal['symbol']]
            if existing_position.status == PositionStatus.OPEN:
                self.logger.debug(f"⚠️ Позиция для {signal['symbol']} уже открыта")
                return

        # Открываем новую позицию
        await self.open_position(signal)

    def _should_open_position(self, setup):
        """Определяет, стоит ли открывать позицию на основе сетапа"""
        # Проверка минимальной уверенности
        if setup.confidence < self.min_confidence:
            self.logger.debug(f"❌ Сигнал {setup.symbol} отклонен: низкая уверенность ({setup.confidence:.1%})")
            return False

        # Проверка максимального количества открытых позиций
        open_positions = len(self.get_open_positions())
        if open_positions >= self.config.preset.risk.max_open_positions:
            self.logger.warning(f"📊 Достигнут лимит открытых позиций: {open_positions}")
            return False

        return True

    async def open_position(self, signal):
        """Открытие новой позиции"""
        try:
            # Проверка доступности капитала через Capital Manager
            required_capital = self.config.virtual_capital * 0.01  # 1% для теста
            if not self.capital_manager.can_open_position(signal['symbol'], required_capital):
                self.logger.warning(f"⏸️ Недостаточно капитала для {signal['symbol']}")
                return

            # Расчет параметров позиции
            position = self._calculate_position_params(signal)

            # Сохраняем позицию
            self.positions[position.symbol] = position

            # Отправляем событие об открытии позиции
            await self.event_bus.publish(Event(
                event_type=EventType.POSITION_OPENED,
                data={
                    'symbol': position.symbol,
                    'direction': position.direction,
                    'entry_price': position.entry_price,
                    'quantity': position.quantity,
                    'stop_loss': position.stop_loss,
                    'take_profit': position.take_profit,
                    'confidence': signal['confidence']
                },
                timestamp=datetime.now(),
                source='position_manager'
            ))

            self.logger.info(f"✅ Открыта позиция: {position.symbol} {position.direction} | "
                             f"Вход: {position.entry_price:.2f} | "
                             f"SL: {position.stop_loss:.2f} | "
                             f"TP: {position.take_profit:.2f}")

        except Exception as e:
            self.logger.error(f"❌ Ошибка при открытии позиции: {e}")

    def _calculate_position_params(self, signal):
        """Расчет параметров позиции на основе сигнала"""
        symbol = signal['symbol']
        direction = signal['direction']
        entry_price = signal['entry_price']
        confidence = signal['confidence']

        # Расчет размера позиции - ТЕПЕРЬ ПЕРЕДАЕМ СИМВОЛ
        quantity = self._calculate_position_size(symbol, entry_price, confidence)

        # Расчет стоп-лосса и тейк-профита
        stop_loss, take_profit = self._calculate_risk_levels(
            entry_price, direction, confidence
        )

        return Position(
            symbol=symbol,
            direction=direction,
            entry_price=entry_price,
            quantity=quantity,
            stop_loss=stop_loss,
            take_profit=take_profit,
            status=PositionStatus.OPEN,
            opened_at=datetime.now()
        )

    def _calculate_position_size(self, symbol: str, entry_price: float, confidence: float) -> float:
        """Расчет размера позиции через Capital Manager"""
        # Используем Capital Manager для расчета размера позиции
        quantity = self.capital_manager.calculate_position_size(
            symbol,  # Теперь передаем реальный символ
            entry_price,
            confidence
        )

        # Логируем расчет
        risk_amount = quantity * entry_price
        self.logger.debug(f"📏 Рассчитан размер позиции {symbol}: ${risk_amount:.2f} "
                          f"({risk_amount / self.config.virtual_capital * 100:.1f}% капитала)")

        return quantity

    def _calculate_risk_levels(self, entry_price, direction, confidence):
        """Расчет уровней стоп-лосса и тейк-профита"""
        # Базовые уровни риска
        base_stop_loss_percent = 0.02  # 2%
        base_take_profit_percent = 0.04  # 4%

        # Корректировка на основе уверенности
        # Чем выше уверенность, тем уже стоп-лосс и шире тейк-профит
        confidence_multiplier = confidence

        stop_loss_percent = base_stop_loss_percent * (2 - confidence_multiplier)
        take_profit_percent = base_take_profit_percent * confidence_multiplier

        if direction == "long":
            stop_loss = entry_price * (1 - stop_loss_percent)
            take_profit = entry_price * (1 + take_profit_percent)
        else:  # short
            stop_loss = entry_price * (1 + stop_loss_percent)
            take_profit = entry_price * (1 - take_profit_percent)

        return stop_loss, take_profit

    def get_open_positions(self):
        """Получить все открытые позиции"""
        return {symbol: pos for symbol, pos in self.positions.items()
                if pos.status == PositionStatus.OPEN}

    def get_position_stats(self):
        """Статистика по всем позициям"""
        total_positions = len(self.positions)
        open_positions = len(self.get_open_positions())
        closed_positions = total_positions - open_positions

        total_pnl = sum(pos.pnl or 0 for pos in self.positions.values())
        winning_trades = sum(1 for pos in self.positions.values()
                             if pos.pnl and pos.pnl > 0)

        win_rate = (winning_trades / closed_positions * 100) if closed_positions > 0 else 0

        return {
            'total_positions': total_positions,
            'open_positions': open_positions,
            'closed_positions': closed_positions,
            'total_pnl': total_pnl,
            'win_rate': win_rate
        }

    async def close_all_positions(self):
        """Закрыть все открытые позиции (для корректного завершения)"""
        open_positions = self.get_open_positions()
        if open_positions:
            self.logger.info(f"🔒 Закрытие {len(open_positions)} открытых позиций...")
            for symbol, position in open_positions.items():
                # Имитация закрытия по текущей цене
                await self._close_position(symbol, position.entry_price, "shutdown")

    async def _close_position(self, symbol, exit_price, reason):
        """Внутренний метод закрытия позиции"""
        position = self.positions[symbol]
        position.status = PositionStatus.CLOSED
        position.closed_at = datetime.now()
        position.exit_price = exit_price

        # Расчет PnL
        if position.direction == "long":
            position.pnl = (exit_price - position.entry_price) * position.quantity
        else:  # short
            position.pnl = (position.entry_price - exit_price) * position.quantity

        position.pnl_percent = (position.pnl / (position.entry_price * position.quantity)) * 100

        # Публикуем событие закрытия позиции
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
                'reason': reason
            },
            timestamp=datetime.now(),
            source='position_manager'
        ))

        self.logger.info(f"🔒 Закрыта позиция {symbol}: {reason} | "
                         f"PnL: {position.pnl:.2f} ({position.pnl_percent:.2f}%)")