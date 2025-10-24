# scripts/db_viewer.py
import sqlite3
import pandas as pd
from datetime import datetime, timedelta
import sys
import os

# Добавляем корневую папку в путь для импортов
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def view_signals(days=1, symbol=None, active_only=False):
    """Просмотр сигналов из базы данных"""
    db_path = 'trading_signals.db'

    if not os.path.exists(db_path):
        print("❌ База данных не найдена!")
        return

    conn = sqlite3.connect(db_path)

    since_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d %H:%M:%S')

    query = """
    SELECT 
        id, symbol, direction, fib_level, 
        current_price, timestamp, is_active
    FROM signals 
    WHERE timestamp > ?
    """
    params = [since_date]

    if symbol:
        query += " AND symbol = ?"
        params.append(symbol)

    if active_only:
        query += " AND is_active = 1"

    query += " ORDER BY timestamp DESC"

    try:
        df = pd.read_sql_query(query, conn, params=params)

        print(f"\n📊 СИГНАЛЫ ЗА ПОСЛЕДНИЕ {days} ДНЕЙ:")
        print(f"Всего сигналов: {len(df)}")

        if len(df) > 0:
            # Форматируем вывод
            display_df = df.copy()
            display_df['timestamp'] = pd.to_datetime(display_df['timestamp']).dt.strftime('%m-%d %H:%M')
            display_df['current_price'] = display_df['current_price'].round(4)

            print(display_df.to_string(index=False))

            # Статистика
            print(f"\n📈 СТАТИСТИКА:")
            print(f"BUY: {len(df[df['direction'] == 'BUY'])}")
            print(f"SELL: {len(df[df['direction'] == 'SELL'])}")
            print(f"Активировано: {len(df[df['is_active'] == 1])}")

            # Последние сигналы по символам
            recent = df.groupby('symbol').first().reset_index()
            print(f"\n🎯 ПОСЛЕДНИЕ СИГНАЛЫ ПО СИМВОЛАМ:")
            for _, row in recent.iterrows():
                status = "✅ АКТИВЕН" if row['is_active'] else "💤 ОЖИДАНИЕ"
                print(f"  {row['symbol']}: {row['direction']} {row['fib_level']} - {status}")

        else:
            print("❌ Нет сигналов за указанный период")

    except Exception as e:
        print(f"❌ Ошибка при чтении БД: {e}")
    finally:
        conn.close()


if __name__ == "__main__":
    # Примеры использования:
    print("=== GANDALF 3.0 - DB VIEWER ===")

    # Все сигналы за последний день
    view_signals(days=1)

    # Только BTCUSDT
    # view_signals(days=1, symbol="BTCUSDT")

    # Только активные сигналы
    # view_signals(days=1, active_only=True)

    # За последнюю неделю
    # view_signals(days=7)