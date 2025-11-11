import aiohttp
import asyncio
import hashlib
from typing import Dict, List, Optional, Any, Set
from datetime import datetime
from core.event_bus import Event, EventType, event_bus
from utils.logger import get_module_logger

logger = get_module_logger(__name__)


class TelegramManager:
    def __init__(self, config):
        self.config = config
        self.session: Optional[aiohttp.ClientSession] = None
        self._message_queue = asyncio.Queue()
        self._processing_task = None
        self._sent_notifications: Set[str] = set()
        self._active_signals: Dict[str, datetime] = {}
        self.is_initialized = False
        self.rate_limit_count = 0

        # 🆕 ПАМЯТЬ ДЛЯ ДЕДУПЛИКАЦИИ СОБЫТИЙ
        self._processed_events: Set[str] = set()

    async def initialize(self):
        """Инициализация Telegram менеджера"""
        if not self.config.telegram_enabled:
            logger.info("📱 Telegram уведомления отключены в конфигурации")
            return True

        try:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=self.config.telegram_timeout)
            )

            self._processing_task = asyncio.create_task(self._process_message_queue())
            self._register_event_handlers()

            await self._send_telegram_message(
                "🤖 <b>Gandalf Trading Bot запущен</b>\n"
                f"⏰ {datetime.now().strftime('%H:%M:%S')}\n"
                f"🎯 Режим: {self.config.operation_mode.value}\n"
                f"📊 Пресет: {self.config.trading_preset.value}"
            )

            self.is_initialized = True
            logger.info(f"✅ Telegram Manager инициализирован (timeout: {self.config.telegram_timeout}s)")
            return True

        except Exception as e:
            logger.error(f"❌ Ошибка инициализации Telegram Manager: {e}")
            return False

    def _register_event_handlers(self):
        """🎯 РЕГИСТРАЦИЯ ОБРАБОТЧИКОВ С ДЕДУПЛИКАЦИЕЙ"""
        if not self.config.telegram_enabled:
            return

        try:
            event_bus.subscribe(EventType.SIGNAL_CREATED, self._handle_signal_created)
            event_bus.subscribe(EventType.POSITION_OPENED, self._handle_position_opened)
            event_bus.subscribe(EventType.POSITION_CLOSED, self._handle_position_closed)
            event_bus.subscribe(EventType.ERROR, self._handle_error)

            logger.info("✅ Telegram обработчики зарегистрированы с дедупликацией")

        except Exception as e:
            logger.error(f"❌ Ошибка регистрации обработчиков: {e}")

    async def _process_message_queue(self):
        """Обработка очереди сообщений с дедупликацией"""
        last_message_time = 0
        min_interval = self.config.telegram_message_interval

        while True:
            try:
                message_data = await self._message_queue.get()

                message_hash = self._get_message_hash(message_data)
                if message_hash in self._sent_notifications:
                    self._message_queue.task_done()
                    continue

                current_time = asyncio.get_event_loop().time()
                time_since_last = current_time - last_message_time

                if time_since_last < min_interval:
                    await asyncio.sleep(min_interval - time_since_last)

                success = await self._send_telegram_message(message_data['message'])

                if success:
                    self._sent_notifications.add(message_hash)
                    last_message_time = asyncio.get_event_loop().time()

                self._message_queue.task_done()
                await asyncio.sleep(0.5)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"❌ Ошибка обработки очереди: {e}")
                await asyncio.sleep(2)

    def _get_message_hash(self, message_data: Dict) -> str:
        """🎯 СОЗДАНИЕ ХЕША ДЛЯ ДЕДУПЛИКАЦИИ"""
        key_parts = []

        if 'signal_id' in message_data:
            key_parts.append(f"signal_{message_data['signal_id']}")
        if 'symbol' in message_data:
            key_parts.append(message_data['symbol'])
        if 'entry_index' in message_data:
            key_parts.append(f"entry_{message_data['entry_index']}")
        if 'event_type' in message_data:
            key_parts.append(message_data['event_type'])

        key_string = "_".join(str(part) for part in key_parts)
        return hashlib.md5(key_string.encode()).hexdigest()

    async def _handle_signal_created(self, event: Event):
        """🎯 ОБРАБОТКА СОЗДАНИЯ СИГНАЛА С ДЕДУПЛИКАЦИЕЙ"""
        if not self.config.notify_signals:
            return

        try:
            # 🆕 ПРОВЕРКА ДУБЛИКАТА СОБЫТИЯ
            event_hash = self._get_event_hash(event)
            if event_hash in self._processed_events:
                logger.debug(f"📱 Пропуск дубликата события: {event_hash}")
                return
            self._processed_events.add(event_hash)

            data = event.data
            setup = data.get('setup')

            if not setup:
                logger.error("❌ В событии SIGNAL_CREATED отсутствует setup")
                return

            signal_id = data.get('signal_id', getattr(setup, 'id', 0))
            symbol = getattr(setup, 'symbol', 'UNKNOWN')

            # 🆕 ПРОВЕРКА ДУБЛИКАТА СИГНАЛА В ПАМЯТИ
            signal_key = f"signal_{signal_id}_{symbol}"
            if signal_key in self._active_signals:
                logger.debug(f"📱 Сигнал {signal_key} уже активен, пропускаем")
                return

            self._active_signals[signal_key] = datetime.now()

            message = self._format_signal_message(data)

            message_data = {
                'message': message,
                'signal_id': signal_id,
                'symbol': symbol,
                'event_type': 'signal_created'
            }

            await self._message_queue.put(message_data)
            logger.info(f"📱 Telegram: сигнал {symbol} добавлен в очередь")

        except Exception as e:
            logger.error(f"❌ Ошибка обработки сигнала: {e}")

    def _get_event_hash(self, event: Event) -> str:
        """🎯 СОЗДАНИЕ ХЕША ДЛЯ ДЕДУПЛИКАЦИИ СОБЫТИЙ"""
        data = event.data
        key_parts = [
            f"type_{event.event_type.value}",
            f"source_{event.source}",
            f"symbol_{data.get('symbol', 'unknown')}",
            f"signal_{data.get('signal_id', 0)}"
        ]

        if 'entry_index' in data:
            key_parts.append(f"entry_{data['entry_index']}")

        key_string = "_".join(str(part) for part in key_parts)
        return hashlib.md5(key_string.encode()).hexdigest()

    async def _handle_position_opened(self, event: Event):
        """🎯 ОБРАБОТКА ОТКРЫТИЯ ПОЗИЦИИ С ДЕДУПЛИКАЦИЕЙ"""
        if not self.config.notify_entries:
            return

        try:
            # 🆕 ПРОВЕРКА ДУБЛИКАТА СОБЫТИЯ
            event_hash = self._get_event_hash(event)
            if event_hash in self._processed_events:
                logger.debug(f"📱 Пропуск дубликата события открытия: {event_hash}")
                return
            self._processed_events.add(event_hash)

            data = event.data
            symbol = data['symbol']
            entry_index = data.get('entry_index', 0)
            signal_id = data.get('signal_id', 0)

            entry_key = f"entry_{signal_id}_{symbol}_{entry_index}"
            if entry_key in self._sent_notifications:
                logger.debug(f"📱 Уведомление о входе {entry_key} уже отправлено")
                return

            message = self._format_position_opened_message(data)

            message_data = {
                'message': message,
                'signal_id': signal_id,
                'symbol': symbol,
                'entry_index': entry_index,
                'event_type': 'position_opened'
            }

            await self._message_queue.put(message_data)
            logger.info(f"📱 Telegram: вход #{entry_index + 1} {symbol} добавлен в очередь")

        except Exception as e:
            logger.error(f"❌ Ошибка обработки открытия позиции: {e}")

    async def _handle_position_closed(self, event: Event):
        """🎯 ОБРАБОТКА ЗАКРЫТИЯ ПОЗИЦИИ С ДЕДУПЛИКАЦИЕЙ"""
        if not self.config.notify_tp_sl:
            return

        try:
            # 🆕 ПРОВЕРКА ДУБЛИКАТА СОБЫТИЯ
            event_hash = self._get_event_hash(event)
            if event_hash in self._processed_events:
                logger.debug(f"📱 Пропуск дубликата события закрытия: {event_hash}")
                return
            self._processed_events.add(event_hash)

            data = event.data
            symbol = data['symbol']
            entry_index = data.get('entry_index', 0)
            signal_id = data.get('signal_id', 0)
            reason = data['reason']

            message = self._format_position_closed_message(data)

            message_data = {
                'message': message,
                'signal_id': signal_id,
                'symbol': symbol,
                'entry_index': entry_index,
                'event_type': 'position_closed'
            }

            await self._message_queue.put(message_data)

            if entry_index == 2:
                signal_key = f"signal_{signal_id}_{symbol}"
                self._active_signals.pop(signal_key, None)

            logger.info(f"📱 Telegram: закрытие #{entry_index + 1} {symbol} добавлено в очередь")

        except Exception as e:
            logger.error(f"❌ Ошибка обработки закрытия позиции: {e}")

    async def _handle_error(self, event: Event):
        """🎯 ОБРАБОТКА ОШИБОК С ДЕДУПЛИКАЦИЕЙ"""
        if not self.config.notify_errors:
            return

        try:
            # 🆕 ПРОВЕРКА ДУБЛИКАТА СОБЫТИЯ
            event_hash = self._get_event_hash(event)
            if event_hash in self._processed_events:
                return
            self._processed_events.add(event_hash)

            data = event.data
            error_msg = data.get('message', 'Unknown error')
            source = data.get('source', 'unknown')

            if any(ignore in error_msg.lower() for ignore in ['timeout', 'connection', 'rate limit']):
                return

            message = f"🚨 <b>Ошибка:</b> {source}\n❌ {error_msg[:100]}..."

            message_data = {
                'message': message,
                'event_type': 'error'
            }

            await self._message_queue.put(message_data)

        except Exception as e:
            logger.error(f"❌ Ошибка обработки ошибки: {e}")

    def _format_signal_message(self, data: Dict) -> str:
        """🎯 ФОРМАТИРОВАНИЕ СООБЩЕНИЯ О СИГНАЛЕ С КЛИКАБЕЛЬНЫМИ ЦЕНАМИ"""
        setup = data.get('setup', {})

        symbol = getattr(setup, 'symbol', data.get('symbol', 'UNKNOWN'))
        direction = getattr(setup, 'direction', data.get('direction', 'UNKNOWN')).upper()
        signal_id = data.get('signal_id', getattr(setup, 'id', 'N/A'))
        current_price = getattr(setup, 'current_price', data.get('current_price', 0))

        entry_prices = data.get('entry_prices', getattr(setup, 'entry_prices', []))
        tp_prices = data.get('tp_prices', getattr(setup, 'tp_prices', []))
        sl_price = data.get('sl_price', getattr(setup, 'sl_price', 0))

        direction_emoji = "🔻" if direction == "SHORT" else "🚀"

        # 🆕 КЛИКАБЕЛЬНЫЕ ЦЕНЫ В ФОРМАТЕ ДЛЯ КОПИРОВАНИЯ
        message = [
            f"{direction_emoji} <b>НОВЫЙ СИГНАЛ</b> {direction_emoji}",
            f"",
            f"🆔 <b>ID:</b> <code>#{signal_id}</code>",
            f"📊 <b>Symbol:</b> <code>{symbol}</code>",
            f"🎯 <b>Direction:</b> {direction}",
            f"💰 <b>Current:</b> <code>${current_price:.6f}</code>",
            f""
        ]

        if entry_prices:
            message.append(f"🎯 <b>Entry Points:</b>")
            for i, price in enumerate(entry_prices[:3]):
                message.append(f"  #{i + 1}: <code>${price:.6f}</code>")

        message.extend([
            f"",
            f"🎯 <b>Take Profit:</b>"
        ])

        if tp_prices:
            for i, tp in enumerate(tp_prices[:3]):
                message.append(f"  TP#{i + 1}: <code>${tp:.6f}</code>")
        else:
            message.append(f"  TP: не установлен")

        message.extend([
            f"🛑 <b>Stop Loss:</b> <code>${sl_price:.6f}</code>",
            f"",
            f"⏰ {datetime.now().strftime('%H:%M:%S')}",
            f"<code>#{direction} #{symbol.replace('USDT', '')}</code>"
        ])

        return "\n".join(message)

    def _format_position_opened_message(self, data: Dict) -> str:
        """🎯 ФОРМАТИРОВАНИЕ СООБЩЕНИЯ ОБ ОТКРЫТИИ ПОЗИЦИИ С КЛИКАБЕЛЬНЫМИ ЦЕНАМИ"""
        symbol = data['symbol']
        entry_index = data.get('entry_index', 0)
        entry_price = data['entry_price']
        entry_capital = data.get('entry_capital', 0)
        take_profit = data.get('take_profit', 0)
        stop_loss = data.get('stop_loss', 0)
        signal_id = data.get('signal_id', 'N/A')

        return f"""
✅ <b>ORDER ACTIVATED</b>

🆔 <code>#{signal_id}</code> | <code>#{entry_index + 1}</code>
📊 <code>{symbol}</code>
💰 <code>${entry_price:.6f}</code>
💵 <code>${entry_capital:.2f}</code>
🎯 TP: <code>${take_profit:.6f}</code>
🛑 SL: <code>${stop_loss:.6f}</code>

⏰ {datetime.now().strftime('%H:%M:%S')}
<code>#Entry #{symbol}</code>
""".strip()

    def _format_position_closed_message(self, data: Dict) -> str:
        """🎯 ФОРМАТИРОВАНИЕ СООБЩЕНИЯ О ЗАКРЫТИИ ПОЗИЦИИ С КЛИКАБЕЛЬНЫМИ ЦЕНАМИ"""
        symbol = data['symbol']
        direction = data['direction']
        entry_price = data['entry_price']
        exit_price = data['exit_price']
        pnl = data['pnl']
        pnl_percent = data['pnl_percent']
        reason = data['reason']
        entry_index = data.get('entry_index', 0)
        signal_id = data.get('signal_id', 'N/A')

        emoji = "🎯" if reason == 'take_profit' else "🛑"
        result_type = "TP" if reason == 'take_profit' else "SL"

        return f"""
{emoji} <b>POSITION CLOSED</b>

🆔 <code>#{signal_id}</code> | <code>#{entry_index + 1}</code>
📊 <code>{symbol}</code> | {direction.upper()}
💰 Entry: <code>${entry_price:.6f}</code>
💵 Exit: <code>${exit_price:.6f}</code>
📊 PnL: <code>${pnl:+.2f}</code> (<code>{pnl_percent:+.2f}%</code>)
📋 Reason: {result_type}

⏰ {datetime.now().strftime('%H:%M:%S')}
<code>#{result_type} #{symbol}</code>
""".strip()

    async def _send_telegram_message(self, message: str) -> bool:
        """Отправка сообщения в Telegram"""
        if not self.config.telegram_enabled or not self.session:
            return False

        try:
            url = f"https://api.telegram.org/bot{self.config.telegram_bot_token}/sendMessage"
            payload = {
                'chat_id': self.config.telegram_chat_id,
                'text': message,
                'parse_mode': 'HTML',
                'disable_web_page_preview': True
            }

            async with self.session.post(url, json=payload) as response:
                if response.status == 200:
                    return True
                elif response.status == 429:
                    self.rate_limit_count += 1
                    error_data = await response.json()
                    retry_after = error_data.get('parameters', {}).get('retry_after', 30)
                    logger.warning(f"⚠️ Telegram rate limit. Ожидание {retry_after}с")
                    await asyncio.sleep(retry_after)
                    return False
                else:
                    logger.error(f"❌ Telegram API error {response.status}")
                    return False

        except Exception as e:
            logger.error(f"❌ Ошибка отправки Telegram: {e}")
            return False

    async def send_custom_message(self, message: str):
        """Отправка кастомного сообщения"""
        if not self.config.telegram_enabled:
            return

        message_data = {
            'message': message,
            'event_type': 'custom'
        }
        await self._message_queue.put(message_data)

    async def health_check(self) -> Dict[str, Any]:
        """🆕 ПРОВЕРКА ЗДОРОВЬЯ TELEGRAM MANAGER"""
        return {
            'is_initialized': self.is_initialized,
            'queue_size': self._message_queue.qsize(),
            'active_signals': len(self._active_signals),
            'sent_notifications': len(self._sent_notifications),
            'rate_limit_count': self.rate_limit_count,
            'processed_events': len(self._processed_events),
            'last_check': datetime.now(),
            'config_timeout': self.config.telegram_timeout,
            'config_message_interval': self.config.telegram_message_interval
        }

    async def close(self):
        """Закрытие ресурсов"""
        try:
            if self._processing_task and not self._processing_task.done():
                self._processing_task.cancel()
                try:
                    await self._processing_task
                except asyncio.CancelledError:
                    pass

            if self.session and not self.session.closed:
                await self.session.close()

            self._sent_notifications.clear()
            self._active_signals.clear()
            self._processed_events.clear()
            logger.info("✅ Telegram Manager закрыт")

        except Exception as e:
            logger.error(f"❌ Ошибка закрытия: {e}")