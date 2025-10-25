# monitor.py - ПОЛНАЯ ВЕРСИЯ ДЛЯ GANDALF
import aiosqlite
import asyncio
import logging
from typing import List, Dict, Optional
import os
from pathlib import Path
from colorama import init, Fore, Style
import re
import config
import json

# Подавляем предупреждение о TERM environment variable
import warnings

warnings.filterwarnings("ignore", message="TERM environment variable not set")

init()
logger = logging.getLogger('gandalf_monitor')

# Настраиваем logging чтобы убрать лишние сообщения
logging.getLogger('asyncio').setLevel(logging.WARNING)


class GandalfMonitor:
    def __init__(self, db_name: str = config.DATABASE_PATH):
        self.db_name = db_name
        self.config_file = Path('monitor_config.json')
        self.settings = {'refresh_interval': 5, 'signals_limit': 15}
        self._shutdown = False

    def strip_ansi(self, text: str) -> str:
        """Удаляет ANSI escape sequences из строки"""
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        return ansi_escape.sub('', text)

    def get_visible_length(self, text: str) -> int:
        """Возвращает видимую длину строки без учета ANSI кодов"""
        return len(self.strip_ansi(text))

    async def get_signals(self) -> List[Dict]:
        """Получение сигналов из БД Gandalf - ИСПРАВЛЕННАЯ ВЕРСИЯ"""
        try:
            async with aiosqlite.connect(self.db_name) as conn:
                # ИСПРАВЛЕННЫЙ ЗАПРОС - правильное соединение с позициями
                query = """
                    SELECT 
                        s.id, s.symbol, s.direction, s.status, s.movement_type,
                        s.signal_price, s.swing_low, s.swing_high,
                        s.trap_confidence, s.realized_pnl, s.margin_pnl,
                        datetime(s.created_time) as signal_time,
                        COUNT(CASE WHEN p.status = 'active' THEN 1 ELSE NULL END) as active_entries
                    FROM signals s
                    LEFT JOIN positions p ON s.id = p.signal_id
                    GROUP BY s.id
                    ORDER BY s.id DESC
                    LIMIT ?
                """

                cursor = await conn.execute(query, (self.settings['signals_limit'],))
                rows = await cursor.fetchall()
                signals = []

                for row in rows:
                    signals.append({
                        'id': row[0],
                        'symbol': row[1],
                        'direction': row[2],
                        'status': row[3],
                        'movement_type': row[4],
                        'signal_price': row[5],
                        'swing_low': row[6],
                        'swing_high': row[7],
                        'trap_confidence': row[8],
                        'realized_pnl': row[9],
                        'margin_pnl': row[10],
                        'signal_time': row[11],
                        'active_entries': row[12]  # Теперь это правильное количество
                    })

                # ДЕБАГ: выведем информацию о найденных позициях
                logger.info(f"📊 Монитор: найдено {len(signals)} сигналов")
                for signal in signals:
                    if signal['active_entries'] > 0:
                        logger.info(
                            f"🎯 Сигнал #{signal['id']} {signal['symbol']}: {signal['active_entries']} активных входов")

                return signals

        except Exception as e:
            logger.error(f"Ошибка получения сигналов: {e}")
            return []

    def format_price(self, price: Optional[float]) -> str:
        """Форматирование цены"""
        if price is None or price == 0:
            return "N/A"
        if price >= 1:
            return f"{price:.4f}"
        formatted = f"{price:.8f}".rstrip('0').rstrip('.')
        return formatted if formatted else "0"

    def format_type(self, signal_type: str) -> str:
        """Форматирование типа сигнала БЕЗ ЭМОДЗИ"""
        if signal_type == "BUY":
            return f"{Fore.GREEN}BUY{Style.RESET_ALL}"
        else:
            return f"{Fore.RED}SELL{Style.RESET_ALL}"

    def format_status(self, status: str) -> str:
        """Форматирование статуса - ИСПРАВЛЕННАЯ ВЕРСИЯ"""
        status_upper = status.upper() if status else ''

        if status_upper == 'ACTIVE':
            return f"{Fore.CYAN}ACTIVE{Style.RESET_ALL}"
        elif status_upper == 'PENDING':
            return f"{Fore.YELLOW}PENDING{Style.RESET_ALL}"
        elif status_upper in ['COMPLETED', 'CLOSED', 'DONE']:
            return f"{Fore.MAGENTA}DONE{Style.RESET_ALL}"
        elif status_upper == 'EXPIRED':
            return f"{Fore.WHITE}EXPIRED{Style.RESET_ALL}"
        else:
            return f"{status or 'N/A'}"

    def format_movement_type(self, movement_type: str) -> str:
        """Форматирование типа движения БЕЗ ЭМОДЗИ"""
        if movement_type == 'GRADUAL':
            return f"{Fore.GREEN}GRADUAL{Style.RESET_ALL}"
        elif movement_type == 'ABRUPT':
            return f"{Fore.RED}ABRUPT{Style.RESET_ALL}"
        elif movement_type == 'TRAP':
            return f"{Fore.YELLOW}TRAP{Style.RESET_ALL}"
        else:
            return f"{movement_type or 'N/A'}"

    def format_entries(self, signal: Dict) -> str:
        """Форматирование количества активных входов - ОКОНЧАТЕЛЬНАЯ ВЕРСИЯ"""
        entries_count = signal['active_entries']
        status_upper = signal['status'].upper() if signal['status'] else ''

        if entries_count > 0:
            color = Fore.GREEN if entries_count == 3 else Fore.YELLOW
            return f"{color}{entries_count}/3{Style.RESET_ALL}"
        elif status_upper == 'ACTIVE':
            return f"{Fore.RED}0/3{Style.RESET_ALL}"
        else:
            return "-"  # Для неактивных сигналов

    def format_trap_confidence(self, confidence: int) -> str:
        """Форматирование уверенности в ловушке"""
        if confidence is None or confidence == 0:
            return "-"

        if confidence > 70:
            color = Fore.GREEN
        elif confidence > 40:
            color = Fore.YELLOW
        else:
            color = Fore.RED

        return f"{color}{confidence}%{Style.RESET_ALL}"

    def format_pnl(self, signal: Dict) -> str:
        """Форматирование PnL"""
        pnl = signal.get('margin_pnl') or signal.get('realized_pnl') or 0
        pnl_color = Fore.GREEN if pnl > 0 else Fore.RED if pnl < 0 else Fore.WHITE
        return f"{pnl_color}{pnl:+.2f}${Style.RESET_ALL}"

    def format_swing_range(self, signal: Dict) -> str:
        """Форматирование диапазона движения"""
        low = signal.get('swing_low', 0)
        high = signal.get('swing_high', 0)

        if low == 0 or high == 0:
            return "N/A"

        range_percent = ((high - low) / low) * 100
        return f"{range_percent:.1f}%"

    def clear_screen(self):
        """Очистка экрана"""
        print("\033c", end="")  # ANSI escape code для очистки экрана

    def create_perfect_table(self, headers, data):
        """Создает идеально выровненную таблицу"""
        if not data:
            return ""

        # Определяем ширину каждой колонки (только видимый текст)
        col_widths = []
        for i in range(len(headers)):
            max_width = len(headers[i])
            for row in data:
                if i < len(row):
                    visible_text = self.strip_ansi(str(row[i]))
                    max_width = max(max_width, len(visible_text))
            col_widths.append(max_width + 2)  # +2 для отступов

        # Строим таблицу
        result = []

        # Верхняя граница
        top_border = "┌" + "┬".join("─" * width for width in col_widths) + "┐"
        result.append(top_border)

        # Заголовки (центрированные)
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

        # Данные (выравнивание по левому краю)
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

    # monitor.py - ОБНОВИТЬ МЕТОД display_dashboard

    async def display_dashboard(self):
        """Отображение дашборда Gandalf - ИСПРАВЛЕННАЯ СТАТИСТИКА"""
        try:
            signals = await self.get_signals()
            self.clear_screen()

            print(f"{Fore.CYAN}🧙‍♂️ Gandalf Trading Bot - Монитор{Style.RESET_ALL}")

            # ИСПРАВЛЕННЫЙ ПОДСЧЕТ СТАТИСТИКИ
            active_count = len([s for s in signals if s['status'].upper() == 'ACTIVE'])
            pending_count = len([s for s in signals if s['status'].upper() == 'PENDING'])
            completed_count = len([s for s in signals if s['status'].upper() in ['COMPLETED', 'CLOSED', 'DONE']])
            expired_count = len([s for s in signals if s['status'].upper() == 'EXPIRED'])

            # Считаем сигналы с зарезервированным капиталом
            reserved_count = len([s for s in signals if s.get('capital_status') == 'reserved'])

            print(f"Активных сигналов: {active_count} | Ожидающих: {pending_count} | Зарезервировано: {reserved_count}")
            print("=" * 120)

            if not signals:
                print("Нет сигналов в базе данных")
                return

            # Подготавливаем данные для таблицы
            signals_data = []
            for signal in signals:
                # Форматирование времени
                if signal['signal_time']:
                    try:
                        signal_date = signal['signal_time'][:10]
                        signal_time_str = signal['signal_time'][11:19]
                    except:
                        signal_date = "-"
                        signal_time_str = "-"
                else:
                    signal_date = "-"
                    signal_time_str = "-"

                # Форматирование статуса капитала
                capital_status = signal.get('capital_status', 'available')
                capital_emoji = "💰" if capital_status == 'reserved' else "⚪"

                signals_data.append([
                    str(signal['id']),
                    signal['symbol'],
                    self.format_type(signal['direction']),
                    self.format_price(signal['signal_price']),
                    self.format_status(signal['status']),
                    f"{capital_emoji} {self.format_movement_type(signal['movement_type'])}",
                    self.format_entries(signal),
                    self.format_swing_range(signal),
                    self.format_trap_confidence(signal['trap_confidence']),
                    self.format_pnl(signal),
                    signal_date,
                    signal_time_str
                ])

            # Заголовки таблицы
            headers = [
                "ID", "Symbol", "Type", "SignalPrice", "Status", "Capital/Move",
                "Entries", "Swing%", "Trap%", "PnL", "Date", "Time"
            ]

            # Выводим таблицу
            table = self.create_perfect_table(headers, signals_data)
            print(table)

            # ИСПРАВЛЕННАЯ СТАТИСТИКА ВНИЗУ
            print(f"\n{Fore.YELLOW}Статистика:{Style.RESET_ALL} "
                  f"Активные: {active_count}, "
                  f"Ожидающие: {pending_count}, "
                  f"Завершенные: {completed_count}, "
                  f"Просроченные: {expired_count}, "
                  f"Зарезервировано: {reserved_count}")

        except Exception as e:
            logger.error(f"Ошибка отображения дашборда: {e}")

    async def display_signal_details(self, signal_id: int):
        """Детальная информация о сигнале - ИСПРАВЛЕННАЯ ВЕРСИЯ"""
        try:
            async with aiosqlite.connect(self.db_name) as conn:
                # ОСНОВНАЯ ИНФОРМАЦИЯ О СИГНАЛЕ - ИСПРАВЛЕННЫЙ ЗАПРОС
                cursor = await conn.execute("""
                    SELECT 
                        s.id, s.symbol, s.direction, s.status, s.movement_type,
                        s.signal_price, s.swing_low, s.swing_high,
                        s.swing_low_time, s.swing_high_time, s.price_range, s.movement_percent,
                        s.swing_window, s.klines_count, s.timeframe,
                        s.entry_prices_json, s.tp_prices_json, s.sl_price,
                        s.trap_confidence, s.realized_pnl, s.margin_pnl, s.unrealized_pnl,
                        datetime(s.created_time) as created_time,
                        datetime(s.updated_time) as updated_time
                    FROM signals s
                    WHERE id = ?
                """, (signal_id,))

                signal_row = await cursor.fetchone()

                if not signal_row:
                    print(f"❌ Сигнал #{signal_id} не найден")
                    return

                # ПРАВИЛЬНАЯ РАСПАКОВКА ВСЕХ 23 ПОЛЕЙ
                (signal_id, symbol, direction, status, movement_type,
                 signal_price, swing_low, swing_high,
                 swing_low_time, swing_high_time, price_range, movement_percent,
                 swing_window, klines_count, timeframe,
                 entry_prices_json, tp_prices_json, sl_price,
                 trap_confidence, realized_pnl, margin_pnl, unrealized_pnl,
                 created_time, updated_time) = signal_row

                # Преобразуем JSON поля
                entry_prices = json.loads(entry_prices_json) if entry_prices_json else []
                tp_prices = json.loads(tp_prices_json) if tp_prices_json else []

                # ДАЛЕЕ СТАРЫЙ КОД ДЛЯ ОТОБРАЖЕНИЯ...
                self.clear_screen()
                print(f"{Fore.CYAN}📋 Детали сигнала #{signal_id}{Style.RESET_ALL}")
                print("=" * 80)

                # ОСНОВНАЯ ИНФОРМАЦИЯ С НОВЫМИ ПОЛЯМИ
                print(f"{Fore.YELLOW}Основная информация:{Style.RESET_ALL}")
                print(f"  Символ: {symbol}")
                print(f"  Направление: {self.format_type(direction)}")
                print(f"  Статус: {self.format_status(status)}")
                print(f"  Тип движения: {self.format_movement_type(movement_type)}")
                print(f"  Цена сигнала: {self.format_price(signal_price)}")
                print(f"  Swing Low/High: {self.format_price(swing_low)} / {self.format_price(swing_high)}")

                # НОВЫЕ ПОЛЯ SWING RANGE
                print(f"  Swing Low время: {swing_low_time}")
                print(f"  Swing High время: {swing_high_time}")
                print(f"  Диапазон цены: {self.format_price(price_range)}")
                print(f"  Движение: {movement_percent:.2f}%")
                print(f"  Окно анализа: {swing_window} свечей")
                print(f"  Количество свечей: {klines_count}")
                print(f"  Таймфрейм: {timeframe}")

                print(f"  Уверенность в ловушке: {self.format_trap_confidence(trap_confidence)}")
                print(f"  P&L: {self.format_pnl({'margin_pnl': margin_pnl, 'realized_pnl': realized_pnl})}")
                print(f"  Создан: {created_time}")
                print(f"  Обновлен: {updated_time}")

                # ПОЗИЦИИ (остальной код без изменений)...
                cursor = await conn.execute("""
                    SELECT * FROM positions 
                    WHERE signal_id = ? 
                    ORDER BY entry_index
                """, (signal_id,))
                positions = await cursor.fetchall()

                if positions:
                    print(f"\n{Fore.YELLOW}Позиции:{Style.RESET_ALL}")
                    for pos in positions:
                        print(f"  Вход {pos[2] + 1}: {self.format_price(pos[3])} "
                              f"({pos[4]}) - {pos[5]} USDT")

                # ДВИЖЕНИЯ ЦЕНЫ (остальной код без изменений)...
                cursor = await conn.execute("""
                    SELECT * FROM price_movements 
                    WHERE signal_id = ? 
                    ORDER BY timestamp DESC 
                    LIMIT 10
                """, (signal_id,))
                movements = await cursor.fetchall()

                if movements:
                    print(f"\n{Fore.YELLOW}Последние движения:{Style.RESET_ALL}")
                    for move in movements[:5]:
                        print(f"  {move[4]}: {self.format_price(move[2])} "
                              f"({self.format_movement_type(move[3])})")

                input(f"\n{Fore.GREEN}Нажмите Enter для возврата...{Style.RESET_ALL}")

        except Exception as e:
            logger.error(f"Ошибка отображения деталей сигнала: {e}")
            input(f"\n{Fore.RED}Ошибка: {e}. Нажмите Enter...{Style.RESET_ALL}")

    async def run_monitor(self):
        """Запуск монитора Gandalf"""
        try:
            print(f"{Fore.CYAN}🧙‍♂️ Запуск монитора Gandalf Trading Bot...{Style.RESET_ALL}")
            print("Ctrl+C для выхода")
            print("=" * 80)

            while not self._shutdown:
                try:
                    await self.display_dashboard()

                    # Ждем с проверкой shutdown
                    for i in range(self.settings['refresh_interval']):
                        if self._shutdown:
                            break
                        await asyncio.sleep(1)

                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.error(f"Ошибка в основном цикле монитора: {e}")
                    if not self._shutdown:
                        await asyncio.sleep(5)

        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}🛑 Монитор остановлен пользователем{Style.RESET_ALL}")
        except Exception as e:
            print(f"{Fore.RED}❌ Ошибка: {e}{Style.RESET_ALL}")
        finally:
            print(f"{Fore.GREEN}👋 Монитор завершил работу{Style.RESET_ALL}")

    async def interactive_menu(self):
        """Интерактивное меню монитора"""
        while not self._shutdown:
            try:
                print(f"\n{Fore.CYAN}🧙‍♂️ Меню Gandalf Monitor{Style.RESET_ALL}")
                print("1. 📊 Общий дашборд")
                print("2. 🔍 Детали сигнала")
                print("3. ⚙️ Настройки")
                print("4. 🚪 Выход")
                print("-" * 40)

                choice = input(f"{Fore.YELLOW}Выбор (1-4): {Style.RESET_ALL}").strip()

                if choice == '1':
                    await self.run_monitor()
                elif choice == '2':
                    try:
                        signal_id = int(input("ID сигнала: "))
                        await self.display_signal_details(signal_id)
                    except ValueError:
                        print(f"{Fore.RED}❌ Введите число{Style.RESET_ALL}")
                elif choice == '3':
                    await self.settings_menu()
                elif choice == '4':
                    break
                else:
                    print(f"{Fore.RED}❌ Неверный выбор{Style.RESET_ALL}")

            except KeyboardInterrupt:
                break
            except Exception as e:
                logger.error(f"Ошибка в меню: {e}")

    async def settings_menu(self):
        """Меню настроек"""
        while True:
            print(f"\n{Fore.CYAN}⚙️ Настройки монитора{Style.RESET_ALL}")
            print(f"1. Интервал обновления: {self.settings['refresh_interval']} сек")
            print(f"2. Лимит сигналов: {self.settings['signals_limit']}")
            print("3. Назад")

            choice = input(f"{Fore.YELLOW}Выбор (1-3): {Style.RESET_ALL}").strip()

            if choice == '1':
                try:
                    interval = int(input("Новый интервал (сек): "))
                    if 1 <= interval <= 60:
                        self.settings['refresh_interval'] = interval
                        print(f"{Fore.GREEN}✅ Интервал обновления изменен{Style.RESET_ALL}")
                    else:
                        print(f"{Fore.RED}❌ Интервал должен быть от 1 до 60 секунд{Style.RESET_ALL}")
                except ValueError:
                    print(f"{Fore.RED}❌ Введите число{Style.RESET_ALL}")
            elif choice == '2':
                try:
                    limit = int(input("Новый лимит сигналов: "))
                    if 5 <= limit <= 50:
                        self.settings['signals_limit'] = limit
                        print(f"{Fore.GREEN}✅ Лимит сигналов изменен{Style.RESET_ALL}")
                    else:
                        print(f"{Fore.RED}❌ Лимит должен быть от 5 до 50{Style.RESET_ALL}")
                except ValueError:
                    print(f"{Fore.RED}❌ Введите число{Style.RESET_ALL}")
            elif choice == '3':
                break
            else:
                print(f"{Fore.RED}❌ Неверный выбор{Style.RESET_ALL}")

    def stop(self):
        """Остановка монитора"""
        self._shutdown = True


async def main():
    monitor = GandalfMonitor()

    try:
        await monitor.interactive_menu()
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}🛑 Монитор остановлен пользователем{Style.RESET_ALL}")
    finally:
        monitor.stop()


async def get_active_signals(self):
    """Получение активных сигналов с корректными полями"""
    try:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            cursor = await conn.execute("""
                SELECT 
                    s.id, s.symbol, s.direction, s.signal_price, s.current_price,
                    s.swing_low, s.swing_high, s.movement_percent,
                    s.entry_prices_json, s.tp_prices_json, s.sl_price, 
                    s.status, s.movement_type, s.fib_strategy,
                    s.trend_analysis_json, s.trend_confidence, s.trend_direction,
                    s.ema_trend, s.macd_trend, s.adx_strength, s.market_structure, s.rsi_value,
                    s.trap_confidence, s.realized_pnl, s.margin_pnl, s.unrealized_pnl,
                    s.created_time, s.updated_time, s.calculated_time
                FROM signals s
                WHERE s.status IN ('pending', 'active')
                ORDER BY s.created_time DESC
                LIMIT 50
            """)

            signals = await cursor.fetchall()
            return [dict(signal) for signal in signals]

    except Exception as e:
        logger.error(f"❌ Ошибка получения сигналов: {e}")
        return []


def format_swing_for_monitor(signal_data: Dict) -> str:
    """Компактное форматирование для консольного монитора"""
    swing_low_time = signal_data.get('swing_low_time', 'N/A')
    swing_high_time = signal_data.get('swing_high_time', 'N/A')
    price_range = signal_data.get('price_range', 0)
    movement_percent = signal_data.get('movement_percent', 0)
    timeframe = signal_data.get('timeframe', '15m')

    # Берем только время (часы:минуты) для компактности
    low_time_short = swing_low_time.split(' ')[1] if ' ' in swing_low_time else swing_low_time
    high_time_short = swing_high_time.split(' ')[1] if ' ' in swing_high_time else swing_high_time

    return f"SWING: {timeframe} | Low: {low_time_short} | High: {high_time_short} | Range: {price_range:.2f}p ({movement_percent:.1f}%)"

if __name__ == "__main__":
    # Устанавливаем переменную TERM чтобы избежать предупреждения
    os.environ['TERM'] = os.environ.get('TERM', 'xterm-256color')

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}🛑 Монитор остановлен{Style.RESET_ALL}")
    except Exception as e:
        print(f"{Fore.RED}❌ Критическая ошибка: {e}{Style.RESET_ALL}")