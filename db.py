import sqlite3
from typing import Dict, Optional, List

class Database:
    __instance = None

    def __new__(cls, *args, **kwargs):
        if cls.__instance is None:
            cls.__instance = super().__new__(cls)
        return cls.__instance

    def __init__(self, db_name: str):
        if not hasattr(self, "_initialized"):
            self.__db_name = f"{db_name}.db"
            self.__deadline_table = "deadline"
            self.__users_table = "users"
            self.__db = sqlite3.connect(self.__db_name, check_same_thread=False)
            self.__cursor = self.__db.cursor()
            self.__create_table()
            self._initialized = True 

    def __create_table(self):
        create_users_table_query = f"""
        CREATE TABLE IF NOT EXISTS {self.__users_table} (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id BIGINT UNIQUE NOT NULL
        );
        """

        create_deadlines_table_query = f"""
        CREATE TABLE IF NOT EXISTS {self.__deadline_table} (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id BIGINT NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            date DATETIME NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('Pending', 'Completed')),
            is_notify BOOLEAN DEFAULT 0,
            before_deadline TEXT DEFAULT 'day_1',
            FOREIGN KEY (telegram_id) REFERENCES users(telegram_id)
        );
        """

        self.__cursor.execute(create_users_table_query)
        self.__cursor.execute(create_deadlines_table_query)
        self.__db.commit()

    def get_all(self, telegram_id: int) -> List[Dict[str, str]]:
        query = f"""SELECT id, title, date, status FROM {self.__deadline_table} WHERE telegram_id = ?"""
        self.__cursor.execute(query, (telegram_id,))
        return [dict(zip(('id', 'title', 'date', 'status'), i)) for i in self.__cursor.fetchall()]
    
    def get_deadline(self, deadline_id: int) -> Dict[str, str]:
        self.__cursor.execute(f"SELECT * FROM {self.__deadline_table} WHERE id = ?;", (deadline_id,))
        deadline_titles = ['id', 'telegram_id', 'title', 'description', 'date', 'status', 'is_notify', 'before_deadline']
        return dict(zip(deadline_titles, self.__cursor.fetchone()))

    def deadline_exists(self, deadline_id: int) -> bool:
        query = f"SELECT EXISTS(SELECT 1 FROM {self.__deadline_table} WHERE id = ?);"
        self.__cursor.execute(query, (deadline_id,))
        return self.__cursor.fetchone()[0] == 1
    
    def user_exists(self, telegram_id: int) -> bool:
        query = f"SELECT EXISTS(SELECT 1 FROM {self.__users_table} WHERE telegram_id = ?);"
        self.__cursor.execute(query, (telegram_id,))
        return self.__cursor.fetchone()[0] == 1
    
    def save_user(self, telegram_id):
        if not self.user_exists(telegram_id):
            self.__cursor.execute(f"INSERT INTO {self.__users_table} (telegram_id) VALUES (?);", (telegram_id,))
            self.__db.commit()
            return {"status": "ok", "message": "User saved successfully", "user": {"telegram_id": telegram_id}}
        return {"message": "User already exists", "user": {"telegram_id": telegram_id}}
            
    def save_deadline(self, deadline: Dict[str, str]) -> Optional[str]:
        self.__cursor.execute(
            f"INSERT INTO {self.__deadline_table} (telegram_id, title, description, date, status) VALUES (?, ?, ?, ?, ?);",
            (
                deadline.get('telegram_id'),
                deadline.get('title'),  
                deadline.get('description') if deadline.get('description') is not None else "",
                deadline.get('date'),  
                deadline.get('status')
            )
        )
        self.__db.commit()

    def update(self, deadline_id: int, field: str, new_value: str) -> Optional[str]:
        valid_fields = {'title', 'description', 'date', 'status', "is_notify", "before_deadline"}
        if field not in valid_fields:
            return f"Error: Invalid field '{field}'. Valid fields: {', '.join(valid_fields)}."
        self.__cursor.execute(f"UPDATE {self.__deadline_table} SET {field} = ? WHERE id = ?;", (new_value, deadline_id))
        self.__db.commit()
 
    def delete(self, deadline_id: int) -> Optional[str]:
        self.__cursor.execute(f"DELETE FROM {self.__deadline_table} WHERE id = ?;", (deadline_id,))
        self.__db.commit()

    def reset_notifications(self, deadline_id: int) -> Optional[str]:
        self.__cursor.execute(f"UPDATE {self.__deadline_table} SET is_notify = 0 WHERE id = ?;", (deadline_id,))
        self.__db.commit()

    def get_notified_deadlines(self, telegram_id) -> List[Dict[str, any]]:
        query = (
            f"SELECT title, date, status, is_notify, before_deadline FROM {self.__deadline_table} "
            "WHERE is_notify = 1 AND telegram_id = ?;"
        )
        self.__cursor.execute(query, (telegram_id,))
        return [dict(zip(('title', 'date', 'status', 'is_notify', 'before_deadline'), row)) for row in self.__cursor.fetchall()]

    def close(self):
        self.__db.close()