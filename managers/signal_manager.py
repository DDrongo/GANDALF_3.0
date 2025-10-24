# managers/signal_manager.py
import logging
from datetime import datetime, timedelta
from typing import Dict
from core.component import Component

logger = logging.getLogger('gandalf.signal_manager')


class SignalManager(Component):
    def __init__(self, event_bus, database_manager=None, telegram_bot=None):
        super().__init__('signal_manager', True)
        self.event_bus = event_bus
        self.database_manager = database_manager
        self.telegram_bot = telegram_bot
        # Инициализация системы лимитов
        self.last_signal_time = {}
        self.signals_count = {}

    async def _initialize(self) -> bool:
        self.event_bus.subscribe('FIBONACCI_SIGNAL_FOUND', self.handle_new_signal)
        self.logger.info(f"📨 SignalManager подписан на FIBONACCI_SIGNAL_FOUND")

        stats = self.event_bus.get_stats()
        self.logger.info(f"📊 Статистика EventBus в SignalManager: {stats}")
        return True

    async def _start(self) -> None:
        self.logger.info("📨 SignalManager запущен")

    async def _stop(self) -> None:
        self.logger.info("📨 SignalManager остановлен")

    def _is_in_cooldown(self, symbol: str, now: datetime) -> bool:
        """Проверка кулдауна 5 минут между сигналами для символа"""
        if symbol in self.last_signal_time:
            time_diff = (now - self.last_signal_time[symbol]).total_seconds()
            if time_diff < 300:  # 5 минут
                return True
        return False

    def _is_over_limit(self, symbol: str, now: datetime) -> bool:
        """Проверка лимита 12 сигналов в час для символа"""
        current_hour = now.replace(minute=0, second=0, microsecond=0)

        if symbol not in self.signals_count:
            self.signals_count[symbol] = {'count': 0, 'hour': current_hour}
            return False

        if self.signals_count[symbol]['hour'] != current_hour:
            self.signals_count[symbol] = {'count': 0, 'hour': current_hour}
            return False

        if self.signals_count[symbol]['count'] >= 12:
            return True

        return False

    def _update_limits(self, symbol: str, now: datetime):
        """Обновление счетчиков после создания сигнала"""
        self.last_signal_time[symbol] = now

        current_hour = now.replace(minute=0, second=0, microsecond=0)
        if symbol not in self.signals_count:
            self.signals_count[symbol] = {'count': 1, 'hour': current_hour}
        else:
            if self.signals_count[symbol]['hour'] != current_hour:
                self.signals_count[symbol] = {'count': 1, 'hour': current_hour}
            else:
                self.signals_count[symbol]['count'] += 1

    async def handle_new_signal(self, signal_data: Dict):
        """Обработка нового Fibonacci сигнала с проверкой лимитов"""
        try:
            symbol = signal_data['symbol']
            now = datetime.now()

            # 🔥 ПРОВЕРКА ЛИМИТОВ
            if self._is_in_cooldown(symbol, now):
                self.logger.info(f"⏳ Пропускаем {symbol} - кулдаун 5 минут")
                return

            if self._is_over_limit(symbol, now):
                self.logger.info(f"🚫 Пропускаем {symbol} - лимит 12 сигналов в час превышен")
                return

            self.logger.info(f"📨 Получен новый сигнал: {symbol}")

            # Сохраняем в БД
            signal_id = None
            if self.database_manager:
                signal_id = await self.database_manager.save_signal(signal_data)
                self.logger.info(f"💾 Сигнал сохранен в БД: #{signal_id}")

            # Отправляем в Telegram
            if self.telegram_bot and self.telegram_bot.enabled:
                if signal_id:
                    signal_data['id'] = signal_id
                await self.telegram_bot.notify_signal(signal_data)
                self.logger.info(f"📱 Уведомление отправлено в Telegram")

            # ОБНОВЛЯЕМ ЛИМИТЫ
            self._update_limits(symbol, now)

            self.logger.info(f"✅ Сигнал {symbol} полностью обработан")

        except Exception as e:
            self.logger.error(f"❌ Ошибка обработки сигнала: {e}")