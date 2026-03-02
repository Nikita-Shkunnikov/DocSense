# Copyright (C) 2026 Nikita Shkunnikov
# Licensed under GNU AGPL v3, see <https://www.gnu.org>

import sqlite3
from typing import Any, Optional

import numpy as np


class DBManager:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn: Optional[sqlite3.Connection] = None
        self._connect()
        self._create_tables()

    def _connect(self):
        self.conn = sqlite3.connect(
            self.db_path,
            timeout=30,
            isolation_level=None,
            check_same_thread=False
        )
        self.conn.row_factory = sqlite3.Row

        self.conn.execute("PRAGMA foreign_keys=ON;")
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA synchronous=NORMAL;")
        self.conn.execute("PRAGMA busy_timeout=30000;")

    def close(self):
        if self.conn:
            self.conn.close()
            self.conn = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type:
            self.conn.rollback()
        self.close()

    def begin(self):
        self.conn.execute("BEGIN;")

    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()

    def _execute(
            self,
            sql: str,
            parameters: tuple = (),
            *,
            fetchone=False,
            fetchall=False
    ) -> Any:
        cursor = self.conn.cursor()
        try:
            cursor.execute(sql, parameters)

            if fetchone:
                return cursor.fetchone()

            if fetchall:
                return cursor.fetchall()

            return cursor.lastrowid
        finally:
            cursor.close()

    def _create_tables(self):

        self._execute("""
        CREATE TABLE IF NOT EXISTS settings(
            id INTEGER PRIMARY KEY CHECK (id = 1), 
            path_folder TEXT DEFAULT NONE
        );
        """)

        self._execute("""
        CREATE TABLE IF NOT EXISTS files(
            file_id INTEGER PRIMARY KEY,
            path TEXT UNIQUE,
            sha256 TEXT
        );
        """)

        self._execute("""
        CREATE TABLE IF NOT EXISTS snippets(
            snippet_id INTEGER PRIMARY KEY,
            file_id INTEGER NOT NULL,
            content TEXT,
            FOREIGN KEY(file_id) REFERENCES files(file_id) ON DELETE CASCADE
        );
        """)

        self._execute("""
        CREATE TABLE IF NOT EXISTS embeddings(
            snippet_id INTEGER PRIMARY KEY,
            vector BLOB,
            FOREIGN KEY(snippet_id) REFERENCES snippets(snippet_id) ON DELETE CASCADE
        );
        """)

        self._execute("""
        CREATE INDEX IF NOT EXISTS idx_files_path
        ON files(path);
        """)

        self._execute("""
        CREATE INDEX IF NOT EXISTS idx_snippets_file_id
        ON snippets(file_id);
        """)

    def save_settings(self, path_folder: str):
        query = """
        INSERT OR REPLACE INTO settings (id, path_folder)
        VALUES (1, ?);
        """
        self._execute(query, (path_folder,))

    def get_settings(self):
        result = self._execute("SELECT path_folder FROM settings WHERE id = 1;", fetchone=True)
        return result[0] if result and result[0] else None

    def get_file_info(self, path: str):
        return self._execute(
            "SELECT file_id, sha256 FROM files WHERE path=?",
            (path,),
            fetchone=True
        )

    def insert_file(self, path: str, sha256: str) -> int:
        return self._execute(
            "INSERT INTO files(path, sha256) VALUES (?, ?)",
            (path, sha256)
        )

    def update_file_hash(self, file_id: int, sha256: str):
        self._execute(
            "UPDATE files SET sha256=? WHERE file_id=?",
            (sha256, file_id)
        )

    def upsert_file(self, path: str, sha256: str):
        row = self.get_file_info(path)

        if row is None:
            return self.insert_file(path, sha256), True

        if row["sha256"] == sha256:
            return row["file_id"], False

        self.update_file_hash(row["file_id"], sha256)
        return row["file_id"], True

    def delete_snippets_by_file(self, file_id: int):
        self._execute(
            "DELETE FROM snippets WHERE file_id=?",
            (file_id,)
        )

    def insert_snippet(self, file_id: int, content: str) -> int:
        return self._execute(
            "INSERT INTO snippets(file_id, content) VALUES (?, ?)",
            (file_id, content)
        )

    def insert_embedding(self, snippet_id: int, vector: bytes):
        self._execute(
            "INSERT INTO embeddings(snippet_id, vector) VALUES (?, ?)",
            (snippet_id, vector)
        )

    def fetch_all_embeddings_with_content(self):
        return self._execute("""
            SELECT e.vector, s.content, f.path
            FROM embeddings e
            JOIN snippets s ON e.snippet_id = s.snippet_id
            JOIN files f ON s.file_id = f.file_id
        """, fetchall=True)

    def get_version(self) -> int:
        return self.conn.execute("PRAGMA user_version;").fetchone()[0]

    def increment_version(self):
        # Используем IMMEDIATE, чтобы заблокировать базу на запись сразу,
        # не дожидаясь конфликта в середине операции
        try:
            self.conn.execute("BEGIN IMMEDIATE;")
            current = self.get_version()
            self.conn.execute(f"PRAGMA user_version = {current + 1};")
            self.conn.commit()
        except sqlite3.OperationalError:
            # Если база занята, просто пропускаем — кэш обновится при следующем цикле
            pass

    def delete_file_by_path(self, path: str):
        self._execute("DELETE FROM files WHERE path=?", (path,))
        self.increment_version()

    def get_all_paths(self) -> list[str]:
        rows = self._execute("SELECT path FROM files", fetchall=True)
        return [r["path"] for r in rows]

    def execute_many(self, sql: str, params_list: list):
        cursor = self.conn.cursor()
        try:
            cursor.executemany(sql, params_list)
        finally:
            cursor.close()

    def atomic(self):
        return self.conn

    def save_file_content(self, file_id: int, chunks: list[str], vectors: list[np.ndarray]):
        cursor = self.conn.cursor()
        try:
            # Используем IMMEDIATE для предотвращения Deadlock с читающими процессами
            cursor.execute("BEGIN IMMEDIATE TRANSACTION;")

            for content, vec in zip(chunks, vectors):
                cursor.execute(
                    "INSERT INTO snippets(file_id, content) VALUES (?, ?)",
                    (file_id, content)
                )
                snippet_id = cursor.lastrowid
                cursor.execute(
                    "INSERT INTO embeddings(snippet_id, vector) VALUES (?, ?)",
                    (snippet_id, vec.astype(np.float32).tobytes())
                )
            self.conn.commit()
        except Exception as e:
            self.conn.rollback()
            raise e
        finally:
            cursor.close()
