import sqlite3
import os
DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'cpu_guardian_windows.db')
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('''
    CREATE TABLE IF NOT EXISTS process_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts INTEGER,
        pid INTEGER,
        name TEXT,
        cpu REAL,
        mem_kb INTEGER
    )
    ''')
    conn.commit()
    conn.close()
def insert_sample(ts, pid, name, cpu, mem_kb):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('INSERT INTO process_log (ts, pid, name, cpu, mem_kb) VALUES (?,?,?,?,?)',
                (ts, pid, name, cpu, mem_kb))
    conn.commit()
    conn.close()
