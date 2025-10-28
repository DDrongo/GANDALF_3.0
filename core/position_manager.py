"""
Менеджер позиций
TODO: Активация входов и выходов
"""
class PositionManager:
    def __init__(self, event_bus, database):
        self.event_bus = event_bus
        self.database = database
