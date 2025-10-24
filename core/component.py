from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
import logging

class Component(ABC):
    """Базовый класс для всех компонентов бота"""

    def __init__(self, name: str, enabled: bool = True):
        self.name = name
        self.enabled = enabled
        self.logger = logging.getLogger(f'gandalf.{name}')
        self._initialized = False
        self._running = False

    async def initialize(self) -> bool:
        """Инициализация компонента"""
        if self._initialized:
            return True

        try:
            if self.enabled:
                success = await self._initialize()
                if success:
                    self._initialized = True
                    self.logger.info(f"✅ Инициализирован")
                return success
            return True
        except Exception as e:
            self.logger.error(f"❌ Ошибка инициализации: {e}")
            return False

    async def start(self) -> None:
        """Запуск компонента"""
        if not self._initialized or self._running or not self.enabled:
            return

        try:
            self._running = True
            await self._start()
            self.logger.info(f"🚀 Запущен")
        except Exception as e:
            self.logger.error(f"❌ Ошибка запуска: {e}")
            self._running = False

    async def stop(self) -> None:
        """Остановка компонента"""
        if not self._running:
            return

        try:
            await self._stop()
            self._running = False
            self.logger.info(f"🛑 Остановлен")
        except Exception as e:
            self.logger.error(f"❌ Ошибка остановки: {e}")

    @abstractmethod
    async def _initialize(self) -> bool:
        """Внутренняя инициализация компонента"""
        pass

    @abstractmethod
    async def _start(self) -> None:
        """Внутренний запуск компонента"""
        pass

    @abstractmethod  
    async def _stop(self) -> None:
        """Внутренняя остановка компонента"""
        pass

    def get_status(self) -> Dict[str, Any]:
        """Статус компонента для мониторинга"""
        return {
            "name": self.name,
            "enabled": self.enabled,
            "initialized": self._initialized,
            "running": self._running
        }
