import sqlite3
import hashlib
from pathlib import Path

DB_PATH = Path("study_optimizer.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Lets us access columns by name
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Creates all tables if they don't already exist."""
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                mode TEXT NOT NULL CHECK(mode IN ('exam', 'hackathon', 'internal')),
                title TEXT NOT NULL,
                subject_or_event TEXT NOT NULL,
                deadline TEXT NOT NULL,
                estimated_hours REAL NOT NULL,
                priority INTEGER DEFAULT 3,
                status TEXT DEFAULT 'pending' CHECK(status IN ('pending', 'completed')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS schedule_blocks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                task_id INTEGER NOT NULL,
                scheduled_date TEXT NOT NULL,
                allocated_hours REAL NOT NULL,
                is_completed INTEGER DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE
            );
        """)


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def create_user(email: str, password: str) -> bool:
    """Registers a new user. Returns False if email already exists."""
    try:
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO users (email, password_hash) VALUES (?, ?)",
                (email.strip().lower(), _hash_password(password)),
            )
        return True
    except sqlite3.IntegrityError:
        return False


def verify_user(email: str, password: str):
    """Returns user_id if credentials match, otherwise None."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, password_hash FROM users WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()
        if row and row["password_hash"] == _hash_password(password):
            return row["id"]
    return None


def add_task(user_id: int, mode: str, title: str, subject_or_event: str,
             deadline: str, estimated_hours: float, priority: int = 3) -> int:
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO tasks (user_id, mode, title, subject_or_event, deadline, estimated_hours, priority)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, mode, title, subject_or_event, deadline, estimated_hours, priority),
        )
        return cursor.lastrowid


def get_user_tasks(user_id: int, mode: str = None):
    with get_connection() as conn:
        if mode:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE user_id = ? AND mode = ? ORDER BY deadline ASC",
                (user_id, mode),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE user_id = ? ORDER BY deadline ASC",
                (user_id,),
            ).fetchall()
        return [dict(row) for row in rows]
    
def update_task_status(task_id: int, user_id: int, status: str):
    with get_connection() as conn:
        conn.execute(
            "UPDATE tasks SET status = ? WHERE id = ? AND user_id = ?",
            (status, task_id, user_id),
        )


def delete_task(task_id: int, user_id: int):
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM tasks WHERE id = ? AND user_id = ?",
            (task_id, user_id),
        )


if __name__ == "__main__":
    init_db()
    print("Database initialized successfully!")
    created = create_user("test@example.com", "password123")
    print("Test user created:", created)
    uid = verify_user("test@example.com", "password123")
    print("Verified user ID:", uid)
