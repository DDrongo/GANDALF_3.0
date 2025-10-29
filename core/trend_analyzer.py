# core/trend_analyzer.py
"""
Анализатор трендов для определения силы и направления тренда
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional
from dataclasses import dataclass


@dataclass
class SwingPoint:
    """Точка экстремума (хай или лоу)"""
    index: int
    price: float
    type: str  # 'high' or 'low'


class TrendAnalyzer:
    """
    Анализатор трендов по принципу Higher Highs / Lower Lows
    """

    def __init__(self, min_swing_points: int = 3):
        self.min_swing_points = min_swing_points

    def analyze_trend(self, klines: List[Dict]) -> Dict:
        """
        Полный анализ тренда на основе исторических данных
        """
        if len(klines) < 10:
            return {'direction': 'sideways', 'strength': 0.0}

        df = self._klines_to_dataframe(klines)
        
        # Находим точки экстремумов
        swing_points = self._find_swing_points(df)
        
        if len(swing_points) < self.min_swing_points:
            return {'direction': 'sideways', 'strength': 0.0}

        # Определяем направление тренда
        direction, strength = self._determine_trend_direction(swing_points)
        
        # Анализ объема
        volume_ratio = self._analyze_volume(df, direction)
        
        # Расчет движения цены
        price_movement = self._calculate_price_movement(df)

        return {
            'direction': direction,
            'strength': strength,
            'swing_high': max([p.price for p in swing_points if p.type == 'high']),
            'swing_low': min([p.price for p in swing_points if p.type == 'low']),
            'volume_ratio': volume_ratio,
            'price_movement_pct': price_movement,
            'swing_points_count': len(swing_points),
            'structure_quality': self._assess_structure_quality(swing_points)
        }

    def _klines_to_dataframe(self, klines: List[Dict]) -> pd.DataFrame:
        """Конвертация klines в DataFrame"""
        df = pd.DataFrame(klines)
        df['high'] = pd.to_numeric(df['high'])
        df['low'] = pd.to_numeric(df['low'])
        df['close'] = pd.to_numeric(df['close'])
        df['volume'] = pd.to_numeric(df['volume'])
        return df

    def _find_swing_points(self, df: pd.DataFrame, window: int = 3) -> List[SwingPoint]:
        """
        Нахождение точек экстремумов с использованием скользящего окна
        """
        swing_points = []

        for i in range(window, len(df) - window):
            # Проверяем на максимум
            if all(df['high'].iloc[i] > df['high'].iloc[i-j] for j in range(1, window+1)) and \
               all(df['high'].iloc[i] > df['high'].iloc[i+j] for j in range(1, window+1)):
                swing_points.append(SwingPoint(i, df['high'].iloc[i], 'high'))

            # Проверяем на минимум
            if all(df['low'].iloc[i] < df['low'].iloc[i-j] for j in range(1, window+1)) and \
               all(df['low'].iloc[i] < df['low'].iloc[i+j] for j in range(1, window+1)):
                swing_points.append(SwingPoint(i, df['low'].iloc[i], 'low'))

        # Сортируем по индексу
        swing_points.sort(key=lambda x: x.index)
        return swing_points

    def _determine_trend_direction(self, swing_points: List[SwingPoint]) -> tuple:
        """
        Определение направления и силы тренда
        """
        if len(swing_points) < 2:
            return 'sideways', 0.0

        highs = [p for p in swing_points if p.type == 'high']
        lows = [p for p in swing_points if p.type == 'low']

        if len(highs) < 2 or len(lows) < 2:
            return 'sideways', 0.0

        # Проверяем восходящий тренд (HH + HL)
        uptrend_highs = all(highs[i].price > highs[i-1].price for i in range(1, len(highs)))
        uptrend_lows = all(lows[i].price > lows[i-1].price for i in range(1, len(lows)))
        
        # Проверяем нисходящий тренд (LH + LL)
        downtrend_highs = all(highs[i].price < highs[i-1].price for i in range(1, len(highs)))
        downtrend_lows = all(lows[i].price < lows[i-1].price for i in range(1, len(lows)))

        if uptrend_highs and uptrend_lows:
            strength = self._calculate_trend_strength(swing_points, 'uptrend')
            return 'uptrend', strength
        elif downtrend_highs and downtrend_lows:
            strength = self._calculate_trend_strength(swing_points, 'downtrend')
            return 'downtrend', strength
        else:
            return 'sideways', 0.0

    def _calculate_trend_strength(self, swing_points: List[SwingPoint], direction: str) -> float:
        """Расчет силы тренда"""
        if direction == 'uptrend':
            highs = [p.price for p in swing_points if p.type == 'high']
            if len(highs) < 2:
                return 0.0
            slope = (highs[-1] - highs[0]) / len(highs)
            return min(abs(slope) * 100, 1.0)  # Нормализуем до 0-1
        else:
            lows = [p.price for p in swing_points if p.type == 'low']
            if len(lows) < 2:
                return 0.0
            slope = (lows[-1] - lows[0]) / len(lows)
            return min(abs(slope) * 100, 1.0)

    def _analyze_volume(self, df: pd.DataFrame, direction: str) -> float:
        """Анализ объема"""
        if len(df) < 20:
            return 1.0

        avg_volume = df['volume'].rolling(window=20).mean().iloc[-1]
        current_volume = df['volume'].iloc[-1]
        
        return current_volume / avg_volume if avg_volume > 0 else 1.0

    def _calculate_price_movement(self, df: pd.DataFrame, period: int = 20) -> float:
        """Расчет движения цены за период"""
        if len(df) < period:
            return 0.0
        
        start_price = df['close'].iloc[-period]
        end_price = df['close'].iloc[-1]
        
        return ((end_price - start_price) / start_price) * 100

    def _assess_structure_quality(self, swing_points: List[SwingPoint]) -> float:
        """Оценка качества структуры тренда"""
        if len(swing_points) < 4:
            return 0.5
        
        # Простая оценка: чем больше точек, тем лучше структура
        return min(len(swing_points) / 10.0, 1.0)