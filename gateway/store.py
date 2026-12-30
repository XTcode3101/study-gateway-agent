"""KHO HỘI THOẠI: lưu lịch sử vào SQLite. Mọi kênh dùng chung kho này."""
import sqlite3

from gateway import config

db = sqlite3.connect(config.DB_PATH, autocommit=True)
db.execute("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, session TEXT, role TEXT, text TEXT)")


def save(session: str, role: str, text: str) -> None:
    db.execute("INSERT INTO messages (session, role, text) VALUES (?, ?, ?)", (session, role, text))


def history(session: str) -> list[tuple[str, str]]:
    """Các tin gần nhất của một phiên, cũ trước mới sau: [("user", "..."), ("assistant", "..."), ...]"""
    rows = db.execute(
        "SELECT role, text FROM messages WHERE session = ? ORDER BY id DESC LIMIT ?",
        (session, config.HISTORY_LIMIT),
    ).fetchall()
    return rows[::-1]


def sessions() -> list[dict]:
    """Danh sách phiên, mới dùng nhất lên trước. Tên phiên là tin nhắn đầu tiên."""
    rows = db.execute("""
        SELECT m.session, m.text FROM messages m
        JOIN (SELECT MIN(id) AS first, MAX(id) AS last FROM messages GROUP BY session) s ON m.id = s.first
        ORDER BY s.last DESC
    """)
    return [{"session": session, "title": text[:40]} for session, text in rows]
