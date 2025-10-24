import asyncio
import logging
import aiosqlite
from typing import Dict, List
from config.settings import Settings

logger = logging.getLogger('gandalf.monitor')

class GandalfMonitor:
    """Мониторинг состояния бота в реальном времени"""

    def __init__(self, bot):
        self.bot = bot
        self.db_path = Settings.DATABASE['path']
        self._shutdown = False

    async def start_monitoring(self):
        """Запуск мониторинга"""
        logger.info("📊 Мониторинг запущен")

        while not self._shutdown:
            try:
                await self._display_status()
                await asyncio.sleep(5)  # Обновление каждые 5 секунд
            except Exception as e:
                logger.error(f"❌ Ошибка мониторинга: {e}")
                await asyncio.sleep(10)

    async def _display_status(self):
        """Отображение статуса системы"""
        try:
            # Получаем статус бота
            bot_status = self.bot.get_status()

            # Получаем статистику из БД
            db_stats = await self._get_database_stats()

            # Формируем отчет
            report = self._format_status_report(bot_status, db_stats)

            # Выводим отчет
            print("\033c", end="")  # Очищаем экран
            print(report)

        except Exception as e:
            logger.error(f"❌ Ошибка отображения статуса: {e}")

    async def _get_database_stats(self) -> Dict:
        """Получение статистики из базы данных"""
        try:
            async with aiosqlite.connect(self.db_path) as conn:
                # Общая статистика
                cursor = await conn.execute("SELECT COUNT(*) FROM signals")
                total_signals = (await cursor.fetchone())[0]

                cursor = await conn.execute("SELECT COUNT(*) FROM signals WHERE status = 'active'")
                active_signals = (await cursor.fetchone())[0]

                cursor = await conn.execute("SELECT COUNT(*) FROM signals WHERE status = 'pending'")
                pending_signals = (await cursor.fetchone())[0]

                cursor = await conn.execute("SELECT COUNT(*) FROM positions WHERE status = 'active'")
                active_positions = (await cursor.fetchone())[0]

                cursor = await conn.execute(
                    "SELECT SUM(margin) FROM positions WHERE status = 'active' AND capital_status = 'real'")
                used_margin = (await cursor.fetchone())[0] or 0

                return {
                    'total_signals': total_signals,
                    'active_signals': active_signals,
                    'pending_signals': pending_signals,
                    'active_positions': active_positions,
                    'used_margin': used_margin
                }

        except Exception as e:
            logger.error(f"❌ Ошибка получения статистики БД: {e}")
            return {}

    def _format_status_report(self, bot_status: Dict, db_stats: Dict) -> str:
        """Форматирование отчета о статусе"""
        report = []
        report.append("🧙‍♂️ GANDALF TRADING BOT 3.0 - МОНИТОРИНГ")
        report.append("=" * 50)

        # Статус бота
        report.append("📊 СТАТУС СИСТЕМЫ:")
        report.append(f"   Бот: {'🟢 ЗАПУЩЕН' if bot_status['bot_running'] else '🔴 ОСТАНОВЛЕН'}")

        # Компоненты
        report.append("   Компоненты:")
        for name, component in bot_status['components'].items():
            status_icon = "🟢" if component['running'] else "🟡" if component['initialized'] else "🔴"
            enabled_icon = "✅" if component['enabled'] else "❌"
            report.append(
                f"     {status_icon} {name}: {enabled_icon} {'Запущен' if component['running'] else 'Инициализирован' if component['initialized'] else 'Выключен'}")

        # Статистика БД
        report.append("")
        report.append("📈 СТАТИСТИКА:")
        report.append(f"   Всего сигналов: {db_stats.get('total_signals', 0)}")
        report.append(f"   Активных сигналов: {db_stats.get('active_signals', 0)}")
        report.append(f"   Ожидающих сигналов: {db_stats.get('pending_signals', 0)}")
        report.append(f"   Активных позиций: {db_stats.get('active_positions', 0)}")
        report.append(f"   Использовано маржи: ${db_stats.get('used_margin', 0):.2f}")

        # Капитал
        capital_component = self.bot.get_component('capital')
        if capital_component:
            capital_status = capital_component.get_status()
            if capital_status['enabled']:
                report.append("")
                report.append("💰 КАПИТАЛ:")
                report.append(f"   Доступно: ${capital_status.get('available_capital', 0):.2f}")
                report.append(f"   Использовано: ${capital_status.get('used_capital', 0):.2f}")
                report.append(
                    f"   Активных сигналов: {capital_status.get('active_signals', 0)}/{capital_status.get('max_signals', 0)}")

        report.append("")
        report.append("🕒 Последнее обновление: " + self._get_current_time())
        report.append("ℹ️  Для выхода: Ctrl+C")

        return "\n".join(report)

    def _get_current_time(self):
        """Получение текущего времени"""
        from datetime import datetime
        return datetime.now().strftime('%H:%M:%S')

    def stop(self):
        """Остановка мониторинга"""
        self._shutdown = True
        logger.info("📊 Мониторинг остановлен")
