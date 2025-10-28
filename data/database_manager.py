"""
Менеджер базы данных
TODO: Схема БД для сигналов и позиций
"""
import aiosqlite

class DatabaseManager:
    def __init__(self, db_path="gandalf.db"):
        self.db_path = db_path

    async def initialize(self):
        pass
