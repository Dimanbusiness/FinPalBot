# ========== РАБОТА С БАЗОЙ ДАННЫХ ==========

import sqlite3
from datetime import datetime


class Database:
    def __init__(self):
        # Создаем подключение к базе данных
        self.conn = sqlite3.connect('finance.db', check_same_thread=False)
        self.cursor = self.conn.cursor()
        self.create_tables()

    def create_tables(self):
        # Создаем таблицы
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT
            )
        ''')

        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                type TEXT,
                category TEXT,
                amount REAL,
                description TEXT,
                date TEXT
            )
        ''')
        self.conn.commit()

    def add_user(self, user_id, username, first_name):
        # Добавляем пользователя
        self.cursor.execute(
            "INSERT OR IGNORE INTO users VALUES (?, ?, ?)",
            (user_id, username, first_name)
        )
        self.conn.commit()

    def add_transaction(self, user_id, type_, category, amount, description=""):
        # Добавляем транзакцию
        date = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.cursor.execute(
            "INSERT INTO transactions (user_id, type, category, amount, description, date) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, type_, category, amount, description, date)
        )
        self.conn.commit()

    def get_balance(self, user_id):
        # Считаем баланс
        self.cursor.execute(
            "SELECT type, amount FROM transactions WHERE user_id = ?",
            (user_id,)
        )
        transactions = self.cursor.fetchall()

        balance = 0
        for t in transactions:
            if t[0] == 'income':
                balance += t[1]
            else:
                balance -= t[1]
        return balance

    def get_stats(self, user_id):
        # Статистика за месяц
        self.cursor.execute("""
            SELECT 
                SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END),
                SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END),
                COUNT(CASE WHEN type = 'income' THEN 1 END),
                COUNT(CASE WHEN type = 'expense' THEN 1 END)
            FROM transactions 
            WHERE user_id = ? AND date >= date('now', '-30 days')
        """, (user_id,))

        result = self.cursor.fetchone()
        return {
            'income': result[0] or 0,
            'expense': result[1] or 0,
            'income_count': result[2] or 0,
            'expense_count': result[3] or 0
        }

    def get_categories(self, user_id):
        # Расходы по категориям
        self.cursor.execute("""
            SELECT category, SUM(amount) 
            FROM transactions 
            WHERE user_id = ? AND type = 'expense'
            GROUP BY category
        """, (user_id,))
        return self.cursor.fetchall()

    def get_recent(self, user_id):
        # Последние операции
        self.cursor.execute("""
            SELECT type, category, amount, description, date 
            FROM transactions 
            WHERE user_id = ? 
            ORDER BY date DESC LIMIT 5
        """, (user_id,))
        return self.cursor.fetchall()


