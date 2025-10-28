"""
Управление капиталом
TODO: Виртуальный капитал для paper trading
"""
class CapitalManager:
    def __init__(self, event_bus, database):
        self.event_bus = event_bus
        self.database = database
