from typing import Dict, List, Optional, Any
from datetime import datetime
from dataclasses import dataclass
from core.event_bus import Event, EventType, event_bus
from utils.logger import get_module_logger

logger = get_module_logger(__name__)


@dataclass
class DailyStats:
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
    def __init__(self, config):
        # 🆕 СОХРАНЯЕМ КОНФИГ ДЛЯ ДОСТУПА КО ВСЕМ НАСТРОЙКАМ
        self.config = config
        self.logger = get_module_logger(__name__)

        # 🆕 ИСПОЛЬЗУЕМ VIRTUAL_CAPITAL ИЗ КОНФИГА
        self.total_capital = config.virtual_capital
        self.available_capital = config.virtual_capital
        self.allocated_capital = 0.0
        self.reserved_capital = 0.0  # 🆕 Капитал зарезервированный на сигналы
        self.realized_pnl = 0.0
        self.unrealized_pnl = 0.0

        self.daily_stats: Dict[str, DailyStats] = {}
        self.trade_history: List[Dict] = []

        event_bus.subscribe(EventType.POSITION_OPENED, self.on_position_opened)
        event_bus.subscribe(EventType.POSITION_CLOSED, self.on_position_closed)

        self.logger.info(f"✅ CapitalManager инициализирован с капиталом: ${self.total_capital:,.2f}, "
                         f"риск на сделку: {self.config.risk_per_trade}%")

    async def on_position_opened(self, event: Event) -> None:
        """Обработка события открытия позиции"""
        try:
            data = event.data
            symbol = data['symbol']
            allocated = data['quantity'] * data['entry_price']
            entry_capital = data.get('entry_capital', allocated)

            # 🆕 ЛОГИКА ДЛЯ LIMIT ОРДЕРОВ:
            # Капитал уже зарезервирован, просто перемещаем из reserved в allocated
            if entry_capital <= self.reserved_capital:
                self.reserved_capital -= entry_capital
                self.allocated_capital += allocated
                self.logger.info(f"💰 Активирован зарезервированный капитал для {symbol}: ${entry_capital:.2f}")
            else:
                # Резервный вариант (для обратной совместимости)
                self.allocated_capital += allocated
                self.available_capital -= allocated

            self.logger.info(f"📊 Капитал: Доступно ${self.available_capital:.2f}, "
                             f"Выделено ${self.allocated_capital:.2f}, "
                             f"Зарезервировано ${self.reserved_capital:.2f}")

        except Exception as e:
            self.logger.error(f"❌ Ошибка обработки открытия позиции: {e}")

    async def on_position_closed(self, event: Event) -> None:
        """Обработка события закрытия позиции"""
        try:
            data = event.data
            symbol = data['symbol']
            pnl = data['pnl']
            allocated = data['quantity'] * data['entry_price']
            entry_capital = data.get('entry_capital', allocated)

            self.allocated_capital -= allocated
            self.available_capital += allocated + pnl
            self.realized_pnl += pnl
            self.total_capital += pnl

            self.logger.info(f"💰 Возвращен капитал для {symbol}: ${allocated:.2f}")
            self.logger.info(f"📈 Зафиксирован PnL: ${pnl:+.2f}")
            self.logger.info(f"📊 Капитал: Доступно ${self.available_capital:.2f}, "
                             f"Выделено ${self.allocated_capital:.2f}, "
                             f"Всего: ${self.total_capital:.2f}")

        except Exception as e:
            self.logger.error(f"❌ Ошибка обработки закрытия позиции: {e}")

    def can_open_signal(self, total_signal_capital: float) -> bool:
        """🎯 Проверка возможности выделить капитал на ВЕСЬ сигнал С ИСПОЛЬЗОВАНИЕМ КОНФИГА"""
        if self.available_capital < total_signal_capital:
            self.logger.warning(f"❌ Недостаточно капитала для сигнала. "
                                f"Нужно: ${total_signal_capital:.2f}, Доступно: ${self.available_capital:.2f}")
            return False

        # 🆕 ИСПОЛЬЗУЕМ MAX_PORTFOLIO_RISK ИЗ КОНФИГА (через risk_per_trade)
        portfolio_risk = (self.allocated_capital + self.reserved_capital) / self.total_capital
        max_risk = 0.8  # 🆕 МОЖНО ДОБАВИТЬ В КОНФИГ ЕСЛИ НУЖНО

        if portfolio_risk > max_risk:
            self.logger.warning(f"⚠️ Достигнут лимит риска портфеля: {portfolio_risk:.1%}")
            return False

        return True

    def reserve_signal_capital(self, total_signal_capital: float):
        """🎯 Резервируем капитал на ВЕСЬ сигнал"""
        self.available_capital -= total_signal_capital
        self.reserved_capital += total_signal_capital

        self.logger.info(f"💰 ЗАРЕЗЕРВИРОВАН КАПИТАЛ: ${total_signal_capital:.2f} на сигнал")
        self.logger.info(f"📊 Статус: Доступно ${self.available_capital:.2f}, "
                         f"Зарезервировано ${self.reserved_capital:.2f}")

    def release_entry_capital(self, entry_capital: float):
        """🎯 Освобождаем капитал при активации входа"""
        if entry_capital <= self.reserved_capital:
            self.reserved_capital -= entry_capital
            self.logger.info(f"💰 ОСВОБОЖДЕН РЕЗЕРВ: ${entry_capital:.2f} (активирован вход)")
            self.logger.info(f"📊 Статус: Зарезервировано ${self.reserved_capital:.2f}")
        else:
            self.logger.warning(f"⚠️ Попытка освободить больше чем зарезервировано: "
                                f"${entry_capital:.2f} > ${self.reserved_capital:.2f}")

    def can_open_position(self, symbol: str, required_capital: float) -> bool:
        """Совместимость со старой логикой"""
        if self.available_capital < required_capital:
            self.logger.warning(f"❌ Недостаточно капитала для {symbol}. "
                                f"Нужно: ${required_capital:.2f}, Доступно: ${self.available_capital:.2f}")
            return False

        portfolio_risk = (self.allocated_capital + self.reserved_capital) / self.total_capital
        max_risk = 0.8

        if portfolio_risk > max_risk:
            self.logger.warning(f"⚠️ Достигнут лимит риска портфеля: {portfolio_risk:.1%}")
            return False

        return True

    def calculate_position_size(self, symbol: str, entry_price: float, confidence: float) -> float:
        """Расчет размера позиции для одного входа С ИСПОЛЬЗОВАНИЕМ КОНФИГА"""
        # 🆕 ИСПОЛЬЗУЕМ RISK_PER_TRADE ИЗ КОНФИГА
        base_risk_amount = self.total_capital * (self.config.risk_per_trade / 100)
        confidence_multiplier = min(confidence / 0.7, 1.5)
        risk_amount = base_risk_amount * confidence_multiplier
        quantity = risk_amount / entry_price

        self.logger.debug(f"📏 Расчет позиции {symbol}: цена ${entry_price:.2f}, "
                          f"уверенность {confidence:.1%}, размер {quantity:.6f}")
        return quantity

    def calculate_signal_capital(self) -> float:
        """🎯 Расчет общего капитала на сигнал С ИСПОЛЬЗОВАНИЕМ КОНФИГА"""
        # 🆕 ИСПОЛЬЗУЕМ RISK_PER_TRADE ИЗ КОНФИГА
        return self.total_capital * (self.config.risk_per_trade / 100)

    def calculate_entry_capitals(self, total_signal_capital: float) -> List[float]:
        """🎯 Расчет распределения капитала по входам С ИСПОЛЬЗОВАНИЕМ КОНФИГА"""
        # 🆕 ИСПОЛЬЗУЕМ ENTRY_CAPITAL_DISTRIBUTION ИЗ КОНФИГА
        return [total_signal_capital * dist for dist in self.config.entry_capital_distribution]

    def get_capital_stats(self) -> Dict[str, float]:
        """Получение статистики капитала"""
        portfolio_risk_ratio = (
            (self.allocated_capital + self.reserved_capital) / self.total_capital
            if self.total_capital > 0 else 0
        )

        return {
            'total_capital': self.total_capital,
            'available_capital': self.available_capital,
            'allocated_capital': self.allocated_capital,
            'reserved_capital': self.reserved_capital,
            'realized_pnl': self.realized_pnl,
            'unrealized_pnl': self.unrealized_pnl,
            'portfolio_risk_ratio': portfolio_risk_ratio
        }

    def get_risk_metrics(self) -> Dict[str, float]:
        """Получение метрик риска С ИСПОЛЬЗОВАНИЕМ КОНФИГА"""
        current_portfolio_risk = (self.allocated_capital + self.reserved_capital) / self.total_capital
        available_risk_capacity = 0.8 - current_portfolio_risk

        return {
            'max_position_risk': self.config.risk_per_trade / 100,  # 🆕 ИЗ КОНФИГА
            'max_portfolio_risk': 0.8,
            'current_portfolio_risk': current_portfolio_risk,
            'available_risk_capacity': available_risk_capacity,
            'signal_capital': self.calculate_signal_capital()
        }

    def get_signal_capital_info(self) -> Dict[str, Any]:
        """🎯 Информация о капитале для сигналов С ИСПОЛЬЗОВАНИЕМ КОНФИГА"""
        total_signal_capital = self.calculate_signal_capital()
        entry_capitals = self.calculate_entry_capitals(total_signal_capital)

        return {
            'total_signal_capital': total_signal_capital,
            'entry_capitals': entry_capitals,
            'capital_distribution': self.config.entry_capital_distribution,  # 🆕 ИЗ КОНФИГА
            'fib_levels': self.config.fib_levels,  # 🆕 ИЗ КОНФИГА
            'max_entries': self.config.max_entries_per_signal  # 🆕 ИЗ КОНФИГА
        }

    def update_daily_stats(self, date: str = None):
        """Обновление дневной статистики"""
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")

        if date not in self.daily_stats:
            self.daily_stats[date] = DailyStats(
                date=date,
                starting_balance=self.total_capital - self.realized_pnl,
                ending_balance=self.total_capital,
                total_pnl=self.realized_pnl,
                trades_count=0,
                winning_trades=0,
                losing_trades=0,
                max_drawdown=0.0
            )

    def add_trade_to_history(self, trade_data: Dict):
        """Добавление сделки в историю"""
        self.trade_history.append(trade_data)

        # Обновляем дневную статистику
        self.update_daily_stats()

        current_stats = self.daily_stats[datetime.now().strftime("%Y-%m-%d")]
        current_stats.trades_count += 1

        pnl = trade_data.get('pnl', 0)
        if pnl > 0:
            current_stats.winning_trades += 1
        elif pnl < 0:
            current_stats.losing_trades += 1

        current_stats.ending_balance = self.total_capital
        current_stats.total_pnl = self.realized_pnl

    def get_performance_metrics(self) -> Dict[str, Any]:
        """Получение метрик производительности"""
        total_trades = len(self.trade_history)
        winning_trades = len([t for t in self.trade_history if t.get('pnl', 0) > 0])
        losing_trades = len([t for t in self.trade_history if t.get('pnl', 0) < 0])

        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0

        # Расчет максимальной просадки
        max_drawdown = 0.0
        peak = self.total_capital
        for trade in self.trade_history:
            current_value = trade.get('balance_after', self.total_capital)
            if current_value > peak:
                peak = current_value
            drawdown = (peak - current_value) / peak * 100
            max_drawdown = max(max_drawdown, drawdown)

        return {
            'total_trades': total_trades,
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'win_rate': win_rate,
            'total_pnl': self.realized_pnl,
            'total_return_pct': (
                        self.realized_pnl / self.config.virtual_capital * 100) if self.config.virtual_capital > 0 else 0,
            'max_drawdown_pct': max_drawdown,
            'sharpe_ratio': self._calculate_sharpe_ratio(),
            'avg_trade_pnl': self.realized_pnl / total_trades if total_trades > 0 else 0
        }

    def _calculate_sharpe_ratio(self) -> float:
        """Расчет коэффициента Шарпа"""
        if len(self.trade_history) < 2:
            return 0.0

        try:
            returns = []
            for i in range(1, len(self.trade_history)):
                prev_balance = self.trade_history[i - 1].get('balance_after', self.config.virtual_capital)
                curr_balance = self.trade_history[i].get('balance_after', self.config.virtual_capital)

                if prev_balance > 0:
                    returns.append((curr_balance - prev_balance) / prev_balance)

            if len(returns) < 2:
                return 0.0

            avg_return = sum(returns) / len(returns)
            std_return = (sum((r - avg_return) ** 2 for r in returns) / len(returns)) ** 0.5

            # Безрисковая ставка 0% для упрощения
            risk_free_rate = 0.0

            return (avg_return - risk_free_rate) / std_return if std_return > 0 else 0.0

        except Exception as e:
            self.logger.error(f"❌ Ошибка расчета Sharpe ratio: {e}")
            return 0.0

    def reset_capital(self, new_capital: float = None):
        """Сброс капитала (для тестирования)"""
        if new_capital is None:
            new_capital = self.config.virtual_capital  # 🆕 ИСПОЛЬЗУЕМ КОНФИГ

        self.total_capital = new_capital
        self.available_capital = new_capital
        self.allocated_capital = 0.0
        self.reserved_capital = 0.0
        self.realized_pnl = 0.0
        self.unrealized_pnl = 0.0

        self.trade_history.clear()
        self.daily_stats.clear()

        self.logger.info(f"🔄 Капитал сброшен: ${new_capital:,.2f}")

    def get_detailed_report(self) -> Dict[str, Any]:
        """Детальный отчет о капитале и производительности"""
        capital_stats = self.get_capital_stats()
        risk_metrics = self.get_risk_metrics()
        performance_metrics = self.get_performance_metrics()
        signal_info = self.get_signal_capital_info()

        return {
            'timestamp': datetime.now().isoformat(),
            'capital_management': capital_stats,
            'risk_management': risk_metrics,
            'performance': performance_metrics,
            'signal_capital_info': signal_info,
            'config_used': {
                'virtual_capital': self.config.virtual_capital,
                'risk_per_trade': self.config.risk_per_trade,
                'max_open_positions': self.config.max_open_positions,
                'entry_capital_distribution': self.config.entry_capital_distribution
            }
        }

    def __str__(self) -> str:
        """Строковое представление состояния капитала"""
        stats = self.get_capital_stats()
        return (f"CapitalManager: "
                f"Total=${stats['total_capital']:,.2f}, "
                f"Available=${stats['available_capital']:,.2f}, "
                f"Allocated=${stats['allocated_capital']:,.2f}, "
                f"Reserved=${stats['reserved_capital']:,.2f}, "
                f"PnL=${stats['realized_pnl']:+,.2f}")