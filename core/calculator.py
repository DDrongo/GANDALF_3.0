# core/calculator.py
"""
Калькулятор Fibonacci уровней и других технических расчетов
"""

from typing import Dict, List
import numpy as np


class FibonacciCalculator:
    """
    Калькулятор для расчета Fibonacci уровней
    """

    def calculate_retracement_levels(self, start: float, end: float,
                                   levels: List[float]) -> Dict[str, float]:
        """
        Расчет уровней отката Fibonacci
        """
        price_range = end - start
        fib_levels = {}

        for level in levels:
            retracement_price = end - (price_range * level)
            fib_levels[f'retracement_{level}'] = retracement_price

        # Добавляем ключевые уровни
        fib_levels['start'] = start
        fib_levels['end'] = end
        fib_levels['0.0'] = start
        fib_levels['1.0'] = end

        return fib_levels

    def calculate_extension_levels(self, start: float, end: float, retrace_to: float,
                                 levels: List[float]) -> Dict[str, float]:
        """
        Расчет уровней расширения Fibonacci
        """
        trend_range = end - start
        extension_levels = {}

        for level in levels:
            extension_price = retrace_to + (trend_range * level)
            extension_levels[f'extension_{level}'] = extension_price

        return extension_levels

    def calculate_retracement_depth(self, start: float, end: float, current_price: float) -> float:
        """
        Расчет глубины текущего отката (0-1)
        """
        if start == end:
            return 0.0

        if end > start:  # Восходящий тренд
            if current_price >= end:
                return 0.0
            elif current_price <= start:
                return 1.0
            else:
                return (end - current_price) / (end - start)
        else:  # Нисходящий тренд
            if current_price <= end:
                return 0.0
            elif current_price >= start:
                return 1.0
            else:
                return (current_price - end) / (start - end)

    def calculate_support_resistance(self, highs: List[float], lows: List[float],
                                   window: int = 10) -> Dict[str, List[float]]:
        """
        Расчет уровней поддержки и сопротивления
        """
        if len(highs) < window or len(lows) < window:
            return {'support': [], 'resistance': []}

        resistance = []
        support = []

        # Простой алгоритм нахождения локальных экстремумов
        for i in range(window, len(highs) - window):
            if highs[i] == max(highs[i-window:i+window+1]):
                resistance.append(highs[i])
            if lows[i] == min(lows[i-window:i+window+1]):
                support.append(lows[i])

        return {
            'support': sorted(list(set(support))),
            'resistance': sorted(list(set(resistance)))
        }