import sqlite3
from config import DB_PATH

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.executescript('''
    CREATE TABLE IF NOT EXISTS Users(UserID INTEGER PRIMARY KEY AUTOINCREMENT, Name TEXT, Email TEXT, CreatedAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS MouseEvents(EventID INTEGER PRIMARY KEY AUTOINCREMENT, Action TEXT, PositionX INTEGER, PositionY INTEGER, Timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS BlinkEvents(BlinkID INTEGER PRIMARY KEY AUTOINCREMENT, OCRText TEXT, Timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS ErrorLogs(ErrorID INTEGER PRIMARY KEY AUTOINCREMENT, ErrorMessage TEXT, Timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS Logs(ID INTEGER PRIMARY KEY AUTOINCREMENT, Timestamp DATETIME DEFAULT CURRENT_TIMESTAMP, Mode TEXT, Content TEXT);
    CREATE TABLE IF NOT EXISTS Documents(ID INTEGER PRIMARY KEY AUTOINCREMENT, Timestamp DATETIME DEFAULT CURRENT_TIMESTAMP, Title TEXT, Content TEXT, DType TEXT);
    ''')
    conn.commit(); conn.close()

def insert_log(mode, content):
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("INSERT INTO Logs (Mode, Content) VALUES (?,?)", (mode, content))
        conn.commit(); conn.close()
    except Exception as e:
        print("[DB Error] insert_log:", e)
