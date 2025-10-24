import logging
import numpy as np
from typing import Dict, List, Tuple
from core.component import Component
from config.settings import Settings

logger = logging.getLogger('gandalf.calculator')

class FibonacciCalculator(Component):  # 🔥 ДОБАВЬ наследование от Component
    """Калькулятор Fibonacci уровней"""

    def __init__(self):
        super().__init__('calculator', True)  # 🔥 ВЫЗОВИ конструктор родителя
        self.retracement_levels = Settings.FIBONACCI['entry_levels']
        self.extension_levels = Settings.FIBONACCI['tp_levels']

    async def _initialize(self) -> bool:  # 🔥 ДОБАВЬ метод инициализации
        """Инициализация калькулятора"""
        self.logger.info("📊 FibonacciCalculator инициализирован")
        return True

    async def _start(self) -> None:  # 🔥 ДОБАВЬ метод запуска
        """Запуск калькулятора"""
        self.logger.info("📊 FibonacciCalculator запущен")

    async def _stop(self) -> None:  # 🔥 ДОБАВЬ метод остановки
        """Остановка калькулятора"""
        self.logger.info("📊 FibonacciCalculator остановлен")

    def calculate_levels(self, swing_low: float, swing_high: float, direction: str) -> Dict:
        """Расчет Fibonacci уровней для сигнала"""
        try:
            price_range = swing_high - swing_low

            if direction == "BUY":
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
            logger.error(f"❌ Ошибка расчета Fibonacci: {e}")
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
        """Поиск экстремумов для Fibonacci анализа"""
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
            logger.error(f"❌ Ошибка поиска экстремумов: {e}")
            return 0.0, 0.0

    def validate_signal(self, signal_data: Dict) -> bool:
        """Валидация Fibonacci сигнала"""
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

            if direction == "BUY":
                if not all(price < current_price for price in entry_prices):
                    return False
            else:  # SELL
                if not all(price > current_price for price in entry_prices):
                    return False

            return True

        except Exception as e:
            logger.error(f"❌ Ошибка валидации сигнала: {e}")
            return False