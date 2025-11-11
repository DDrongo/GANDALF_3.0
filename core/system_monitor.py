from typing import Dict
from utils.logger import get_module_logger

logger = get_module_logger(__name__)


class SystemStatusMonitor:
    """Мониторинг статусов компонентов системы"""

    def __init__(self):
        self.components = {
            'scanner': {'status': 'offline', 'details': ''},
            'trend_analyzer': {'status': 'offline', 'details': ''},
            'filter': {'status': 'offline', 'details': ''},
            'fibonacci': {'status': 'offline', 'details': ''},
            'position_manager': {'status': 'offline', 'details': ''},
            'capital_manager': {'status': 'offline', 'details': ''},
            'price_tracker': {'status': 'offline', 'details': ''}
        }
        self.last_status_line = ""

    def update_component_status(self, component: str, status: str, details: str = ''):
        """Обновить статус компонента"""
        if component in self.components:
            self.components[component] = {'status': status, 'details': details}
            self._log_system_status()

    def _log_system_status(self):
        """Логировать текущий статус системы ТОЛЬКО при изменении общего статуса"""
        # Собираем текущую строку статуса
        status_line = []
        for comp, data in self.components.items():
            icon = self._get_status_icon(data['status'])
            status_line.append(f"{icon} [{comp.upper()}]")

        new_status_line = "🖥️ СТАТУС СИСТЕМЫ: " + ' | '.join(status_line)

        # Логируем только если ИЗМЕНИЛСЯ ОБЩИЙ СТАТУС (а не любой компонент)
        if new_status_line != self.last_status_line:
            logger.info(new_status_line)
            self.last_status_line = new_status_line

            # Детали проблем логируем отдельно только если есть ошибки
            problem_components = []
            for comp, data in self.components.items():
                if data['status'] in ['error', 'offline'] and data['details']:
                    problem_components.append(f"{comp}: {data['details']}")

            if problem_components:
                logger.info("   ⚠️ Проблемы: " + ", ".join(problem_components))

    def _get_status_icon(self, status: str) -> str:
        """Получить иконку для статуса"""
        icons = {
            'ready': '✅',
            'working': '🔄',
            'offline': '⚫',
            'error': '❌',
            'warning': '⚠️'
        }
        return icons.get(status, '❓')

    def get_system_health(self) -> str:
        """Получить общее состояние системы"""
        ready_count = sum(1 for comp in self.components.values() if comp['status'] == 'ready')
        total_count = len(self.components)

        if ready_count == total_count:
            return "excellent"
        elif ready_count >= total_count * 0.7:
            return "good"
        elif ready_count >= total_count * 0.5:
            return "degraded"
        else:
            return "critical"

    def print_detailed_status(self):
        """Вывести детальный статус всех компонентов"""
        logger.info("\n" + "=" * 60)
        logger.info("📊 ДЕТАЛЬНЫЙ СТАТУС СИСТЕМЫ")
        logger.info("=" * 60)

        for comp, data in self.components.items():
            icon = self._get_status_icon(data['status'])
            logger.info(f"{icon} {comp.upper():<20} : {data['status'].upper()}")
            if data['details']:
                logger.info(f"   📋 {data['details']}")

        health = self.get_system_health()
        health_icons = {'excellent': '💚', 'good': '💛', 'degraded': '🧡', 'critical': '❤️'}
        logger.info(f"\n{health_icons.get(health, '❓')} Общее состояние: {health.upper()}")
        logger.info("=" * 60 + "\n")