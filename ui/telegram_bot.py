import logging
import aiohttp
from core.component import Component
from config.settings import Settings

logger = logging.getLogger('gandalf.telegram')

class TelegramBot(Component):
    """Telegram бот для уведомлений с реальной отправкой сообщений"""

    def __init__(self):
        super().__init__('telegram', Settings.TELEGRAM['enabled'])
        self.bot_token = Settings.TELEGRAM['bot_token']
        self.chat_id = Settings.TELEGRAM['chat_id']
        self.session = None

    async def _initialize(self) -> bool:
        """Инициализация Telegram бота"""
        if not self.enabled:
            self.logger.info("📱 TelegramBot: ВЫКЛЮЧЕН")
            return True

        if not self.bot_token or not self.chat_id:
            self.logger.warning("⚠️ TelegramBot: не указаны bot_token или chat_id")
            self.enabled = False
            return True

        try:
            self.session = aiohttp.ClientSession()

            # Проверяем доступность бота
            url = f"https://api.telegram.org/bot{self.bot_token}/getMe"
            async with self.session.get(url, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('ok'):
                        bot_name = data['result']['first_name']
                        self.logger.info(f"📱 TelegramBot подключен: {bot_name}")
                        return True

            self.logger.error("❌ Не удалось подключиться к Telegram Bot API")
            self.enabled = False
            return True

        except Exception as e:
            self.logger.error(f"❌ Ошибка инициализации TelegramBot: {e}")
            self.enabled = False
            return True

    async def _start(self) -> None:
        """Запуск Telegram бота"""
        if self.enabled:
            self.logger.info("📱 TelegramBot запущен")

    async def _stop(self) -> None:
        """Остановка Telegram бота"""
        if self.session:
            await self.session.close()
        if self.enabled:
            self.logger.info("📱 TelegramBot остановлен")

    async def _send_message(self, text: str) -> bool:
        """Отправка сообщения в Telegram"""
        if not self.enabled:
            return False

        try:
            url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
            payload = {
                'chat_id': self.chat_id,
                'text': text,
                'parse_mode': 'HTML'
            }

            async with self.session.post(url, json=payload, timeout=10) as response:
                result = await response.json()
                if result.get('ok'):
                    return True
                else:
                    logger.error(f"❌ Telegram API ошибка: {result.get('description')}")
                    return False

        except Exception as e:
            logger.error(f"❌ Ошибка отправки Telegram сообщения: {e}")
            return False

    async def notify_signal(self, signal_data: dict) -> bool:
        """Уведомление о новом сигнале"""
        try:
            symbol = signal_data.get('symbol', 'Unknown')
            direction = signal_data.get('direction', 'Unknown')
            price = signal_data.get('current_price', 0)
            signal_id = signal_data.get('id', 'Unknown')
            movement_percent = signal_data.get('movement_percent', 0)

            message = (
                f"🎯 <b>НОВЫЙ СИГНАЛ #{signal_id}</b>\n"
                f"Символ: {symbol}\n"
                f"Направление: {direction}\n"
                f"Цена: {price:.4f}\n"
                f"Движение: {movement_percent:.2f}%\n"
                f"Время: {self._get_current_time()}"
            )

            success = await self._send_message(message)
            if success:
                logger.info(f"📱 Уведомление о сигнале #{signal_id} отправлено")
            return success

        except Exception as e:
            logger.error(f"❌ Ошибка уведомления о сигнале: {e}")
            return False

    async def notify_entry_activation(self, signal_id: int, entry_index: int, price: float, capital_status: str):
        """Уведомление об активации входа"""
        try:
            status_text = "REAL 💰" if capital_status == 'real' else "VIRTUAL ⚡"

            message = (
                f"💼 <b>АКТИВИРОВАН ВХОД</b>\n"
                f"Сигнал: #{signal_id}\n"
                f"Вход: {entry_index + 1}\n"
                f"Цена: {price:.4f}\n"
                f"Статус: {status_text}\n"
                f"Время: {self._get_current_time()}"
            )

            success = await self._send_message(message)
            if success:
                logger.info(f"📱 Уведомление о входе {entry_index + 1} сигнала #{signal_id} отправлено")

        except Exception as e:
            logger.error(f"❌ Ошибка уведомления о активации входа: {e}")

    async def notify_take_profit(self, signal_id: int, tp_index: int, price: float, pnl: float):
        """Уведомление о срабатывании Take Profit"""
        try:
            pnl_text = f"+{pnl:.2f}%" if pnl > 0 else f"{pnl:.2f}%"

            message = (
                f"🎉 <b>TAKE PROFIT АКТИВИРОВАН</b>\n"
                f"Сигнал: #{signal_id}\n"
                f"TP: {tp_index + 1}\n"
                f"Цена: {price:.4f}\n"
                f"P&L: {pnl_text}\n"
                f"Время: {self._get_current_time()}"
            )

            await self._send_message(message)

        except Exception as e:
            logger.error(f"❌ Ошибка уведомления о TP: {e}")

    async def notify_stop_loss(self, signal_id: int, price: float, pnl: float, reason: str):
        """Уведомление о срабатывании Stop Loss"""
        try:
            pnl_text = f"+{pnl:.2f}%" if pnl > 0 else f"{pnl:.2f}%"

            message = (
                f"🛑 <b>STOP LOSS АКТИВИРОВАН</b>\n"
                f"Сигнал: #{signal_id}\n"
                f"Цена: {price:.4f}\n"
                f"P&L: {pnl_text}\n"
                f"Причина: {reason}\n"
                f"Время: {self._get_current_time()}"
            )

            await self._send_message(message)

        except Exception as e:
            logger.error(f"❌ Ошибка уведомления о SL: {e}")

    def _get_current_time(self):
        """Получение текущего времени для уведомлений"""
        from datetime import datetime
        return datetime.now().strftime('%Y-%m-%d %H:%M:%S')
