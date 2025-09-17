import sqlite3
from pathlib import Path

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "vocab.db"

conn = sqlite3.connect(DB_PATH)
# Connect to your SQLite database
cur = conn.cursor()

# Add the appearances column if it doesn't exist
# try:
#     cur.execute("ALTER TABLE user_vocab ADD COLUMN appearances INTEGER DEFAULT 0;")
#     print("Column 'appearances' added successfully.")
# except sqlite3.OperationalError as e:
#     if "duplicate column" in str(e).lower():
#         print("Column 'appearances' already exists, skipping.")
#     else:
#         raise e
    
# try:
cur.execute("""
            CREATE TABLE chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            chunk TEXT,
            topic TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );""")
print("table added successfully.")
# except sqlite3.OperationalError as e:
#     if "duplicate column" in str(e).lower():
#         print("Column 'appearances' already exists, skipping.")
#     else:
#         raise e

# Optional: ensure all existing rows have appearances = 0
# cur.execute("UPDATE user_vocab SET appearances = 0 WHERE appearances IS NULL;")

# Commit changes and close
conn.commit()
conn.close()
print("Database updated successfully.")
