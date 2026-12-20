"""資料儲存：用 SQLite 保存每次搜尋結果，之後可以不花配額重新載入。"""
import sqlite3
from contextlib import closing
from io import StringIO
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).with_name("social_insight.db")
# YouTube API 政策：公開資料最多保存 30 天，超過要刪除或重新抓取
KEEP_DAYS = 30


def _connect(path):
    conn = sqlite3.connect(path)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS searches (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               keyword TEXT NOT NULL,
               created_at TEXT NOT NULL DEFAULT (datetime('now')),
               videos TEXT NOT NULL,
               comments TEXT NOT NULL)"""
    )
    conn.execute("DELETE FROM searches WHERE created_at < datetime('now', ?)", (f"-{KEEP_DAYS} days",))
    conn.commit()
    return conn


def save_search(keyword, videos, comments, path=DB_PATH):
    with closing(_connect(path)) as conn, conn:
        conn.execute(
            "INSERT INTO searches (keyword, videos, comments) VALUES (?, ?, ?)",
            (keyword, videos.to_json(orient="records", force_ascii=False),
             comments.to_json(orient="records", force_ascii=False)),
        )


def list_searches(path=DB_PATH):
    """回傳 [(id, 關鍵字, 台灣時間), ...]，最新的在前面。"""
    with closing(_connect(path)) as conn:
        return conn.execute(
            "SELECT id, keyword, datetime(created_at, '+8 hours') FROM searches ORDER BY id DESC LIMIT 20"
        ).fetchall()


def load_search(search_id, path=DB_PATH):
    with closing(_connect(path)) as conn:
        row = conn.execute("SELECT keyword, videos, comments FROM searches WHERE id = ?", (search_id,)).fetchone()
    keyword, videos, comments = row
    read = lambda s: pd.read_json(StringIO(s), orient="records", convert_dates=False)
    return keyword, read(videos), read(comments)
