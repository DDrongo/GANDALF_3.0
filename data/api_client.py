import aiohttp
import asyncio
from typing import Dict, List, Optional, Any
import json
from datetime import datetime
import hmac
import hashlib
import urllib.parse
from utils.logger import get_module_logger


class BybitAPIClient:
    def __init__(self, config):
        self.config = config
        self.session: Optional[aiohttp.ClientSession] = None
        self.logger = get_module_logger(__name__)

        # 🎯 ВСЕГДА основной API Bybit
        self.base_url = "https://api.bybit.com"
        self.api_key = config.bybit_api_key
        self.api_secret = config.bybit_api_secret
        self.timeout = config.timeout

    async def initialize(self):
        try:
            await self.close()
            timeout = aiohttp.ClientTimeout(total=self.timeout)
            self.session = aiohttp.ClientSession(
                timeout=timeout,
                headers={
                    'Content-Type': 'application/json',
                    'User-Agent': 'GandalfTradingBot/3.0'
                }
            )
            self.logger.info(f"✅ Bybit API клиент инициализирован (timeout: {self.timeout}s)")
            return True
        except Exception as e:
            self.logger.error(f"❌ Ошибка инициализации API: {e}")
            return False

    async def close(self):
        try:
            if self.session and not self.session.closed:
                await self.session.close()
                self.session = None
        except Exception as e:
            self.logger.error(f"❌ Ошибка закрытия API: {e}")

    def _generate_signature(self, params: Dict) -> str:
        """Генерация подписи для приватных запросов"""
        if not self.api_key or not self.api_secret:
            return ""
        param_str = ""
        if params:
            param_str = urllib.parse.urlencode(sorted(params.items()))
        timestamp = str(int(datetime.now().timestamp() * 1000))
        sign_str = timestamp + self.api_key + param_str
        signature = hmac.new(
            bytes(self.api_secret, "utf-8"),
            bytes(sign_str, "utf-8"),
            hashlib.sha256
        ).hexdigest()
        return signature

    async def _make_request(self, method: str, endpoint: str, params: Dict = None, private: bool = False) -> Optional[
        Dict]:
        """
        private=True: для торговых операций (требует ключи)
        private=False: для публичных данных (не требует ключи)
        """
        if not self.session or self.session.closed:
            if not await self.initialize():
                return None

        url = f"{self.base_url}{endpoint}"
        try:
            request_params = params.copy() if params else {}
            headers = {}

            # 🎯 Публичные запросы - БЕЗ ключей
            if not private:
                headers = {
                    'Content-Type': 'application/json',
                    'User-Agent': 'GandalfTradingBot/3.0'
                }
            # 🎯 Приватные запросы - только если есть ключи
            elif self.api_key and self.api_secret:
                timestamp = str(int(datetime.now().timestamp() * 1000))
                request_params['apiKey'] = self.api_key
                request_params['timestamp'] = timestamp
                signature = self._generate_signature(request_params)
                request_params['sign'] = signature
                headers = {
                    'X-BAPI-API-KEY': self.api_key,
                    'X-BAPI-SIGN': signature,
                    'X-BAPI-TIMESTAMP': timestamp,
                    'X-BAPI-RECV-WINDOW': '5000',
                    'Content-Type': 'application/json',
                    'User-Agent': 'GandalfTradingBot/3.0'
                }
            else:
                self.logger.error("❌ Для приватных запросов нужны API ключи")
                return None

            async with self.session.request(method, url, params=request_params, headers=headers) as response:
                response_text = await response.text()
                if response.status == 200:
                    try:
                        data = json.loads(response_text)
                        if data.get('retCode') == 0:
                            return data.get('result', data)
                        else:
                            self.logger.error(f"❌ API ошибка {data.get('retCode')}: {data.get('retMsg')}")
                            return None
                    except json.JSONDecodeError:
                        self.logger.error(f"❌ Ошибка JSON: {response_text}")
                        return None
                else:
                    self.logger.error(f"❌ HTTP ошибка {response.status}: {response_text}")
                    return None
        except Exception as e:
            self.logger.error(f"❌ Ошибка запроса: {e}")
            return None

    # === ПУБЛИЧНЫЕ МЕТОДЫ (private=False) ===

    async def get_server_time(self) -> Optional[int]:
        """Получить серверное время Bybit"""
        data = await self._make_request('GET', '/v5/market/time', private=False)
        if data and 'timeSecond' in data:
            return data['timeSecond']
        elif data and 'timeNano' in data:
            return int(data['timeNano']) // 1000000000
        return None

    async def get_symbols(self, category: str = "linear") -> Optional[List[Dict]]:
        params = {'category': category}
        data = await self._make_request('GET', '/v5/market/instruments-info', params, private=False)
        return data.get('list', []) if data else None

    async def get_ticker(self, symbol: str, category: str = "linear") -> Optional[Dict]:
        params = {'category': category, 'symbol': symbol}
        data = await self._make_request('GET', '/v5/market/tickers', params, private=False)
        if data and data.get('list'):
            return data['list'][0]
        return None

    async def get_market_klines(self, symbol: str, interval: str, limit: int = 100, category: str = "linear") -> \
    Optional[List]:
        params = {
            'category': category,
            'symbol': symbol,
            'interval': interval,
            'limit': limit
        }
        data = await self._make_request('GET', '/v5/market/kline', params, private=False)
        return data.get('list', []) if data else None

    async def get_orderbook(self, symbol: str, category: str = "linear") -> Optional[Dict]:
        params = {'category': category, 'symbol': symbol}
        return await self._make_request('GET', '/v5/market/orderbook', params, private=False)

    # === ПРИВАТНЫЕ МЕТОДЫ (private=True) ===

    async def get_wallet_balance(self, account_type: str = "UNIFIED") -> Optional[Dict]:
        """Получить баланс кошелька (требует ключи)"""
        params = {'accountType': account_type}
        return await self._make_request('GET', '/v5/account/wallet-balance', params, private=True)

    async def get_positions(self, symbol: str = None, category: str = "linear") -> Optional[List]:
        """Получить позиции (требует ключи)"""
        params = {'category': category}
        if symbol:
            params['symbol'] = symbol
        data = await self._make_request('GET', '/v5/position/list', params, private=True)
        return data.get('list', []) if data else None

    async def create_order(self, symbol: str, side: str, order_type: str, qty: float,
                           price: float = None, time_in_force: str = "GTC") -> Optional[Dict]:
        """Создать ордер (требует ключи)"""
        params = {
            'category': 'linear',
            'symbol': symbol,
            'side': side.upper(),
            'orderType': order_type.upper(),
            'qty': str(qty),
            'timeInForce': time_in_force
        }
        if price:
            params['price'] = str(price)

        return await self._make_request('POST', '/v5/order/create', params, private=True)

    async def test_connection(self) -> bool:
        """Тестирование подключения к API Bybit"""
        try:
            # Используем публичный метод для тестирования
            server_time = await self.get_server_time()
            if server_time:
                self.logger.info(f"✅ Подключение к Bybit API успешно. Серверное время: {server_time}")
                return True
            else:
                # Если не получилось время, пробуем получить список символов
                symbols = await self.get_symbols()
                if symbols:
                    self.logger.info(f"✅ Подключение к Bybit API успешно. Доступно символов: {len(symbols)}")
                    return True
                else:
                    self.logger.error("❌ Не удалось подключиться к Bybit API")
                    return False
        except Exception as e:
            self.logger.error(f"❌ Ошибка тестирования подключения: {e}")
            return False

    def has_valid_keys(self) -> bool:
        """Проверить наличие валидных API ключей"""
        return bool(self.api_key and self.api_secret)