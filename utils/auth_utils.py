# utils/auth_utils.py
import sqlite3
import bcrypt

def get_user_by_username(conn: sqlite3.Connection, username: str):
    cur = conn.cursor()
    row = cur.execute("SELECT id, username FROM users WHERE username = ?", (username,)).fetchone()
    if row:
        return {"id": row[0], "username": row[1]}
    return None

def login_user(conn: sqlite3.Connection, username: str, password: str) -> bool:
    cur = conn.cursor()
    r = cur.execute("SELECT password_hash FROM users WHERE username = ?", (username,)).fetchone()
    if not r:
        return False
    pw_hash = r[0].encode()
    return bcrypt.checkpw(password.encode(), pw_hash)

def register_user(conn: sqlite3.Connection, username: str, password: str) -> bool:
    cur = conn.cursor()
    r = cur.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    if r:
        return False
    pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    cur.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", (username, pw_hash))
    conn.commit()
    return True
