import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
from utils.logger import get_module_logger

logger = get_module_logger(__name__)


@dataclass
class SwingPoint:
    index: int
    price: float
    type: str


class TrendAnalyzer:
    def __init__(self, config):
        # 🆕 СОХРАНЯЕМ КОНФИГ ДЛЯ ДОСТУПА КО ВСЕМ НАСТРОЙКАМ
        self.config = config
        # 🆕 ИСПОЛЬЗУЕМ MIN_SWING_POINTS ИЗ КОНФИГА
        self.min_swing_points = config.quality_min_swing_points
        self.logger = get_module_logger(__name__)

        self.logger.info(f"✅ TrendAnalyzer инициализирован с конфигом: "
                         f"min_swing_points={self.min_swing_points}, "
                         f"swing_window={self.config.swing_point_window}")

    def analyze_trend(self, klines: List[Dict]) -> Dict:
        """🎯 ОСНОВНОЙ МЕТОД АНАЛИЗА ТРЕНДА С ВРЕМЕННЫМИ МЕТКАМИ И ИСПОЛЬЗОВАНИЕМ КОНФИГА"""
        if len(klines) < 20:
            return self._get_default_result()

        try:
            df = self._klines_to_dataframe(klines)
            if df.empty:
                return self._get_default_result()

            # 🆕 ИСПОЛЬЗУЕМ SWING_POINT_WINDOW ИЗ КОНФИГА
            swing_points = self._find_swing_points(df, self.config.swing_point_window)

            if len(swing_points) < self.min_swing_points:
                self.logger.debug(f"⚠️ Недостаточно swing points: {len(swing_points)} < {self.min_swing_points}")
                return self._get_default_result()

            # 🆕 ВЫБОР КЛЮЧЕВЫХ ТОЧЕК С ВРЕМЕННЫМИ МЕТКАМИ
            key_swing_high, key_swing_low, key_swing_high_time, key_swing_low_time = self._select_key_swing_points(
                swing_points, df)

            direction, strength, confidence = self._determine_trend_direction(swing_points)
            volume_ratio = self._analyze_volume(df, direction)
            price_movement = self._calculate_price_movement(df)

            swing_high = max([p.price for p in swing_points if p.type == 'high'], default=df['high'].max())
            swing_low = min([p.price for p in swing_points if p.type == 'low'], default=df['low'].min())

            # 🆕 РАСЧЕТ КАЧЕСТВА СТРУКТУРЫ С ИСПОЛЬЗОВАНИЕМ КОНФИГА
            structure_quality = self._assess_structure_quality(swing_points)

            result = {
                'direction': direction,
                'strength': strength,
                'confidence': confidence,
                'swing_high': swing_high,
                'swing_low': swing_low,
                'key_swing_high': key_swing_high,
                'key_swing_low': key_swing_low,
                'key_swing_high_time': key_swing_high_time,  # 🆕 ВРЕМЕННАЯ МЕТКА
                'key_swing_low_time': key_swing_low_time,  # 🆕 ВРЕМЕННАЯ МЕТКА
                'volume_ratio': volume_ratio,
                'price_movement_pct': price_movement,
                'swing_points_count': len(swing_points),
                'structure_quality': structure_quality,
                'current_price': df['close'].iloc[-1]
            }

            self.logger.debug(f"📊 Trend Analysis: {direction} с временными метками ключевых точек, "
                              f"сила: {strength:.2f}, уверенность: {confidence:.2f}")

            return result

        except Exception as e:
            self.logger.error(f"❌ Ошибка анализа тренда: {e}")
            return self._get_default_result()

    def _get_default_result(self) -> Dict:
        """Результат по умолчанию при ошибках"""
        return {
            'direction': 'sideways',
            'strength': 0.0,
            'confidence': 0.0,
            'swing_high': 0.0,
            'swing_low': 0.0,
            'key_swing_high': 0.0,
            'key_swing_low': 0.0,
            'key_swing_high_time': None,  # 🆕
            'key_swing_low_time': None,  # 🆕
            'volume_ratio': 0.0,
            'price_movement_pct': 0.0,
            'swing_points_count': 0,
            'structure_quality': 0.0,
            'current_price': 0.0
        }

    def _klines_to_dataframe(self, klines: List) -> pd.DataFrame:
        """Конвертация klines в DataFrame для анализа"""
        try:
            if isinstance(klines[0], list) and len(klines[0]) >= 7:
                df = pd.DataFrame(klines, columns=[
                    'timestamp', 'open', 'high', 'low', 'close', 'volume', 'time'
                ])
            else:
                self.logger.error(f"❌ Неизвестный формат klines: {type(klines[0])}")
                return pd.DataFrame()

            numeric_columns = ['open', 'high', 'low', 'close', 'volume']
            for col in numeric_columns:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')

            if 'close' in df.columns:
                df = df.dropna(subset=['close'])

            if 'timestamp' in df.columns:
                df = df.sort_values('timestamp')

            return df

        except Exception as e:
            self.logger.error(f"❌ Ошибка конвертации klines: {e}")
            return pd.DataFrame()

    def _find_swing_points(self, df: pd.DataFrame, window: int = None) -> List[SwingPoint]:
        """Поиск ключевых точек разворота (swing points) С ИСПОЛЬЗОВАНИЕМ КОНФИГА"""
        # 🆕 ИСПОЛЬЗУЕМ WINDOW ИЗ КОНФИГА ЕСЛИ НЕ УКАЗАН
        swing_window = window or self.config.swing_point_window
        swing_points = []

        for i in range(swing_window, len(df) - swing_window):
            current_high = df['high'].iloc[i]
            current_low = df['low'].iloc[i]

            # Проверка на локальный максимум
            is_high = True
            for j in range(1, swing_window + 1):
                if current_high <= df['high'].iloc[i - j] or current_high <= df['high'].iloc[i + j]:
                    is_high = False
                    break
            if is_high:
                swing_points.append(SwingPoint(i, current_high, 'high'))

            # Проверка на локальный минимум
            is_low = True
            for j in range(1, swing_window + 1):
                if current_low >= df['low'].iloc[i - j] or current_low >= df['low'].iloc[i + j]:
                    is_low = False
                    break
            if is_low:
                swing_points.append(SwingPoint(i, current_low, 'low'))

        swing_points.sort(key=lambda x: x.index)

        self.logger.debug(
            f"📊 Найдено swing points: {len(swing_points)} (highs: {len([p for p in swing_points if p.type == 'high'])}, "
            f"lows: {len([p for p in swing_points if p.type == 'low'])})")

        return swing_points

    def _select_key_swing_points(self, swing_points: List[SwingPoint], df: pd.DataFrame) -> Tuple[
        float, float, datetime, datetime]:
        """🎯 ВЫБОР КЛЮЧЕВЫХ ТОЧЕК С ВРЕМЕННЫМИ МЕТКАМИ"""

        highs = [p for p in swing_points if p.type == 'high']
        lows = [p for p in swing_points if p.type == 'low']

        if not highs or not lows:
            return 0.0, 0.0, None, None

        # Находим значимые точки
        significant_high = self._find_significant_high(highs)
        significant_low = self._find_significant_low(lows)

        # Находим время для ключевых точек
        high_time = self._get_swing_point_time(significant_high, highs, df)
        low_time = self._get_swing_point_time(significant_low, lows, df)

        return significant_high, significant_low, high_time, low_time

    def _find_significant_high(self, highs: List[SwingPoint]) -> float:
        """Находим значимый максимум (игнорируя шумовые выбросы)"""
        if len(highs) < 3:
            return max([h.price for h in highs]) if highs else 0.0

        # Сортируем по цене (по убыванию)
        sorted_highs = sorted(highs, key=lambda x: x.price, reverse=True)

        # Учитываем не только цену, но и структурную значимость
        for high in sorted_highs[:3]:  # Рассматриваем топ-3 по цене
            if self._is_structural_high(high, highs):
                return high.price

        # Fallback: возвращаем самый высокий максимум
        return sorted_highs[0].price

    def _find_significant_low(self, lows: List[SwingPoint]) -> float:
        """Находим значимый минимум (игнорируя шумовые выбросы)"""
        if len(lows) < 3:
            return min([l.price for l in lows]) if lows else 0.0

        # Сортируем по цене (по возрастанию)
        sorted_lows = sorted(lows, key=lambda x: x.price)

        # Учитываем не только цену, но и структурную значимость
        for low in sorted_lows[:3]:  # Рассматриваем топ-3 по минимумам
            if self._is_structural_low(low, lows):
                return low.price

        # Fallback: возвращаем самый низкий минимум
        return sorted_lows[0].price

    def _is_structural_high(self, high: SwingPoint, all_highs: List[SwingPoint]) -> bool:
        """Проверяем, является ли максимум структурно значимым"""
        # Фильтруем максимумы в окрестности текущего
        nearby_highs = [h for h in all_highs if abs(h.index - high.index) <= 10]

        if len(nearby_highs) < 2:
            return True  # Если это единственный максимум в области

        # Проверяем, что это действительно значимый максимум
        return high.price >= max([h.price for h in nearby_highs])

    def _is_structural_low(self, low: SwingPoint, all_lows: List[SwingPoint]) -> bool:
        """Проверяем, является ли минимум структурно значимым"""
        # Фильтруем минимумы в окрестности текущего
        nearby_lows = [l for l in all_lows if abs(l.index - low.index) <= 10]

        if len(nearby_lows) < 2:
            return True  # Если это единственный минимум в области

        # Проверяем, что это действительно значимый минимум
        return low.price <= min([l.price for l in nearby_lows])

    def _get_swing_point_time(self, price: float, swing_points: List[SwingPoint], df: pd.DataFrame) -> Optional[
        datetime]:
        """Получение времени для swing point из данных свечей"""
        for sp in swing_points:
            if abs(sp.price - price) < 0.0001:  # Сравнение с допуском
                if sp.index < len(df):
                    try:
                        # Получаем timestamp из DataFrame
                        timestamp = df.iloc[sp.index]['timestamp']
                        if isinstance(timestamp, (int, float)):
                            # Конвертация из миллисекунд в datetime
                            return datetime.fromtimestamp(timestamp / 1000)
                        elif isinstance(timestamp, str):
                            # Парсинг строки datetime
                            return datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                    except Exception as e:
                        self.logger.debug(f"⚠️ Ошибка парсинга времени swing point: {e}")

        # Fallback - используем текущее время
        return datetime.now()

    def _determine_trend_direction(self, swing_points: List[SwingPoint]) -> Tuple[str, float, float]:
        """Определение направления тренда на основе swing points"""
        if len(swing_points) < 3:
            return 'sideways', 0.0, 0.0

        highs = [p for p in swing_points if p.type == 'high']
        lows = [p for p in swing_points if p.type == 'low']

        if len(highs) < 2 or len(lows) < 2:
            return 'sideways', 0.0, 0.0

        uptrend_score = 0
        downtrend_score = 0

        # Анализ последовательности максимумов
        for i in range(1, len(highs)):
            if highs[i].price > highs[i - 1].price:
                uptrend_score += 1  # Восходящие максимумы
            else:
                downtrend_score += 1

        # Анализ последовательности минимумов
        for i in range(1, len(lows)):
            if lows[i].price > lows[i - 1].price:
                uptrend_score += 1  # Восходящие минимумы
            else:
                downtrend_score += 1

        total_points = len(highs) - 1 + len(lows) - 1
        if total_points == 0:
            return 'sideways', 0.0, 0.0

        if uptrend_score > downtrend_score + 2:
            strength = uptrend_score / total_points
            confidence = min(strength * 1.5, 1.0)
            return 'uptrend', strength, confidence
        elif downtrend_score > uptrend_score + 2:
            strength = downtrend_score / total_points
            confidence = min(strength * 1.5, 1.0)
            return 'downtrend', strength, confidence
        else:
            return 'sideways', 0.0, 0.0

    def _analyze_volume(self, df: pd.DataFrame, direction: str) -> float:
        """Анализ объема для подтверждения тренда"""
        if len(df) < 20:
            return 1.0
        try:
            avg_volume = df['volume'].rolling(window=20, min_periods=1).mean().iloc[-1]
            current_volume = df['volume'].iloc[-1]
            volume_ratio = current_volume / avg_volume if avg_volume > 0 else 1.0

            self.logger.debug(f"📊 Анализ объема: текущий={current_volume:.0f}, "
                              f"средний={avg_volume:.0f}, отношение={volume_ratio:.2f}")

            return volume_ratio
        except:
            return 1.0

    def _calculate_price_movement(self, df: pd.DataFrame, period: int = 10) -> float:
        """Расчет движения цены за период"""
        if len(df) < period:
            return 0.0
        try:
            start_price = df['close'].iloc[-period]
            end_price = df['close'].iloc[-1]
            movement = ((end_price - start_price) / start_price) * 100

            self.logger.debug(f"📈 Движение цены за {period} периодов: {movement:.2f}%")

            return movement
        except:
            return 0.0

    def _assess_structure_quality(self, swing_points: List[SwingPoint]) -> float:
        """Оценка качества структуры тренда С ИСПОЛЬЗОВАНИЕМ КОНФИГА"""
        if len(swing_points) < 4:
            return 0.3

        indices = [p.index for p in swing_points]
        gaps = [indices[i] - indices[i - 1] for i in range(1, len(indices))]

        if not gaps:
            return 0.5

        avg_gap = sum(gaps) / len(gaps)
        gap_std = (sum((g - avg_gap) ** 2 for g in gaps) / len(gaps)) ** 0.5
        quality = 1.0 - min(gap_std / avg_gap, 1.0) if avg_gap > 0 else 0.5

        # 🆕 ДОПОЛНИТЕЛЬНАЯ ОЦЕНКА НА ОСНОВЕ КОЛИЧЕСТВА ТОЧЕК
        points_quality = min(len(swing_points) / 8.0, 1.0)  # 8 точек = идеально

        # 🆕 КОМБИНИРОВАННАЯ ОЦЕНКА
        combined_quality = (quality * 0.6 + points_quality * 0.4)

        self.logger.debug(f"🏗️ Качество структуры: gaps={quality:.2f}, points={points_quality:.2f}, "
                          f"combined={combined_quality:.2f}")

        return max(combined_quality, 0.1)