"""对话记忆：按设备（Device-Id，即 MAC）分开存在 SQLite 里。"""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path


class Memory:
    def __init__(self, path: Path | str):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS messages ("
                " id INTEGER PRIMARY KEY AUTOINCREMENT,"
                " device_id TEXT NOT NULL,"
                " ts REAL NOT NULL,"
                " role TEXT NOT NULL,"
                " content TEXT NOT NULL)"
            )
            self._conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_device ON messages(device_id, id)")
            columns = {row[1] for row in self._conn.execute("PRAGMA table_info(messages)")}
            if "emotion" not in columns:  # 旧库升级：回答的情绪标签，拼历史时带上，大模型才会一直写标签
                self._conn.execute("ALTER TABLE messages ADD COLUMN emotion TEXT NOT NULL DEFAULT ''")
            self._conn.commit()

    def append(self, device_id: str, role: str, content: str, emotion: str = "") -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO messages(device_id, ts, role, content, emotion) VALUES (?, ?, ?, ?, ?)",
                (device_id, time.time(), role, content, emotion),
            )
            self._conn.commit()

    def recent(self, device_id: str, turns: int) -> list[dict[str, str]]:
        """最近 turns 轮（一问一答算一轮），按时间正序。每条是 {role, content, emotion}，怎么拼成提示词由 agent 决定。"""
        with self._lock:
            rows = self._conn.execute(
                "SELECT role, content, emotion FROM messages WHERE device_id = ? ORDER BY id DESC LIMIT ?",
                (device_id, turns * 2),
            ).fetchall()
        messages = [{"role": role, "content": content, "emotion": emotion} for role, content, emotion in reversed(rows)]
        # 截断后可能以 assistant 开头，去掉，免得对话错位
        while messages and messages[0]["role"] != "user":
            messages.pop(0)
        return messages
