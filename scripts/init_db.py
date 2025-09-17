# scripts/init_db.py
import pandas as pd
import sqlite3
from pathlib import Path


DB_PATH = Path(__file__).resolve().parents[1] / 'vocab.db'
DATA_PATH = Path(__file__).resolve().parents[1] / 'data' / 'input_words.xlsx'


# Column expectations in excel: word, phonetic, example, syllables, ranking


conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()


# Create tables
cur.executescript('''
DROP TABLE IF EXISTS words;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS user_vocab;


CREATE TABLE words (
id INTEGER PRIMARY KEY,
word TEXT UNIQUE,
phonetic TEXT,
example TEXT,
syllables INTEGER,
ranking INTEGER
);


CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username TEXT UNIQUE,
    password_hash TEXT
);
                  
CREATE TABLE chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    chunk TEXT,
    topic TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                  );


CREATE TABLE user_vocab (
    id INTEGER PRIMARY KEY,
    user_id INTEGER,
    word_id INTEGER,
    repetition_count INTEGER DEFAULT 0,
    last_reviewed TEXT,
    next_due TEXT,
    learned INTEGER DEFAULT 0,
    appearances INTEGER DEFAULT 0,
    FOREIGN KEY(user_id) REFERENCES users(id),
    FOREIGN KEY(word_id) REFERENCES words(id)
);
''')
conn.commit()


# Import excel if exists
if DATA_PATH.exists():
    df = pd.read_excel(DATA_PATH)
    # Normalize column names (lowercase)
    df.columns = [c.strip().lower() for c in df.columns]
    required = ['word']
    for col in required:
        if col not in df.columns:
            raise SystemExit(f"Column '{col}' missing in {DATA_PATH}")


    # ensure optional columns exist
    for col in ['phonetic','example','syllables','ranking']:
        if col not in df.columns:
            df[col] = None


    rows = df[['word','phonetic','example','syllables','ranking']].drop_duplicates().values.tolist()
    cur.executemany('INSERT OR IGNORE INTO words (word,phonetic,example,syllables,ranking) VALUES (?,?,?,?,?)', rows)
    conn.commit()
    print(f"Imported {len(rows)} rows into words table")
else:
    print(f"No {DATA_PATH} found. Create DB with empty words table.")


# create a few demo users (passwords: demo1, demo2...)
import bcrypt
print('DB initialized at', DB_PATH)