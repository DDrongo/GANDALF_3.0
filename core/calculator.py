from typing import Dict, List
import numpy as np
from utils.logger import get_module_logger

logger = get_module_logger(__name__)


class FibonacciCalculator:
    def __init__(self, config):
        # 🆕 СОХРАНЯЕМ КОНФИГ ДЛЯ ДОСТУПА КО ВСЕМ НАСТРОЙКАМ
        self.config = config
        self.logger = get_module_logger(__name__)

        self.logger.info(f"✅ FibonacciCalculator инициализирован с конфигом: "
                         f"ATR период={self.config.atr_period}, "
                         f"Fib уровни={self.config.fib_levels}")

    def calculate_retracement_levels(self, start: float, end: float,
                                     levels: List[float] = None) -> Dict[str, float]:
        """Расчет уровней Fibonacci Retracement С ИСПОЛЬЗОВАНИЕМ КОНФИГА"""
        # 🆕 ИСПОЛЬЗУЕМ FIB_LEVELS ИЗ КОНФИГА ЕСЛИ НЕ УКАЗАНЫ
        fib_levels = levels or self.config.fib_levels

        price_range = end - start
        fib_levels_dict = {}

        for level in fib_levels:
            retracement_price = end - (price_range * level)
            fib_levels_dict[f'retracement_{level}'] = retracement_price

        fib_levels_dict['start'] = start
        fib_levels_dict['end'] = end
        fib_levels_dict['0.0'] = start
        fib_levels_dict['1.0'] = end

        self.logger.debug(f"📐 Fibonacci Retracement: start=${start:.4f}, end=${end:.4f} -> {fib_levels_dict}")
        return fib_levels_dict

    def calculate_extension_levels(self, start: float, end: float, retrace_to: float,
                                   levels: List[float] = None) -> Dict[str, float]:
        """🎯 ИСПРАВЛЕННЫЙ РАСЧЕТ FIBONACCI EXTENSIONS ДЛЯ TP С ИСПОЛЬЗОВАНИЕМ КОНФИГА"""
        # 🆕 ИСПОЛЬЗУЕМ FIB_LEVELS ИЗ КОНФИГА ЕСЛИ НЕ УКАЗАНЫ
        extension_levels = levels or self.config.fib_levels

        trend_range = abs(end - start)
        extension_levels_dict = {}

        # Определяем направление тренда
        is_uptrend = end > start

        for level in extension_levels:
            if is_uptrend:
                # Для восходящего тренда: расширения ВВЕРХ от точки входа
                extension_price = retrace_to + (trend_range * level)
            else:
                # Для нисходящего тренда: расширения ВНИЗ от точки входа
                extension_price = retrace_to - (trend_range * level)

            extension_levels_dict[f'extension_{level}'] = extension_price

        self.logger.debug(f"📐 Fibonacci Extensions: start=${start:.4f}, end=${end:.4f}, "
                          f"retrace_to=${retrace_to:.4f}, direction={'UP' if is_uptrend else 'DOWN'} -> {extension_levels_dict}")

        return extension_levels_dict

    def calculate_volatility_atr(self, highs: List[float], lows: List[float],
                                 closes: List[float], period: int = None) -> float:
        """Расчет волатильности через ATR (Average True Range) С ИСПОЛЬЗОВАНИЕМ КОНФИГА"""
        # 🆕 ИСПОЛЬЗУЕМ ATR_PERIOD ИЗ КОНФИГА ЕСЛИ НЕ УКАЗАН
        atr_period = period or self.config.atr_period

        if len(highs) < atr_period or len(lows) < atr_period or len(closes) < atr_period:
            self.logger.warning(f"⚠️ Недостаточно данных для расчета ATR: "
                                f"highs={len(highs)}, lows={len(lows)}, closes={len(closes)} "
                                f"(требуется: {atr_period})")
            return 0.0

        true_ranges = []
        for i in range(1, min(len(highs), len(lows), len(closes))):
            high = highs[i]
            low = lows[i]
            prev_close = closes[i - 1]

            tr1 = high - low
            tr2 = abs(high - prev_close)
            tr3 = abs(low - prev_close)

            true_range = max(tr1, tr2, tr3)
            true_ranges.append(true_range)

        if len(true_ranges) < atr_period:
            self.logger.warning(f"⚠️ Недостаточно true ranges для ATR: {len(true_ranges)} < {atr_period}")
            return 0.0

        atr = sum(true_ranges[-atr_period:]) / atr_period
        current_price = closes[-1] if closes else 0

        atr_percent = (atr / current_price) * 100 if current_price > 0 else 0.0

        self.logger.debug(f"📊 Расчет ATR: период={atr_period}, ATR=${atr:.4f}, "
                          f"ATR%={atr_percent:.2f}%, на основе {len(true_ranges)} true ranges")

        return atr_percent

    def calculate_retracement_depth(self, start: float, end: float, current_price: float) -> float:
        """Расчет глубины отката"""
        if start == end:
            return 0.0

        if end > start:  # Uptrend
            if current_price >= end:
                return 0.0
            elif current_price <= start:
                return 1.0
            else:
                return (end - current_price) / (end - start)
        else:  # Downtrend
            if current_price <= end:
                return 0.0
            elif current_price >= start:
                return 1.0
            else:
                return (current_price - end) / (start - end)

    def calculate_support_resistance(self, highs: List[float], lows: List[float],
                                     window: int = 10) -> Dict[str, List[float]]:
        """Расчет уровней поддержки и сопротивления"""
        if len(highs) < window or len(lows) < window:
            return {'support': [], 'resistance': []}

        resistance = []
        support = []

        for i in range(window, len(highs) - window):
            if highs[i] == max(highs[i - window:i + window + 1]):
                resistance.append(highs[i])
            if lows[i] == min(lows[i - window:i + window + 1]):
                support.append(lows[i])

        result = {
            'support': sorted(list(set(support))),
            'resistance': sorted(list(set(resistance)))
        }

        self.logger.debug(f"📊 Уровни поддержки/сопротивления: "
                          f"support={len(result['support'])}, resistance={len(result['resistance'])}")

        return result

    def calculate_momentum_strength(self, prices: List[float], period: int = 10) -> float:
        """Расчет силы моментума"""
        if len(prices) < period:
            return 0.0

        current_price = prices[-1]
        past_price = prices[-period]

        momentum = ((current_price - past_price) / past_price) * 100

        self.logger.debug(f"📈 Сила моментума за {period} периодов: {momentum:.2f}%")

        return momentum

    def calculate_optimal_position_size(self, capital: float, entry_price: float,
                                        stop_loss: float, risk_percent: float = None) -> float:
        """🎯 РАСЧЕТ ОПТИМАЛЬНОГО РАЗМЕРА ПОЗИЦИИ С ИСПОЛЬЗОВАНИЕМ КОНФИГА"""
        try:
            # 🆕 ИСПОЛЬЗУЕМ RISK_PER_TRADE ИЗ КОНФИГА ЕСЛИ НЕ УКАЗАН
            risk_pct = risk_percent or self.config.risk_per_trade

            risk_amount = capital * (risk_pct / 100)

            # Расчет риска на единицу
            risk_per_unit = abs(entry_price - stop_loss)

            if risk_per_unit <= 0:
                self.logger.warning("⚠️ Нулевой или отрицательный риск на единицу")
                return 0.0

            position_size = risk_amount / risk_per_unit

            # Округление в зависимости от цены
            if entry_price < 0.01:
                position_size = round(position_size, 0)
            elif entry_price < 0.1:
                position_size = round(position_size, 1)
            elif entry_price < 1:
                position_size = round(position_size, 2)
            elif entry_price < 10:
                position_size = round(position_size, 3)
            else:
                position_size = round(position_size, 4)

            # Проверка минимального размера
            min_quantity = 0.001
            if position_size < min_quantity:
                self.logger.warning(f"⚠️ Размер позиции {position_size} меньше минимального {min_quantity}")
                position_size = min_quantity

            notional_value = position_size * entry_price

            self.logger.debug(f"💰 Расчет размера позиции: капитал=${capital:.2f}, "
                              f"риск={risk_pct}%, риск_единица=${risk_per_unit:.4f}, "
                              f"размер={position_size:.6f}, номинал=${notional_value:.2f}")

            return position_size

        except Exception as e:
            self.logger.error(f"❌ Ошибка расчета размера позиции: {e}")
            return 0.0

    def calculate_risk_reward_ratio(self, entry_price: float, stop_loss: float,
                                    take_profit: float, direction: str) -> float:
        """🎯 РАСЧЕТ СООТНОШЕНИЯ РИСК/ВОЗНАГРАЖДЕНИЕ"""
        try:
            if direction == "long":
                risk = entry_price - stop_loss
                reward = take_profit - entry_price
            else:
                risk = stop_loss - entry_price
                reward = entry_price - take_profit

            if risk <= 0:
                self.logger.warning("⚠️ Нулевой или отрицательный риск")
                return 0.0

            rr_ratio = reward / risk

            self.logger.debug(f"⚖️ Соотношение риск/вознаграждение: риск=${risk:.4f}, "
                              f"вознаграждение=${reward:.4f}, соотношение={rr_ratio:.2f}")

            return rr_ratio

        except Exception as e:
            self.logger.error(f"❌ Ошибка расчета соотношения риск/вознаграждение: {e}")
            return 0.0