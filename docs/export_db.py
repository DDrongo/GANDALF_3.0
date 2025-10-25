# export_db.py - ИСПРАВЛЕННАЯ ВЕРСИЯ БЕЗ EMOJI
import aiosqlite
import asyncio
import sys
import os
import config
import re
from typing import List
from datetime import datetime

os.environ['TERM'] = os.environ.get('TERM', 'xterm-256color')


class GandalfDBExporter:
    def __init__(self, db_path: str = config.DATABASE_PATH):
        self.db_path = db_path

    def strip_ansi(self, text: str) -> str:
        """Удаление ANSI escape sequences из строки"""
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        return ansi_escape.sub('', text)

    def get_visible_length(self, text: str) -> int:
        """Получение видимой длины строки (БЕЗ EMOJI)"""
        # Удаляем emoji и ANSI коды
        text = self.strip_ansi(text)
        # Простая фильтрация emoji (можно расширить при необходимости)
        emoji_pattern = re.compile("["
                                u"\U0001F600-\U0001F64F"  # emoticons
                                u"\U0001F300-\U0001F5FF"  # symbols & pictographs
                                u"\U0001F680-\U0001F6FF"  # transport & map symbols
                                u"\U0001F1E0-\U0001F1FF"  # flags (iOS)
                                "]+", flags=re.UNICODE)
        text = emoji_pattern.sub('', text)
        return len(text)

    def create_table(self, headers: List[str], data: List[List[str]]) -> str:
        """Создание таблицы БЕЗ EMOJI"""
        if not data:
            return "Нет данных"

        col_widths = []
        for i in range(len(headers)):
            max_width = len(headers[i])
            for row in data:
                if i < len(row):
                    visible_text = self.strip_ansi(str(row[i]))
                    # Убираем emoji для расчета ширины
                    emoji_pattern = re.compile("["
                                            u"\U0001F600-\U0001F64F"
                                            u"\U0001F300-\U0001F5FF"
                                            u"\U0001F680-\U0001F6FF"
                                            u"\U0001F1E0-\U0001F1FF"
                                            "]+", flags=re.UNICODE)
                    visible_text = emoji_pattern.sub('', visible_text)
                    max_width = max(max_width, len(visible_text))
            col_widths.append(max_width + 2)

        result = []
        top_border = "┌" + "┬".join("─" * width for width in col_widths) + "┐"
        result.append(top_border)

        header_line = "│"
        for i, header in enumerate(headers):
            padding = col_widths[i] - len(header)
            left_padding = padding // 2
            right_padding = padding - left_padding
            centered_header = " " * left_padding + header + " " * right_padding
            header_line += centered_header + "│"
        result.append(header_line)

        separator = "├" + "┼".join("─" * width for width in col_widths) + "┤"
        result.append(separator)

        for row in data:
            row_line = "│"
            for i in range(len(headers)):
                cell = row[i] if i < len(row) else ""
                visible_cell = str(cell)
                padding = col_widths[i] - self.get_visible_length(visible_cell)
                aligned_cell = visible_cell + " " * padding
                row_line += aligned_cell + "│"
            result.append(row_line)

        bottom_border = "└" + "┴".join("─" * width for width in col_widths) + "┘"
        result.append(bottom_border)

        return "\n".join(result)

    async def display_signals_table(self, conn, limit: int = 20):
        """Отображение таблицы сигналов с корректным подсчетом активных входов"""
        cursor = await conn.execute("""
            SELECT 
                s.id, s.symbol, s.direction, s.status, s.movement_type,
                s.signal_price, s.swing_low, s.swing_high,
                s.trap_confidence, s.realized_pnl, s.margin_pnl,
                datetime(s.created_time) as signal_time,
                datetime(s.updated_time) as updated_time,
                COUNT(CASE WHEN p.status = 'active' THEN 1 END) as active_entries
            FROM signals s
            LEFT JOIN positions p ON s.id = p.signal_id
            GROUP BY s.id
            ORDER BY s.id DESC
            LIMIT ?
        """, (limit,))
        signals = await cursor.fetchall()

        table_data = []
        for signal in signals:
            (id, symbol, direction, status, movement_type, signal_price,
             swing_low, swing_high, trap_confidence, realized_pnl, margin_pnl,
             signal_time, updated_time, active_entries) = signal

            # 🔥 ИСПРАВЛЕНИЕ: БЕЗ EMOJI - используем текстовые статусы
            status_text = ""
            if status == 'ACTIVE':
                status_text = 'ACTIVE'
            elif status == 'pending':
                status_text = 'PENDING'
            elif status == 'COMPLETED':
                status_text = 'COMPLETED'
            else:
                status_text = status or 'UNKNOWN'

            # 🔥 ИСПРАВЛЕНИЕ: БЕЗ EMOJI для направления
            dir_text = direction

            # Форматирование времени
            signal_date = signal_time[:10] if signal_time else '-'
            signal_time_only = signal_time[11:19] if signal_time else '-'

            # 🔥 ДОБАВЛЯЕМ: Время обновления
            updated_time_only = updated_time[11:19] if updated_time else '-'

            # 🔥 ИСПРАВЛЕНИЕ: БЕЗ EMOJI для PnL
            pnl_value = margin_pnl or realized_pnl or 0
            pnl_str = f"{pnl_value:+.2f}$"

            # Форматирование ловушки
            trap_str = f"{trap_confidence}%" if trap_confidence and trap_confidence > 0 else "-"

            # 🔥 ИСПРАВЛЕНИЕ: Активные входы теперь считаются корректно
            entries_str = f"{active_entries}/3"

            table_data.append([
                str(id),
                symbol,
                dir_text,
                status_text,
                movement_type or '-',
                f"{signal_price:.6f}",
                entries_str,  # 🔥 Теперь показывает реальное количество активных входов
                trap_str,
                pnl_str,
                signal_time_only,
                updated_time_only,  # 🔥 Добавляем время обновления
                signal_date
            ])

        headers = ["ID", "Symbol", "Direction", "Status", "Movement", "Price", "Entries", "Trap%", "PnL", "Created",
                   "Updated", "Date"]

        print(f"\n📋 СИГНАЛЫ GANDALF (последние {len(signals)}):")
        print(self.create_table(headers, table_data))

    async def show_signal_details(self, conn, signal_id: int):
        """Детали сигнала - с информацией об активированных входах"""
        try:
            cursor = await conn.execute("""
                SELECT 
                    s.id, s.symbol, s.direction, s.status, s.movement_type,
                    s.signal_price, s.swing_low, s.swing_high,
                    s.swing_low_time, s.swing_high_time, s.price_range, s.movement_percent,
                    s.swing_window, s.klines_count, s.timeframe,
                    s.entry_prices_json, s.tp_prices_json, s.sl_price,
                    s.trap_confidence, s.realized_pnl, s.margin_pnl,
                    datetime(s.created_time) as created_time,
                    datetime(s.updated_time) as updated_time
                FROM signals s
                WHERE s.id = ?
            """, (signal_id,))

            signal = await cursor.fetchone()
            if not signal:
                print(f"❌ Сигнал #{signal_id} не найден")
                return

            # Распаковываем данные
            (id, symbol, direction, status, movement_type, signal_price,
             swing_low, swing_high, swing_low_time, swing_high_time, price_range, movement_percent,
             swing_window, klines_count, timeframe,
             entry_prices_json, tp_prices_json, sl_price,
             trap_confidence, realized_pnl, margin_pnl, created_time, updated_time) = signal

            # Парсим JSON данные
            import json
            try:
                entry_prices = json.loads(entry_prices_json) if entry_prices_json else []
                tp_prices = json.loads(tp_prices_json) if tp_prices_json else []
            except:
                entry_prices = []
                tp_prices = []

            # 🔥 ИСПРАВЛЕНИЕ: Получаем позиции с временем активации
            cursor_positions = await conn.execute("""
                SELECT entry_index, entry_price, entry_type, volume, margin, status,
                       datetime(activated_time) as activated_time
                FROM positions 
                WHERE signal_id = ?
                ORDER BY entry_index
            """, (signal_id,))
            positions = await cursor_positions.fetchall()

            print(f"\n📋 ДЕТАЛИ СИГНАЛА GANDALF #{signal_id}")
            print("=" * 60)
            print(f"{'Symbol':<15}: {symbol}")
            print(f"{'Direction':<15}: {direction}")
            print(f"{'Status':<15}: {status}")
            print(f"{'Movement Type':<15}: {movement_type or 'N/A'}")
            print(f"{'Trap Confidence':<15}: {trap_confidence or 0}%")
            print(f"{'Created':<15}: {created_time or '-'}")
            print(f"{'Updated':<15}: {updated_time or '-'}")

            print(f"\n🎯 ЦЕНЫ:")
            print(f"{'Signal Price':<15}: {signal_price:.8f}")
            print(f"{'Swing Low':<15}: {swing_low:.8f}")
            print(f"{'Swing High':<15}: {swing_high:.8f}")
            print(f"{'Stop Loss':<15}: {sl_price:.8f}")

            # 🔥 ДОБАВЛЯЕМ: SWING RANGE ДЕТАЛИ
            print(f"\n🎯 SWING RANGE ДЕТАЛИ:")
            print(f"{'Период анализа':<18}: {timeframe or '15m'} (последние {klines_count or 50} свечей)")
            print(f"{'Swing Low время':<18}: {swing_low_time or 'N/A'}")
            print(f"{'Swing High время':<18}: {swing_high_time or 'N/A'}")
            print(f"{'Диапазон движения':<18}: {price_range or 0:.4f} пунктов ({movement_percent or 0:.2f}%)")
            print(f"{'Окно поиска':<18}: {swing_window or 5} свечей в обе стороны")

            print(f"\n🎯 FIBONACCI УРОВНИ:")
            if entry_prices:
                for i, price in enumerate(entry_prices[:3]):
                    # 🔥 ИСПРАВЛЕНИЕ: Показываем статус активации для каждого входа
                    activated_info = "❌ НЕ АКТИВИРОВАН"
                    activation_time = ""

                    # Ищем активированную позицию для этого входа
                    for pos in positions:
                        entry_idx, entry_price, entry_type, volume, margin, pos_status, activated_time = pos
                        if entry_idx == i and pos_status == 'active':
                            activated_info = "✅ АКТИВИРОВАН"
                            activation_time = f" ({activated_time[11:19]})" if activated_time else ""
                            break

                    print(f"  Entry {i + 1}: {price:.8f} {activated_info}{activation_time}")
            else:
                print("  Нет данных об входах")

            if tp_prices:
                for i, price in enumerate(tp_prices[:3]):
                    print(f"  TP {i + 1}: {price:.8f}")
            else:
                print("  Нет данных о TP")

            print(f"\n💰 ФИНАНСЫ:")
            print(f"{'Realized PnL':<15}: {realized_pnl or 0:+.2f}%")
            print(f"{'Margin PnL':<15}: ${margin_pnl or 0:+.2f}")

            if positions:
                print(f"\n📊 ПОЗИЦИИ:")
                total_margin = 0
                total_volume = 0
                active_count = 0

                for pos in positions:
                    entry_index, entry_price, entry_type, volume, margin, pos_status, activated_time = pos
                    status_icon = "✅" if pos_status == 'active' else "❌"
                    time_str = activated_time[11:19] if activated_time else 'N/A'

                    print(f"  {status_icon} Entry {entry_index + 1}: {entry_price:.8f} "
                          f"({entry_type}) - ${margin:.2f} margin - {pos_status} - {time_str}")

                    if pos_status == 'active':
                        total_margin += margin
                        total_volume += volume
                        active_count += 1

                print(
                    f"  ИТОГО: {active_count} активных позиций, ${total_margin:.2f} margin, ${total_volume:.2f} volume")

            # Получаем историю движений
            cursor_movements = await conn.execute("""
                SELECT price, movement_type, timestamp
                FROM price_movements 
                WHERE signal_id = ?
                ORDER BY timestamp DESC
                LIMIT 5
            """, (signal_id,))
            movements = await cursor_movements.fetchall()

            if movements:
                print(f"\n📈 ПОСЛЕДНИЕ ДВИЖЕНИЯ:")
                for move in movements:
                    price, move_type, timestamp = move
                    print(f"  {timestamp[11:19]}: {price:.8f} ({move_type})")

        except Exception as e:
            print(f"❌ Ошибка получения деталей сигнала: {e}")
            import traceback
            print(traceback.format_exc())

    async def export_positions_report(self, conn):
        """Экспорт отчета по позициям БЕЗ EMOJI"""
        cursor = await conn.execute("""
            SELECT 
                s.id, s.symbol, s.direction, s.status,
                p.entry_index, p.entry_price, p.entry_type, p.volume, p.margin, p.status,
                datetime(p.activated_time) as activated_time
            FROM positions p
            JOIN signals s ON p.signal_id = s.id
            ORDER BY s.id DESC, p.entry_index
            LIMIT 50
        """)
        positions = await cursor.fetchall()

        if not positions:
            print("❌ Нет данных о позициях")
            return

        table_data = []
        for pos in positions:
            (signal_id, symbol, direction, signal_status, entry_index,
             entry_price, entry_type, volume, margin, pos_status, activated_time) = pos

            table_data.append([
                str(signal_id),
                symbol,
                direction,
                f"Entry {entry_index + 1}",
                f"{entry_price:.8f}",
                entry_type,
                f"${margin:.2f}",
                f"${volume:.2f}",
                pos_status,
                activated_time[11:19] if activated_time else '-'
            ])

        headers = ["SignalID", "Symbol", "Dir", "Entry", "Price", "Type", "Margin", "Volume", "Status", "Time"]

        print(f"\n💼 ОТЧЕТ ПО ПОЗИЦИЯМ ({len(positions)} записей):")
        print(self.create_table(headers, table_data))

    async def export_movements_report(self, conn, limit: int = 20):
        """Экспорт отчета по движениям цены БЕЗ EMOJI"""
        cursor = await conn.execute("""
            SELECT 
                s.id, s.symbol, s.direction,
                pm.price, pm.movement_type, pm.timestamp
            FROM price_movements pm
            JOIN signals s ON pm.signal_id = s.id
            ORDER BY pm.timestamp DESC
            LIMIT ?
        """, (limit,))
        movements = await cursor.fetchall()

        if not movements:
            print("❌ Нет данных о движениях цены")
            return

        table_data = []
        for move in movements:
            signal_id, symbol, direction, price, movement_type, timestamp = move

            # 🔥 ИСПРАВЛЕНИЕ: БЕЗ EMOJI для типа движения
            move_text = movement_type

            table_data.append([
                str(signal_id),
                symbol,
                direction,
                move_text,
                f"{price:.8f}",
                timestamp[11:19] if timestamp else '-',
                timestamp[:10] if timestamp else '-'
            ])

        headers = ["SignalID", "Symbol", "Dir", "Movement", "Price", "Time", "Date"]

        print(f"\n📊 ОТЧЕТ ПО ДВИЖЕНИЯМ ЦЕНЫ ({len(movements)} записей):")
        print(self.create_table(headers, table_data))

    async def database_stats(self, conn):
        """Статистика базы данных С УЧЕТОМ КАПИТАЛА"""
        print(f"\n📊 СТАТИСТИКА БАЗЫ ДАННЫХ GANDALF")
        print("=" * 50)

        # Общая статистика
        cursor = await conn.execute("SELECT COUNT(*) FROM signals")
        total_signals = (await cursor.fetchone())[0]

        cursor = await conn.execute("SELECT COUNT(*) FROM signals WHERE status = 'active'")
        active_signals = (await cursor.fetchone())[0]

        cursor = await conn.execute("SELECT COUNT(*) FROM signals WHERE status = 'pending'")
        pending_signals = (await cursor.fetchone())[0]

        cursor = await conn.execute("SELECT COUNT(*) FROM signals WHERE status IN ('completed', 'closed', 'done')")
        completed_signals = (await cursor.fetchone())[0]

        cursor = await conn.execute("SELECT COUNT(*) FROM signals WHERE status = 'expired'")
        expired_signals = (await cursor.fetchone())[0]

        cursor = await conn.execute("SELECT COUNT(*) FROM positions")
        total_positions = (await cursor.fetchone())[0]

        cursor = await conn.execute("SELECT COUNT(*) FROM price_movements")
        total_movements = (await cursor.fetchone())[0]

        # Статистика по направлениям
        cursor = await conn.execute("SELECT direction, COUNT(*) FROM signals GROUP BY direction")
        direction_stats = await cursor.fetchall()

        # Статистика по типам движения
        cursor = await conn.execute(
            "SELECT movement_type, COUNT(*) FROM signals WHERE movement_type IS NOT NULL GROUP BY movement_type")
        movement_stats = await cursor.fetchall()

        # PnL статистика
        cursor = await conn.execute("SELECT SUM(margin_pnl) FROM signals WHERE margin_pnl IS NOT NULL")
        total_pnl = (await cursor.fetchone())[0] or 0

        cursor = await conn.execute("SELECT COUNT(*) FROM signals WHERE margin_pnl > 0")
        profitable_signals = (await cursor.fetchone())[0]

        cursor = await conn.execute("SELECT COUNT(*) FROM signals WHERE margin_pnl < 0")
        losing_signals = (await cursor.fetchone())[0]

        # ✅ СТАТИСТИКА ПО КАПИТАЛУ
        cursor = await conn.execute("""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN capital_status = 'reserved' THEN 1 ELSE 0 END) as reserved,
                SUM(CASE WHEN capital_status = 'available' THEN 1 ELSE 0 END) as available,
                SUM(CASE WHEN capital_status = 'no_capital' THEN 1 ELSE 0 END) as no_capital,
                SUM(CASE WHEN capital_status IS NULL THEN 1 ELSE 0 END) as unknown,
                SUM(COALESCE(capital_pnl, 0)) as total_capital_pnl
            FROM signals
        """)
        capital_stats = await cursor.fetchone()

        # Статистика по активным позициям
        cursor = await conn.execute("""
            SELECT COUNT(*) FROM positions WHERE status = 'active'
        """)
        active_positions = (await cursor.fetchone())[0]

        # Статистика по Fibonacci стратегиям
        cursor = await conn.execute("""
            SELECT fib_strategy, COUNT(*) FROM signals 
            WHERE fib_strategy IS NOT NULL 
            GROUP BY fib_strategy
        """)
        fib_strategies = await cursor.fetchall()

        print(f"📈 Общая статистика:")
        print(f"   Всего сигналов: {total_signals}")
        print(f"   Активных сигналов: {active_signals}")
        print(f"   Ожидающих сигналов: {pending_signals}")
        print(f"   Завершенных сигналов: {completed_signals}")
        print(f"   Просроченных сигналов: {expired_signals}")
        print(f"   Всего позиций: {total_positions}")
        print(f"   Активных позиций: {active_positions}")
        print(f"   Записей движений: {total_movements}")

        print(f"\n🎯 Направления торговли:")
        for direction, count in direction_stats:
            direction_icon = "📈" if direction == "BUY" else "📉"
            print(f"   {direction_icon} {direction}: {count}")

        if movement_stats:
            print(f"\n📊 Типы движения:")
            for move_type, count in movement_stats:
                move_icon = "🐢" if move_type == "GRADUAL" else "⚡" if move_type == "ABRUPT" else "🕷️"
                print(f"   {move_icon} {move_type}: {count}")

        if fib_strategies:
            print(f"\n📐 Fibonacci стратегии:")
            for strategy, count in fib_strategies:
                strategy_icon = "⚖️" if strategy == "BALANCED" else "🎯" if strategy == "AGGRESSIVE" else "🛡️"
                print(f"   {strategy_icon} {strategy}: {count}")

        print(f"\n💰 Финансовая статистика:")
        pnl_icon = "🟢" if total_pnl > 0 else "🔴" if total_pnl < 0 else "⚪"
        print(f"   {pnl_icon} Общий PnL: ${total_pnl:+.2f}")
        print(f"   🟢 Прибыльных сигналов: {profitable_signals}")
        print(f"   🔴 Убыточных сигналов: {losing_signals}")

        if profitable_signals + losing_signals > 0:
            win_rate = (profitable_signals / (profitable_signals + losing_signals)) * 100
            win_rate_icon = "🎯" if win_rate > 60 else "📊" if win_rate > 40 else "⚠️"
            print(f"   {win_rate_icon} Win Rate: {win_rate:.1f}%")

        # ✅ ВЫВОД СТАТИСТИКИ КАПИТАЛА
        if capital_stats:
            total, reserved, available, no_capital, unknown, total_capital_pnl = capital_stats
            print(f"\n💼 СТАТИСТИКА КАПИТАЛА:")
            print(f"   📊 Всего сигналов: {total}")
            print(f"   🔒 С зарезервированным капиталом: {reserved}")
            print(f"   ✅ Доступно для торговли: {available}")
            print(f"   ❌ Без капитала: {no_capital}")
            if unknown > 0:
                print(f"   ❓ Неизвестный статус: {unknown}")

            capital_pnl_icon = "🟢" if total_capital_pnl > 0 else "🔴" if total_capital_pnl < 0 else "⚪"
            print(f"   {capital_pnl_icon} Общий PnL капитала: ${total_capital_pnl:+.2f}")

            # Расчет эффективности капитала
            if reserved > 0:
                avg_pnl_per_reserved = total_capital_pnl / reserved
                efficiency_icon = "🚀" if avg_pnl_per_reserved > 0 else "📉"
                print(f"   {efficiency_icon} Средний PnL на сигнал: ${avg_pnl_per_reserved:+.2f}")

        # Статистика по времени
        cursor = await conn.execute("""
            SELECT 
                datetime(created_time) as created,
                datetime(updated_time) as updated
            FROM signals 
            ORDER BY created_time DESC 
            LIMIT 1
        """)
        last_signal = await cursor.fetchone()

        if last_signal:
            created, updated = last_signal
            print(f"\n⏰ Временная статистика:")
            print(f"   📅 Последний сигнал создан: {created}")
            print(f"   🔄 Последнее обновление: {updated}")

        # Статистика по символам
        cursor = await conn.execute("""
            SELECT symbol, COUNT(*) as count 
            FROM signals 
            GROUP BY symbol 
            ORDER BY count DESC 
            LIMIT 10
        """)
        top_symbols = await cursor.fetchall()

        if top_symbols:
            print(f"\n🏆 Топ символов:")
            for i, (symbol, count) in enumerate(top_symbols, 1):
                medal = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else "🔸"
                print(f"   {medal} {symbol}: {count} сигналов")

        # Статистика по трендам
        cursor = await conn.execute("""
            SELECT trend_direction, COUNT(*) 
            FROM signals 
            WHERE trend_direction IS NOT NULL 
            GROUP BY trend_direction
        """)
        trend_stats = await cursor.fetchall()

        if trend_stats:
            print(f"\n📈 Статистика трендов:")
            for trend, count in trend_stats:
                trend_icon = "📈" if trend == "BULLISH" else "📉" if trend == "BEARISH" else "➡️"
                print(f"   {trend_icon} {trend}: {count}")

        # Статистика по ловушкам
        cursor = await conn.execute("""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN trap_confidence > 70 THEN 1 ELSE 0 END) as high_confidence,
                SUM(CASE WHEN trap_confidence BETWEEN 40 AND 70 THEN 1 ELSE 0 END) as medium_confidence,
                SUM(CASE WHEN trap_confidence < 40 AND trap_confidence > 0 THEN 1 ELSE 0 END) as low_confidence
            FROM signals 
            WHERE trap_confidence IS NOT NULL AND trap_confidence > 0
        """)
        trap_stats = await cursor.fetchone()

        if trap_stats and trap_stats[0] > 0:
            total_traps, high_conf, medium_conf, low_conf = trap_stats
            print(f"\n🕷️ Статистика ловушек:")
            print(f"   🎯 Всего ловушек обнаружено: {total_traps}")
            print(f"   🔴 Высокая уверенность (>70%): {high_conf}")
            print(f"   🟡 Средняя уверенность (40-70%): {medium_conf}")
            print(f"   🟢 Низкая уверенность (<40%): {low_conf}")

        print(f"\n{'=' * 50}")
        print(f"✅ СТАТИСТИКА ЗАВЕРШЕНА")
        print(f"{'=' * 50}")

    async def interactive_menu(self, conn):
        """Интерактивное меню экспорта"""
        while True:
            print(f"\n🧙‍♂️ GANDALF DB EXPORTER")
            print("=" * 50)
            print("1. 📋 Таблица сигналов")
            print("2. 🔍 Детали сигнала")
            print("3. 💼 Отчет по позициям")
            print("4. 📊 Отчет по движениям")
            print("5. 📈 Статистика БД")
            print("6. 💾 Экспорт в TXT файл")
            print("7. 🚪 Выход")
            print("-" * 50)

            choice = input("Выбор (1-7): ").strip()

            if choice == '1':
                try:
                    limit = int(input("Лимит (по умолчанию 20): ") or "20")
                    await self.display_signals_table(conn, limit)
                except ValueError:
                    print("❌ Введите число")
            elif choice == '2':
                try:
                    signal_id = int(input("ID сигнала: "))
                    await self.show_signal_details(conn, signal_id)
                except ValueError:
                    print("❌ Введите число")
            elif choice == '3':
                await self.export_positions_report(conn)
            elif choice == '4':
                try:
                    limit = int(input("Лимит (по умолчанию 20): ") or "20")
                    await self.export_movements_report(conn, limit)
                except ValueError:
                    print("❌ Введите число")
            elif choice == '5':
                await self.database_stats(conn)
            elif choice == '6':
                await self.export_to_file(conn)
            elif choice == '7':
                break
            else:
                print("❌ Неверный выбор")

    async def export_to_file(self, conn):
        """Экспорт данных в файл"""
        try:
            filename = f"gandalf_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"

            with open(filename, 'w', encoding='utf-8') as f:
                # Перенаправляем вывод в файл
                import sys
                original_stdout = sys.stdout
                sys.stdout = f

                try:
                    print("GANDALF TRADING BOT - ЭКСПОРТ ДАННЫХ")
                    print("=" * 50)
                    print(f"Время экспорта: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                    print()

                    # Экспортируем основные данные
                    await self.database_stats(conn)
                    print()
                    await self.display_signals_table(conn, 50)
                    print()
                    await self.export_positions_report(conn)

                finally:
                    sys.stdout = original_stdout

            print(f"✅ Данные экспортированы в файл: {filename}")

        except Exception as e:
            print(f"❌ Ошибка экспорта в файл: {e}")

    async def export_database(self):
        """Основная функция экспорта"""
        async with aiosqlite.connect(self.db_path) as conn:
            print("=" * 60)
            print("🧙‍♂️ GANDALF TRADING BOT - ЭКСПОРТ БАЗЫ ДАННЫХ")
            print("=" * 60)

            # Проверяем существование таблиц
            cursor = await conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = await cursor.fetchall()

            if not tables:
                print("❌ База данных пуста или не существует")
                return

            print(f"✅ Найдено таблиц: {len(tables)}")
            for table in tables:
                print(f"   - {table[0]}")

            await self.interactive_menu(conn)


async def main():
    db_path = config.DATABASE_PATH
    if len(sys.argv) > 1:
        db_path = sys.argv[1]

    exporter = GandalfDBExporter(db_path)

    try:
        await exporter.export_database()
    except KeyboardInterrupt:
        print("\n👋 Выход")
    except Exception as e:
        print(f"❌ Ошибка: {e}")


if __name__ == "__main__":
    asyncio.run(main())