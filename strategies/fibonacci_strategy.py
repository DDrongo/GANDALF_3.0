import logging
from typing import Dict, List
from config.settings import Settings

logger = logging.getLogger('gandalf.strategy')

class FibonacciStrategy:
    """Fibonacci торговая стратегия"""

    def __init__(self):
        self.name = "Fibonacci Retracement"
        self.description = "Стратегия на основе Fibonacci уровней"

    def analyze_market_structure(self, prices: List[float]) -> Dict:
        """Анализ рыночной структуры"""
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
            logger.error(f"❌ Ошибка анализа структуры рынка: {e}")
            return {'trend': 'NEUTRAL', 'strength': 0}

    def validate_setup(self, symbol: str, current_price: float, fib_levels: Dict, market_structure: Dict) -> bool:
        """Валидация Fibonacci setup'а"""
        try:
            # Проверяем минимальное движение
            if fib_levels['movement_percent'] < Settings.FIBONACCI['min_swing_percent']:
                return False

            # Проверяем силу тренда
            if market_structure['strength'] < 2.0:  # Минимум 2% разницы между MA
                return False

            # Проверяем логику цен для направления
            direction = fib_levels.get('direction', 'BUY')
            if direction == "BUY":
                # Для BUY тренд должен быть BULLISH
                if market_structure['trend'] != 'BULLISH':
                    return False
            else:
                # Для SELL тренд должен быть BEARISH
                if market_structure['trend'] != 'BEARISH':
                    return False

            return True

        except Exception as e:
            logger.error(f"❌ Ошибка валидации setup'а: {e}")
            return False
