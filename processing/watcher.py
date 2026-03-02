# Copyright (C) 2026 Nikita Shkunnikov
# Licensed under GNU AGPL v3, see <https://www.gnu.org>

import os
import queue
import time
from collections import defaultdict
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer


class IndexerService:
    def __init__(
            self,
            folder: str,
            db_path: str,
            embedder,
            ui_queue,
            debounce: float = 1.5,
            batch_size: int = 5,
            idle_sleep: float = 0.5,
    ):
        self.folder = os.path.abspath(folder)
        self.db_path = db_path
        self.embedder = embedder
        self.ui_queue = ui_queue

        self.debounce = debounce
        self.batch_size = batch_size
        self.idle_sleep = idle_sleep

        self.queue = queue.Queue()
        self._last_event = defaultdict(float)
        self._observer = None
        self._running = False

        self.db = None
        self.indexer = None

    def _init_indexer(self):
        from database.db_sqlite import DBManager
        from processing.chunker import TextChunker
        from core.indexer import Indexer
        from database.cache_manager import CacheManager

        self.db = DBManager(self.db_path)
        chunker = TextChunker()
        cache = CacheManager(self.db)
        self.indexer = Indexer(self.db, chunker, self.embedder, cache)

    def start(self):
        self._init_indexer()
        print(f" [Indexer] Синхронизация папки: {self.folder}")

        # Очистка удаленных файлов
        paths_in_db = self.db.get_all_paths()
        for p in paths_in_db:
            if not os.path.exists(p):
                self.db.delete_file_by_path(p)

        # Первичный обход
        for root, _, files in os.walk(self.folder):
            for f in files:
                full_path = os.path.join(root, f)
                self.queue.put(full_path)

        self._start_watcher()
        self._running = True
        self._loop()

    def _start_watcher(self):
        service = self

        class Handler(FileSystemEventHandler):
            def on_created(self, event):
                if not event.is_directory:
                    service._on_path(event.src_path)

            def on_modified(self, event):
                if not event.is_directory:
                    service._on_path(event.src_path)

            def on_moved(self, event):
                if not event.is_directory:
                    service._on_delete(event.src_path)
                    service._on_path(event.dest_path)

            def on_deleted(self, event):
                if not event.is_directory:
                    service._on_delete(event.src_path)

        self._observer = Observer()
        self._observer.schedule(Handler(), self.folder, recursive=True)
        self._observer.start()

    def _on_path(self, path: str):
        now = time.time()
        if now - self._last_event[path] >= self.debounce:
            self._last_event[path] = now
            self.queue.put(path)

    def _on_delete(self, path: str):
        try:
            self.db.delete_file_by_path(path)
            self.ui_queue.put({"type": "index_status", "text": f"Удалено: {os.path.basename(path)}"})
        except Exception as e:
            print(f" [!] Ошибка удаления: {e}")

    def _loop(self):
        pending = set()
        while self._running:
            try:
                path = self.queue.get(timeout=self.idle_sleep)
                if path:
                    pending.add(path)
            except queue.Empty:
                path = None

            if pending and (len(pending) >= self.batch_size or path is None):
                self._flush(pending)
                pending.clear()

    def _flush(self, paths: set[str]):
        for path in paths:
            if not os.path.exists(path):
                continue
            fname = os.path.basename(path)

            # Отправляем статус в UI
            self.ui_queue.put({"type": "index_status", "text": f"Индексация: {fname[:25]}..."})

            try:
                with self.db.conn:
                    self.indexer.index_file(path)
                self.db.increment_version()
            except Exception as e:
                print(f" [!] Ошибка {fname}: {e}")

        self.ui_queue.put({"type": "index_status", "text": ""})

    def stop(self):
        self._running = False
        if self._observer:
            self._observer.stop()
            self._observer.join()
        if self.db:
            self.db.close()
