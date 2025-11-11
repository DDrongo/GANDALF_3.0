# gandalf_monitor.py (ИСПРАВЛЕННАЯ ВЕРСИЯ С ВРЕМЕННЫМИ МЕТКАМИ)

import aiosqlite
import asyncio
import logging
import sys
import os
import json
import re
from typing import List, Dict, Optional
from pathlib import Path
from datetime import datetime
from colorama import init, Fore, Style, Back

# Инициализация colorama
init()

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('gandalf_monitor')


class UnifiedGandalfMonitor:
    def __init__(self, db_path: str = "gandalf_trading.db", bot_instance=None):
        self.db_path = db_path
        self.bot = bot_instance
        self._shutdown = False
        self.settings = {
            'refresh_interval': 5,
            'signals_limit': 10,
            'table_style': 'unicode',
            'show_multi_entry': True
        }

    def strip_ansi(self, text: str) -> str:
        """Удаляет ANSI escape sequences из строки"""
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        return ansi_escape.sub('', text)

    def get_visible_length(self, text: str) -> int:
        """Возвращает видимую длину строки без учета ANSI кодов"""
        return len(self.strip_ansi(str(text)))

    def clear_screen(self):
        """Очистка экрана"""
        os.system('cls' if os.name == 'nt' else 'clear')

    def print_header(self, title: str):
        """Печать заголовка"""
        print(f"\n{Fore.CYAN}{Style.BRIGHT}{'=' * 80}{Style.RESET_ALL}")
        print(f"{Fore.CYAN}{Style.BRIGHT}{title}{Style.RESET_ALL}")
        print(f"{Fore.CYAN}{Style.BRIGHT}{'=' * 80}{Style.RESET_ALL}")

    # ==================== ФОРМАТИРОВАНИЕ ====================

    def format_direction(self, direction: str) -> str:
        """Форматирование направления"""
        direction_lower = direction.lower() if direction else ''
        if direction_lower in ['buy', 'long']:
            return f"{Fore.GREEN}▲ BUY{Style.RESET_ALL}"
        elif direction_lower in ['sell', 'short']:
            return f"{Fore.RED}▼ SELL{Style.RESET_ALL}"
        return direction or 'N/A'

    def format_status(self, status: str) -> str:
        """Форматирование статуса"""
        status_lower = status.lower() if status else ''

        if status_lower == 'active':
            return f"{Fore.CYAN}ACTIVE{Style.RESET_ALL}"
        elif status_lower == 'pending':
            return f"{Fore.YELLOW}PENDING{Style.RESET_ALL}"
        elif status_lower in ['completed', 'closed', 'done']:
            return f"{Fore.MAGENTA}CLOSED{Style.RESET_ALL}"
        elif status_lower == 'expired':
            return f"{Fore.WHITE}EXPIRED{Style.RESET_ALL}"
        elif status_lower == 'cancelled':
            return f"{Fore.RED}CANCELLED{Style.RESET_ALL}"
        else:
            return status or 'N/A'

    def format_confidence(self, confidence: float) -> str:
        """Форматирование уверенности"""
        if confidence is None:
            return "-"

        if confidence > 80:
            color = Fore.GREEN
        elif confidence > 60:
            color = Fore.YELLOW
        else:
            color = Fore.RED

        return f"{color}{confidence:.1f}%{Style.RESET_ALL}"

    def format_pnl(self, pnl_value: float) -> str:
        """Форматирование PnL"""
        if pnl_value is None:
            return f"{Fore.WHITE}$0.00{Style.RESET_ALL}"

        color = Fore.GREEN if pnl_value > 0 else Fore.RED if pnl_value < 0 else Fore.WHITE
        return f"{color}${pnl_value:+.2f}{Style.RESET_ALL}"

    def format_price(self, price: float) -> str:
        """Форматирование цены"""
        if price is None:
            return "N/A"
        if price >= 1:
            return f"{price:.2f}"
        return f"{price:.6f}"

    def format_result(self, pnl: float) -> str:
        """Форматирование результата сделки"""
        if pnl is None or pnl == 0:
            return "-"
        elif pnl > 0:
            return f"{Fore.GREEN}WIN{Style.RESET_ALL}"
        else:
            return f"{Fore.RED}LOSS{Style.RESET_ALL}"

    def format_margin(self, quantity: float, entry_price: float) -> str:
        """Форматирование маржи (объем позиции)"""
        if quantity is None or entry_price is None:
            return "-"

        margin = quantity * entry_price
        return f"${margin:.1f}"

    def format_multi_entry_progress(self, activated: int, total: int) -> str:
        """Форматирование прогресса мультивходов (БЕЗ ЭМОДЗИ)"""
        if total <= 1:
            return "-"

        progress = f"{activated}/{total}"
        if activated == total:
            return f"{Fore.GREEN}{progress}{Style.RESET_ALL}"
        elif activated > 0:
            return f"{Fore.YELLOW}{progress}{Style.RESET_ALL}"
        else:
            return f"{Fore.WHITE}{progress}{Style.RESET_ALL}"

    def format_time(self, timestamp_str: str) -> str:
        """🎯 ПРАВИЛЬНОЕ ФОРМАТИРОВАНИЕ ВРЕМЕНИ С ВРЕМЕННЫМИ МЕТКАМИ"""
        if not timestamp_str:
            return "-"
        try:
            # Парсим время из БД (UTC)
            if ' ' in timestamp_str:
                dt_utc = datetime.strptime(timestamp_str, "%Y-%m-%d %H:%M:%S")
            else:
                dt_utc = datetime.fromisoformat(timestamp_str.replace(' ', 'T'))

            # ДОБАВЛЯЕМ 3 ЧАСА ДЛЯ MOSCOW TIME (UTC+3)
            dt_local = dt_utc.replace(hour=dt_utc.hour + 3)

            return dt_local.strftime("%H:%M")
        except Exception as e:
            logging.debug(f"Ошибка форматирования времени: {e}")
            return timestamp_str[11:16] if ':' in timestamp_str else '-'

    # ==================== МЕТОДЫ ТАБЛИЦ ====================

    def create_table(self, headers: List[str], data: List[List[str]]) -> str:
        """Создание красивой таблицы с ПРАВИЛЬНЫМИ ГРАНИЦАМИ"""
        if not data:
            return "Нет данных"

        # Определяем ширину колонок
        col_widths = []
        for i in range(len(headers)):
            max_width = len(headers[i])
            for row in data:
                if i < len(row):
                    visible_text = self.strip_ansi(str(row[i]))
                    max_width = max(max_width, len(visible_text))
            col_widths.append(max_width + 2)

        result = []

        # Верхняя граница
        top_border = "┌" + "┬".join("─" * width for width in col_widths) + "┐"
        result.append(top_border)

        # Заголовки
        header_line = "│"
        for i, header in enumerate(headers):
            padding = col_widths[i] - len(header)
            left_padding = padding // 2
            right_padding = padding - left_padding
            centered_header = " " * left_padding + header + " " * right_padding
            header_line += centered_header + "│"
        result.append(header_line)

        # Разделитель
        separator = "├" + "┼".join("─" * width for width in col_widths) + "┤"
        result.append(separator)

        # Данные
        for row in data:
            row_line = "│"
            for i in range(len(headers)):
                cell = row[i] if i < len(row) else ""
                visible_cell = str(cell)
                padding = col_widths[i] - self.get_visible_length(visible_cell)
                aligned_cell = visible_cell + " " * padding
                row_line += aligned_cell + "│"
            result.append(row_line)

        # Нижняя граница
        bottom_border = "└" + "┴".join("─" * width for width in col_widths) + "┘"
        result.append(bottom_border)

        return "\n".join(result)

    # ==================== МЕТОДЫ ДАННЫХ ====================

    async def get_signals_with_trades(self, limit: int = 20) -> List[Dict]:
        """Получение сигналов с информацией о трейдах"""
        try:
            async with aiosqlite.connect(self.db_path) as conn:
                conn.row_factory = aiosqlite.Row

                query = """
                    SELECT 
                        s.id, s.symbol, s.direction, s.status,
                        s.signal_price, s.current_price, s.confidence,
                        s.trend_direction, s.timeframe, s.sl_price,
                        s.multi_entry_enabled, s.total_entries, s.completed_entries,
                        s.created_time, s.updated_time,
                        COUNT(t.id) as trade_count,
                        SUM(CASE WHEN t.status = 'active' THEN 1 ELSE 0 END) as active_trades,
                        AVG(t.entry_price) as avg_entry_price,
                        SUM(t.pnl) as total_pnl,
                        AVG(t.quantity) as avg_quantity
                    FROM signals s
                    LEFT JOIN trades t ON s.id = t.signal_id
                    GROUP BY s.id
                    ORDER BY s.created_time DESC
                    LIMIT ?
                """

                cursor = await conn.execute(query, (limit,))
                rows = await cursor.fetchall()

                signals = []
                for row in rows:
                    signal_data = {
                        'id': row['id'],
                        'symbol': row['symbol'],
                        'direction': row['direction'],
                        'status': row['status'],
                        'signal_price': row['signal_price'],
                        'current_price': row['current_price'],
                        'confidence': row['confidence'],
                        'trend_direction': row['trend_direction'],
                        'timeframe': row['timeframe'],
                        'sl_price': row['sl_price'],
                        'multi_entry_enabled': bool(row['multi_entry_enabled']),
                        'total_entries': row['total_entries'] or 1,
                        'completed_entries': row['completed_entries'] or 0,
                        'created_time': row['created_time'],
                        'updated_time': row['updated_time'],
                        'trade_count': row['trade_count'],
                        'active_trades': row['active_trades'],
                        'avg_entry_price': row['avg_entry_price'],
                        'total_pnl': row['total_pnl'] or 0,
                        'avg_quantity': row['avg_quantity'] or 0
                    }
                    signals.append(signal_data)

                return signals

        except Exception as e:
            logger.error(f"Ошибка получения сигналов: {e}")
            return []

    async def get_all_signals(self, limit: int = 50) -> List[Dict]:
        """ПОЛУЧЕНИЕ ВСЕХ СИГНАЛОВ ДЛЯ РАСШИРЕННОЙ ТАБЛИЦЫ"""
        try:
            async with aiosqlite.connect(self.db_path) as conn:
                conn.row_factory = aiosqlite.Row

                query = """
                    SELECT 
                        s.id, s.symbol, s.direction, s.status,
                        s.signal_price, s.current_price, s.confidence,
                        s.trend_direction, s.timeframe, s.sl_price,
                        s.multi_entry_enabled, s.total_entries, s.completed_entries,
                        s.created_time, s.updated_time,
                        COUNT(t.id) as trade_count,
                        SUM(CASE WHEN t.status = 'active' THEN 1 ELSE 0 END) as active_trades,
                        SUM(t.pnl) as total_pnl
                    FROM signals s
                    LEFT JOIN trades t ON s.id = t.signal_id
                    GROUP BY s.id
                    ORDER BY s.created_time DESC
                    LIMIT ?
                """

                cursor = await conn.execute(query, (limit,))
                rows = await cursor.fetchall()

                signals = []
                for row in rows:
                    signal_data = {
                        'id': row['id'],
                        'symbol': row['symbol'],
                        'direction': row['direction'],
                        'status': row['status'],
                        'signal_price': row['signal_price'],
                        'current_price': row['current_price'],
                        'confidence': row['confidence'],
                        'trend_direction': row['trend_direction'],
                        'timeframe': row['timeframe'],
                        'sl_price': row['sl_price'],
                        'multi_entry_enabled': bool(row['multi_entry_enabled']),
                        'total_entries': row['total_entries'] or 1,
                        'completed_entries': row['completed_entries'] or 0,
                        'created_time': row['created_time'],
                        'updated_time': row['updated_time'],
                        'trade_count': row['trade_count'],
                        'active_trades': row['active_trades'],
                        'total_pnl': row['total_pnl'] or 0
                    }
                    signals.append(signal_data)

                return signals

        except Exception as e:
            logger.error(f"Ошибка получения всех сигналов: {e}")
            return []

    async def get_database_stats(self) -> Dict:
        """Получение статистики БД"""
        try:
            async with aiosqlite.connect(self.db_path) as conn:
                stats = {}

                # Статистика сигналов
                cursor = await conn.execute("SELECT COUNT(*) FROM signals")
                stats['total_signals'] = (await cursor.fetchone())[0]

                cursor = await conn.execute("SELECT COUNT(*) FROM signals WHERE status = 'active'")
                stats['active_signals'] = (await cursor.fetchone())[0]

                cursor = await conn.execute("SELECT COUNT(*) FROM signals WHERE multi_entry_enabled = TRUE")
                stats['multi_entry_signals'] = (await cursor.fetchone())[0]

                # Статистика трейдов
                cursor = await conn.execute("SELECT COUNT(*) FROM trades WHERE status = 'active'")
                stats['active_trades'] = (await cursor.fetchone())[0]

                cursor = await conn.execute("SELECT COUNT(*) FROM trades WHERE status = 'closed'")
                stats['closed_trades'] = (await cursor.fetchone())[0]

                cursor = await conn.execute("SELECT COUNT(*) FROM trades WHERE entry_index > 0")
                stats['multi_entry_trades'] = (await cursor.fetchone())[0]

                # PnL статистика
                cursor = await conn.execute("SELECT SUM(pnl) FROM trades WHERE status = 'closed'")
                stats['total_pnl'] = (await cursor.fetchone())[0] or 0

                return stats

        except Exception as e:
            logger.error(f"Ошибка получения статистики: {e}")
            return {}

    # ==================== РЕАЛТАЙМ МОНИТОР ====================

    async def display_realtime_monitor(self):
        """Реалтайм мониторинг"""
        self._shutdown = False

        try:
            while not self._shutdown:
                self.clear_screen()
                self.print_header("GANDALF TRADING BOT - РЕАЛТАЙМ МОНИТОР")

                # Получаем данные
                signals = await self.get_signals_with_trades(self.settings['signals_limit'])
                stats = await self.get_database_stats()

                # Показываем статистику
                print(f"{Fore.YELLOW}СТАТИСТИКА СИСТЕМЫ:{Style.RESET_ALL}")
                print(f"   Активных сигналов: {stats.get('active_signals', 0)}")
                print(f"   Мультивходовых сигналов: {stats.get('multi_entry_signals', 0)}")
                print(f"   Активных трейдов: {stats.get('active_trades', 0)}")
                print(f"   Мультивходовых трейдов: {stats.get('multi_entry_trades', 0)}")
                print(f"   Закрытых трейдов: {stats.get('closed_trades', 0)}")
                print(f"   Общий PnL: {self.format_pnl(stats.get('total_pnl', 0))}")
                print()

                if not signals:
                    print(f"{Fore.YELLOW}Нет сигналов в базе данных{Style.RESET_ALL}")
                else:
                    # Подготавливаем данные для таблицы
                    table_data = []
                    for signal in signals:
                        # ПРАВИЛЬНОЕ ВРЕМЯ (UTC+3)
                        time_str = self.format_time(signal['created_time'])
                        date_str = signal['created_time'][:10] if signal['created_time'] else '-'

                        # Определяем результат
                        result = "-"
                        if signal['status'].lower() in ['closed', 'completed']:
                            result = self.format_result(signal['total_pnl'])

                        # Прогресс мультивходов (БЕЗ ЭМОДЗИ)
                        entries_progress = "-"
                        if signal['multi_entry_enabled']:
                            activated_count = signal['completed_entries']
                            total_count = signal['total_entries']
                            entries_progress = self.format_multi_entry_progress(activated_count, total_count)
                        else:
                            entries_progress = f"{signal['active_trades']}/{signal['trade_count']}"

                        # Средняя цена входа
                        avg_price = signal['avg_entry_price'] or signal['signal_price']

                        # Маржа (объем позиции)
                        margin = self.format_margin(signal['avg_quantity'], avg_price)

                        table_data.append([
                            str(signal['id']),
                            signal['symbol'],
                            self.format_direction(signal['direction']),
                            self.format_status(signal['status']),
                            result,
                            entries_progress,
                            self.format_price(avg_price),
                            self.format_pnl(signal['total_pnl']),
                            margin,
                            time_str,
                            date_str
                        ])

                    # Заголовки таблицы
                    headers = ["ID", "Symbol", "Тип", "Статус", "Результат", "Входы", "Ср.Цена", "PnL", "Объем",
                               "Время", "Дата"]

                    # Выводим таблицу
                    table = self.create_table(headers, table_data)
                    print(table)

                print(f"\n{Fore.CYAN}Автообновление через {self.settings['refresh_interval']} сек...")
                print(f"{Fore.YELLOW}Нажмите Enter для возврата в меню{Style.RESET_ALL}")

                # ПРАВИЛЬНОЕ ОЖИДАНИЕ С ВОЗМОЖНОСТЬЮ ПРЕРЫВАНИЯ ПО ENTER
                try:
                    # Используем asyncio.wait_for для возможности прерывания по Enter
                    await asyncio.wait_for(self.wait_for_enter(), timeout=self.settings['refresh_interval'])
                    print(f"\n{Fore.YELLOW}Возврат в меню...{Style.RESET_ALL}")
                    break
                except asyncio.TimeoutError:
                    # Таймаут истек - продолжаем обновление
                    continue

        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}Монитор остановлен{Style.RESET_ALL}")
        except Exception as e:
            logger.error(f"Ошибка в реалтайм мониторе: {e}")
        finally:
            self._shutdown = False

    async def wait_for_enter(self):
        """Ожидание нажатия Enter в асинхронном режиме"""
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, input)

    # ==================== ТАБЛИЦА ВСЕХ СИГНАЛОВ ====================

    async def display_all_signals_table(self):
        """ТАБЛИЦА ВСЕХ СИГНАЛОВ (исправленная версия)"""
        try:
            signals = await self.get_all_signals(50)

            self.clear_screen()
            self.print_header("ТАБЛИЦА ВСЕХ СИГНАЛОВ")

            if not signals:
                print(f"{Fore.YELLOW}Нет сигналов в базе данных{Style.RESET_ALL}")
            else:
                table_data = []
                for signal in signals:
                    time_str = self.format_time(signal['created_time'])
                    date_str = signal['created_time'][:10] if signal['created_time'] else '-'

                    # Прогресс мультивходов (БЕЗ ЭМОДЗИ)
                    entries_progress = "-"
                    if signal['multi_entry_enabled']:
                        activated_count = signal['completed_entries']
                        total_count = signal['total_entries']
                        entries_progress = self.format_multi_entry_progress(activated_count, total_count)

                    # Информация о мультивходах
                    multi_info = "Нет"
                    if signal['multi_entry_enabled']:
                        multi_info = f"{signal['completed_entries']}/{signal['total_entries']}"

                    table_data.append([
                        str(signal['id']),
                        signal['symbol'],
                        self.format_direction(signal['direction']),
                        self.format_status(signal['status']),
                        self.format_confidence(signal['confidence']),
                        multi_info,
                        entries_progress,
                        f"{signal['active_trades']}/{signal['trade_count']}",
                        self.format_price(signal['signal_price']),
                        self.format_price(signal['current_price']),
                        self.format_pnl(signal['total_pnl']),
                        signal['timeframe'] or '-',
                        date_str,
                        time_str
                    ])

                # Расширенные заголовки
                headers = ["ID", "Symbol", "Направление", "Статус", "Уверенность", "Мультивходы", "Прогресс", "Трейды",
                           "СигналЦена", "ТекЦена", "PnL", "Таймфрейм", "Дата", "Время"]

                table = self.create_table(headers, table_data)
                print(table)

                # Статистика по таблице
                print(f"\n{Fore.CYAN}СТАТИСТИКА ТАБЛИЦЫ:{Style.RESET_ALL}")
                print(f"   Всего сигналов: {len(signals)}")
                active_count = sum(1 for s in signals if s['status'].lower() == 'active')
                multi_count = sum(1 for s in signals if s['multi_entry_enabled'])
                print(f"   Активных: {active_count}")
                print(f"   Мультивходовых: {multi_count}")

        except Exception as e:
            print(f"{Fore.RED}Ошибка: {e}{Style.RESET_ALL}")

        input(f"\n{Fore.GREEN}Нажмите Enter для продолжения...{Style.RESET_ALL}")

    # ==================== ГЛАВНОЕ МЕНЮ ====================

    async def main_menu(self):
        """Главное меню"""
        while True:
            self.clear_screen()
            self.print_header("GANDALF TRADING BOT - УНИФИЦИРОВАННЫЙ МОНИТОР v3.0")

            print(f"{Fore.YELLOW}ВЫБЕРИТЕ РЕЖИМ РАБОТЫ:{Style.RESET_ALL}")
            print("1. Реалтайм монитор (автообновление)")
            print("2. Таблица всех сигналов")
            print("3. Детали сигнала")
            print("4. Статистика БД")
            print("5. Выход")
            print()

            try:
                choice = input(f"{Fore.CYAN}Выбор (1-5): {Style.RESET_ALL}").strip()

                if choice == '1':
                    await self.display_realtime_monitor()
                elif choice == '2':
                    await self.display_all_signals_table()
                elif choice == '3':
                    await self.display_signal_details_menu()
                elif choice == '4':
                    await self.display_database_stats()
                elif choice == '5':
                    print(f"{Fore.GREEN}До свидания!{Style.RESET_ALL}")
                    break
                else:
                    print(f"{Fore.RED}Неверный выбор!{Style.RESET_ALL}")
                    await asyncio.sleep(1)
            except KeyboardInterrupt:
                print(f"\n{Fore.YELLOW}Выход...{Style.RESET_ALL}")
                break
            except Exception as e:
                logger.error(f"Ошибка в главном меню: {e}")
                await asyncio.sleep(1)

    async def display_signal_details_menu(self):
        """Меню детального просмотра сигнала"""
        try:
            signal_id = int(input(f"{Fore.CYAN}Введите ID сигнала: {Style.RESET_ALL}"))
            await self.display_signal_details(signal_id)
        except ValueError:
            print(f"{Fore.RED}Введите корректный ID{Style.RESET_ALL}")
            await asyncio.sleep(1)

    async def display_signal_details(self, signal_id: int):
        """🎯 ДЕТАЛЬНЫЙ ПРОСМОТР СИГНАЛА С ВРЕМЕННЫМИ МЕТКАМИ КЛЮЧЕВЫХ ТОЧЕК"""
        try:
            async with aiosqlite.connect(self.db_path) as conn:
                conn.row_factory = aiosqlite.Row

                # Получаем сигнал
                cursor = await conn.execute("SELECT * FROM signals WHERE id = ?", (signal_id,))
                signal_row = await cursor.fetchone()

                if not signal_row:
                    print(f"{Fore.RED}Сигнал #{signal_id} не найден{Style.RESET_ALL}")
                    input(f"\n{Fore.GREEN}Нажмите Enter для продолжения...{Style.RESET_ALL}")
                    return

                # Получаем связанные трейды (ордера)
                cursor = await conn.execute("""
                    SELECT * FROM trades 
                    WHERE signal_id = ? 
                    ORDER BY entry_index ASC
                """, (signal_id,))
                trades = await cursor.fetchall()

                # Получаем информацию о выделенном капитале
                cursor = await conn.execute("""
                    SELECT SUM(quantity * entry_price) as allocated_capital 
                    FROM trades 
                    WHERE signal_id = ? AND status IN ('active', 'pending')
                """, (signal_id,))
                capital_result = await cursor.fetchone()
                allocated_capital = capital_result['allocated_capital'] or 0

                self.clear_screen()
                self.print_header(f"ДЕТАЛИ СИГНАЛА #{signal_id}")

                # ОСНОВНАЯ ИНФОРМАЦИЯ СИГНАЛА
                print(f"{Fore.YELLOW}СИГНАЛ: {signal_row['symbol']}{Style.RESET_ALL}")

                # 🎯 ИСПРАВЛЕННОЕ ОПРЕДЕЛЕНИЕ НАПРАВЛЕНИЯ
                direction = signal_row['direction']
                if direction:
                    direction_lower = direction.lower()
                    if direction_lower in ['sell', 'short']:
                        direction_display = f"{Fore.RED}SHORT{Style.RESET_ALL}"
                    else:
                        direction_display = f"{Fore.GREEN}LONG{Style.RESET_ALL}"
                else:
                    direction_display = "N/A"

                print(f" Направление: {direction_display}")
                print(f" Статус: {self.format_status(signal_row['status'])}")

                # Время
                created_time = self.format_time(signal_row['created_time'])
                updated_time = self.format_time(signal_row['updated_time'])
                print(f" Создан: {created_time} | {signal_row['created_time'][:10]}")
                print(f" Обновлен: {updated_time} | {signal_row['updated_time'][:10]}")

                # АНАЛИЗ
                print(f"{Fore.YELLOW}АНАЛИЗ:{Style.RESET_ALL}")
                print(f" Сигнальная цена: {self.format_price(signal_row['signal_price'])}")
                print(f" Текущая цена: {self.format_price(signal_row['current_price'])}")
                print(f" Таймфрейм анализа: {signal_row['timeframe']}")

                # 🎯 ИСПРАВЛЕННОЕ ФОРМАТИРОВАНИЕ УВЕРЕННОСТИ
                confidence = signal_row['confidence']
                if confidence:
                    confidence_percent = confidence * 100  # конвертируем в проценты
                    print(f" Уверенность: {self.format_confidence(confidence_percent)}")
                else:
                    print(f" Уверенность: -")

                # 🎯 ADX ЗНАЧЕНИЕ
                adx_value = signal_row['adx_value']
                if adx_value:
                    print(f" ADX: {adx_value:.1f}")
                print()

                # 🎯 КЛЮЧЕВЫЕ ТОЧКИ TRENDANALYZER С РЕАЛЬНЫМИ ВРЕМЕННЫМИ МЕТКАМИ
                print(f"{Fore.YELLOW}КЛЮЧЕВЫЕ ТОЧКИ TRENDANALYZER:{Style.RESET_ALL}")

                if signal_row['key_swing_high'] and signal_row['key_swing_high_time']:
                    high_time = self.format_time(signal_row['key_swing_high_time'])
                    print(f"  📈 Key Swing High: {self.format_price(signal_row['key_swing_high'])} ({high_time})")

                if signal_row['key_swing_low'] and signal_row['key_swing_low_time']:
                    low_time = self.format_time(signal_row['key_swing_low_time'])
                    print(f"  📉 Key Swing Low: {self.format_price(signal_row['key_swing_low'])} ({low_time})")
                print()

                # 🎯 РАСЧЕТ TP УРОВНЕЙ ИЗ БД
                def parse_tp_prices(tp_json: str) -> List[float]:
                    """Парсинг TP цен из JSON"""
                    if not tp_json:
                        return []
                    try:
                        return json.loads(tp_json)
                    except:
                        return []

                # LIMIT ОРДЕРА
                if trades:
                    print(f"{Fore.YELLOW}LIMIT ОРДЕРА:{Style.RESET_ALL}")

                    active_orders = 0
                    pending_orders = 0
                    total_invested = 0

                    for trade in trades:
                        entry_index = trade['entry_index'] or 0
                        status = trade['status']
                        quantity = trade['quantity'] or 0
                        entry_price = trade['entry_price'] or 0
                        invested = quantity * entry_price

                        # Статус ордера
                        status_display = ""
                        if status == 'active':
                            status_display = f"{Fore.GREEN}ACTIVE{Style.RESET_ALL}"
                            active_orders += 1
                            total_invested += invested
                        elif status == 'pending':
                            status_display = f"{Fore.YELLOW}PENDING{Style.RESET_ALL}"
                            pending_orders += 1
                        elif status == 'closed':
                            status_display = f"{Fore.MAGENTA}CLOSED{Style.RESET_ALL}"
                            total_invested += invested

                        # Информация о Fib уровне
                        fib_level = "0.382" if entry_index == 0 else "0.5" if entry_index == 1 else "0.618"
                        if 'fib_level' in trade.keys() and trade['fib_level']:
                            fib_level = trade['fib_level']

                        # Размер позиции
                        position_size = f"${invested:.1f}" if invested > 0 else "-"

                        print(
                            f"  Вход {entry_index + 1}: {self.format_price(entry_price)} @ Fib {fib_level} - {position_size} ({status_display})")

                    # Stop Loss
                    if signal_row['sl_price']:
                        sl_status = f"{Fore.RED}ACTIVE{Style.RESET_ALL}" if active_orders > 0 else f"{Fore.YELLOW}PENDING{Style.RESET_ALL}"
                        print(f"  Stop Loss: {self.format_price(signal_row['sl_price'])} ({sl_status})")

                    # 🎯 TAKE PROFIT УРОВНИ ИЗ БД
                    print(f"{Fore.YELLOW}TAKE PROFIT УРОВНИ:{Style.RESET_ALL}")

                    tp_prices = parse_tp_prices(signal_row['tp_prices_json'])
                    if tp_prices:
                        for i, tp_price in enumerate(tp_prices):
                            tp_status = f"{Fore.GREEN}ACTIVE{Style.RESET_ALL}" if active_orders > 0 else f"{Fore.YELLOW}PENDING{Style.RESET_ALL}"
                            print(f"  TP {i + 1}: {self.format_price(tp_price)} ({tp_status})")
                    else:
                        # Автоматический расчет TP уровней если нет в БД
                        if signal_row['signal_price'] and signal_row['sl_price']:
                            risk = abs(float(signal_row['signal_price']) - float(signal_row['sl_price']))
                            if direction_lower in ['sell', 'short']:
                                tp1 = float(signal_row['signal_price']) - risk * 1
                                tp2 = float(signal_row['signal_price']) - risk * 2
                                tp3 = float(signal_row['signal_price']) - risk * 3
                            else:
                                tp1 = float(signal_row['signal_price']) + risk * 1
                                tp2 = float(signal_row['signal_price']) + risk * 2
                                tp3 = float(signal_row['signal_price']) + risk * 3

                            tp_status = f"{Fore.GREEN}ACTIVE{Style.RESET_ALL}" if active_orders > 0 else f"{Fore.YELLOW}PENDING{Style.RESET_ALL}"
                            print(f"  TP 1: {self.format_price(tp1)} ({tp_status})")
                            print(f"  TP 2: {self.format_price(tp2)} ({tp_status})")
                            print(f"  TP 3: {self.format_price(tp3)} ({tp_status})")

                else:
                    print(f"{Fore.YELLOW}ОРДЕРА:{Style.RESET_ALL}")
                    print(f"  Нет созданных ордеров")

                # 🎯 КАПИТАЛ С ИСПРАВЛЕННОЙ ЛОГИКОЙ
                print(f"{Fore.YELLOW}КАПИТАЛ:{Style.RESET_ALL}")
                print(f"  Всего инвестировано: ${total_invested:.2f}")
                print(f"  Выделено на сигнал: ${allocated_capital:.2f}")

                # 🎯 ИНФОРМАЦИЯ О МУЛЬТИВХОДАХ
                multi_enabled = bool(signal_row['multi_entry_enabled'])
                total_entries = signal_row['total_entries'] or 1
                completed_entries = signal_row['completed_entries'] or 0

                print(f"  Мультивходы: {'ВКЛ' if multi_enabled else 'ВЫКЛ'}")
                if multi_enabled:
                    print(f"  Прогресс: {completed_entries}/{total_entries} входов")

                print(f"  Активных ордеров: {active_orders}")
                print(f"  Ожидающих ордеров: {pending_orders}")

        except Exception as e:
            print(f"{Fore.RED}Ошибка: {e}{Style.RESET_ALL}")

        # 🎯 ИСПРАВЛЕННОЕ ОЖИДАНИЕ ENTER
        try:
            input(f"\n{Fore.GREEN}Нажмите Enter для продолжения...{Style.RESET_ALL}")
        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}Возврат в меню...{Style.RESET_ALL}")

    async def display_database_stats(self):
        """Отображение статистики БД"""
        stats = await self.get_database_stats()

        self.clear_screen()
        self.print_header("СТАТИСТИКА БАЗЫ ДАННЫХ")

        print(f"{Fore.YELLOW}ОБЩАЯ СТАТИСТИКА:{Style.RESET_ALL}")
        print(f"  Всего сигналов: {stats.get('total_signals', 0)}")
        print(f"  Активных сигналов: {stats.get('active_signals', 0)}")
        print(f"  Мультивходовых сигналов: {stats.get('multi_entry_signals', 0)}")
        print(f"  Активных трейдов: {stats.get('active_trades', 0)}")
        print(f"  Мультивходовых трейдов: {stats.get('multi_entry_trades', 0)}")
        print(f"  Закрытых трейдов: {stats.get('closed_trades', 0)}")
        print(f"  Общий PnL: {self.format_pnl(stats.get('total_pnl', 0))}")

        input(f"\n{Fore.GREEN}Нажмите Enter для продолжения...{Style.RESET_ALL}")

    async def run(self):
        """Запуск монитора"""
        try:
            # Проверяем доступность БД
            try:
                async with aiosqlite.connect(self.db_path) as conn:
                    await conn.execute("SELECT 1 FROM signals LIMIT 1")
                print(f"{Fore.GREEN}База данных подключена успешно{Style.RESET_ALL}")
            except Exception as e:
                print(f"{Fore.RED}Ошибка базы данных: {e}{Style.RESET_ALL}")
                print(f"{Fore.YELLOW}Убедитесь, что торговый бот запущен и база данных существует.{Style.RESET_ALL}")
                input(f"\n{Fore.GREEN}Нажмите Enter для выхода...{Style.RESET_ALL}")
                return

            await self.main_menu()
        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}Монитор остановлен пользователем{Style.RESET_ALL}")
        except Exception as e:
            print(f"{Fore.RED}Критическая ошибка: {e}{Style.RESET_ALL}")


# Точка входа
async def main():
    print(f"{Fore.GREEN}Запуск Gandalf Monitor...{Style.RESET_ALL}")
    monitor = UnifiedGandalfMonitor()
    await monitor.run()


if __name__ == "__main__":
    # Устанавливаем переменную TERM чтобы избежать предупреждения
    os.environ['TERM'] = os.environ.get('TERM', 'xterm-256color')

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}Программа завершена{Style.RESET_ALL}")
    except Exception as e:
        print(f"{Fore.RED}Фатальная ошибка: {e}{Style.RESET_ALL}")