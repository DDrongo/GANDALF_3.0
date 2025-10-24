import asyncio
import logging
from typing import Dict, List, Optional
from .component import Component

class GandalfBot:
    """Главный класс бота Gandalf 3.0"""

    def __init__(self):
        self.components: Dict[str, Component] = {}
        self.logger = logging.getLogger('gandalf.core')
        self._running = False

    def register_component(self, name: str, component: Component) -> None:
        """Регистрация компонента в боте"""
        if name in self.components:
            self.logger.warning(f"⚠️ Компонент {name} уже зарегистрирован")
            return

        self.components[name] = component
        self.logger.info(f"✅ Зарегистрирован компонент: {name}")

    async def initialize(self) -> bool:
        """Инициализация всех компонентов"""
        self.logger.info("🔄 Инициализация Gandalf Bot 3.0...")

        # 🔥 СПЕЦИАЛЬНЫЙ ПОРЯДОК: EventBus первый!
        special_order = ['event_bus', 'database', 'signal_manager', 'scanner', 'capital', 'calculator', 'tracker',
                         'position', 'telegram']

        for name in special_order:
            if name in self.components:
                component = self.components[name]
                if not await component.initialize():
                    self.logger.error(f"❌ Не удалось инициализировать {name}")
                    return False

        self.logger.info("✅ Все компоненты инициализированы")
        return True

    async def start(self) -> None:
        """Запуск бота"""
        if self._running:
            return

        self._running = True
        self.logger.info("🚀 Запуск Gandalf Bot 3.0...")

        # Запускаем компоненты
        tasks = []
        for name, component in self.components.items():
            if component.enabled:
                task = asyncio.create_task(
                    component.start(), 
                    name=f"component_{name}"
                )
                tasks.append(task)

        # Ожидаем завершения всех задач
        try:
            await asyncio.gather(*tasks, return_exceptions=True)
        except Exception as e:
            self.logger.error(f"❌ Ошибка в работе бота: {e}")
        finally:
            await self.stop()

    async def stop(self) -> None:
        """Корректная остановка бота"""
        if not self._running:
            return

        self._running = False
        self.logger.info("🛑 Остановка Gandalf Bot 3.0...")

        # Останавливаем компоненты в обратном порядке
        stop_order = ['telegram', 'position', 'tracker', 'scanner', 'calculator', 'capital', 'database']

        for name in stop_order:
            if name in self.components:
                try:
                    await self.components[name].stop()
                except Exception as e:
                    self.logger.error(f"⚠️ Ошибка остановки {name}: {e}")

    def get_status(self) -> Dict:
        """Получение статуса всех компонентов"""
        status = {
            "bot_running": self._running,
            "components": {}
        }

        for name, component in self.components.items():
            status["components"][name] = component.get_status()

        return status

    def get_component(self, name: str) -> Optional[Component]:
        """Получение компонента по имени"""
        return self.components.get(name)

    def get_all_components(self) -> Dict[str, Component]:
        """Получение всех компонентов"""
        return self.components
