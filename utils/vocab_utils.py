# utils/vocab_utils.py
import sqlite3
from datetime import datetime, timedelta
import pyphen
from typing import List
# from .state_utils import now_str

dic = pyphen.Pyphen(lang='en')

def normalize_word(w: str) -> str:
    return w.strip().lower()

def search_vocab_for_user(conn: sqlite3.Connection, user_id: int, query: str = None, limit: int = 25,
                          min_rank: int = None, max_rank: int = None, syll_filter: int = None):
    cur = conn.cursor()
    conditions = []
    params = []

    if query:
        q = f"%{query.lower()}%"
        conditions.append("(word LIKE ? OR syllables LIKE ?)")
        params.extend([q, q])

    if min_rank is not None:
        conditions.append("ranking >= ?")
        params.append(min_rank)

    if max_rank is not None:
        conditions.append("ranking <= ?")
        params.append(max_rank)

    if syll_filter:
        conditions.append("syllables = ?")
        params.append(syll_filter)
    
    conditions.append("uv.word_id IS NULL")

    where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
    sql = f"""SELECT w.id, w.word, w.phonetic, w.example, w.ranking, w.syllables
              FROM words w LEFT JOIN user_vocab uv on w.id = uv.word_id {where_clause}
              ORDER BY ranking ASC LIMIT ?"""
    params.append(limit)

    return cur.execute(sql, tuple(params)).fetchall()
    # if not query:
    #     rows = cur.execute("SELECT id, word, phonetic, example, ranking, syllables FROM words ORDER BY ranking ASC LIMIT ?", (limit,)).fetchall()
    # else:
    #     q = f"%{query.lower()}%"
    #     rows = cur.execute("""SELECT id, word, phonetic, example, ranking, syllables
    #         FROM words WHERE word LIKE ? OR syllables LIKE ?
    #         ORDER BY ranking ASC LIMIT ?""", (q, q, limit)).fetchall()
    # return rows

def get_vocab_by_id(conn: sqlite3.Connection, vid: int):
    cur = conn.cursor()
    r = cur.execute("SELECT id, word, phonetic, example, ranking, syllables FROM words WHERE id = ?", (vid,)).fetchone()
    return r

def add_user_vocab(conn: sqlite3.Connection, user_id: int, vocab_id: int):
    cur = conn.cursor()
    cur.execute("""
        INSERT OR IGNORE INTO user_vocab (user_id, word_id, repetition_count, next_due, appearances)
        VALUES (?, ?, 0, DATE('now'), 0)
    """, (user_id, vocab_id))
    conn.commit()

def schedule_next_repetition(conn: sqlite3.Connection, user_id: int, vocab_id: int, success: bool):
    """
    Basic spaced repetition schedule:
    - on first success => +1 day
    - second => +3 days
    - third => +7 days
    - else => +14 days
    If failure (success==False), schedule back to tomorrow.
    Also increment appearances.
    """
    cur = conn.cursor()
    row = cur.execute("SELECT repetition_count, appearances FROM user_vocab WHERE user_id=? AND word_id=?", (user_id, vocab_id)).fetchone()
    if not row:
        add_user_vocab(conn, user_id, vocab_id)
        repetition_count = 0
        appearances = 0
    else:
        repetition_count, appearances = row
    if success:
        repetition_count += 1
        if repetition_count == 1:
            delta = 1
        elif repetition_count == 2:
            delta = 3
        elif repetition_count == 3:
            delta = 7
        else:
            delta = 14
    else:
        delta = 1  # retry tomorrow
    next_due = (datetime.utcnow() + timedelta(days=delta)).date().isoformat()
    appearances += 1
    cur.execute("""
        UPDATE user_vocab SET repetition_count=?, next_due=?, appearances=? WHERE user_id=? AND word_id=?
    """, (repetition_count, next_due, appearances, user_id, vocab_id))
    conn.commit()

def mark_word_confirmation(conn: sqlite3.Connection, user_id: int, vocab_id: int):
    cur = conn.cursor()
    cur.execute("UPDATE user_vocab SET learned=1 WHERE user_id=? AND word_id=?", (user_id, vocab_id))
    conn.commit()

def get_due_for_user(conn: sqlite3.Connection, user_id: int, limit: int = 10):
    cur = conn.cursor()
    rows = cur.execute("""
        SELECT uv.id, v.id, v.word, v.phonetic, v.example, uv.repetition_count, uv.appearances
        FROM user_vocab uv JOIN words v ON uv.word_id = v.id
        WHERE uv.user_id = ? AND (uv.next_due IS NULL OR DATE(uv.next_due) <= DATE('now')) AND uv.learned = 0
        ORDER BY uv.next_due
        LIMIT ?
    """, (user_id, limit)).fetchall()
    return rows
