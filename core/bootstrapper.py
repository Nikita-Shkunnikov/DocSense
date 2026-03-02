# Copyright (C) 2026 Nikita Shkunnikov
# Licensed under GNU AGPL v3, see <https://www.gnu.org>

import json
import multiprocessing
import os
import threading
import time

from core.ds_manager import DocSenseManager
from database.db_sqlite import DBManager


class AppBootstrapper:
    def __init__(self, ui_queue: multiprocessing.Queue, config_path="config.json"):
        self.ui_queue = ui_queue
        self.config_path = config_path
        self.folder_event = threading.Event()
        self.selected_folder = None

        self.db = None
        self.ds_manager = None
        self.model_server_proc = None
        self.indexer_proc = None

    def log(self, text: str, progress: float = None):
        self.ui_queue.put({"type": "boot_status", "text": text, "progress": progress})

    def set_folder(self, path):
        self.selected_folder = path
        self.folder_event.set()

    def stop(self):
        print(" [Bootstrapper] Завершение работы процессов...")
        if self.indexer_proc and self.indexer_proc.is_alive():
            self.indexer_proc.terminate()
        if self.model_server_proc and self.model_server_proc.is_alive():
            self.model_server_proc.terminate()
        if self.db:
            self.db.close()

    def run(self, ui_bridge):
        try:
            # 1. БД и Конфиг
            self.log("Подключение к БД...", 0.1)
            config = self._setup_config()
            self.db = DBManager(config["db_path"])
            self.ds_manager = DocSenseManager(self.db, config)
            ui_bridge.set_manager(self.ds_manager)

            # 2. Проверка папки
            folder = self.ds_manager.get_folder_from_db()
            if not folder:
                self.ui_queue.put({"type": "request_folder"})
                self.folder_event.wait()
                folder = self.selected_folder
                self.ds_manager.set_folder_to_db(folder)

            # 3. Запуск ModelServer
            self.log("Запуск нейросетей...", 0.3)
            from models.embedding_server import run_model_server, get_remote_embedder
            self.model_server_proc = multiprocessing.Process(
                target=run_model_server, args=(self.ui_queue,), daemon=True
            )
            self.model_server_proc.start()

            # 4. Ожидание прокси
            self.log("Загрузка весов моделей...", 0.6)
            remote_embedder = None
            for _ in range(60):
                try:
                    remote_embedder = get_remote_embedder()
                    break
                except Exception:
                    if not self.model_server_proc.is_alive():
                        raise Exception("Сервер моделей упал при загрузке")
                    time.sleep(1)

            if not remote_embedder:
                raise Exception("Таймаут подключения к нейросетям")

            # 5. Сборка движка
            self.log("Индексация кэша...", 0.8)
            self.ds_manager.assemble_engine(remote_embedder)

            # 6. Индексатор
            if folder:
                self.log(f"Синхронизация: {os.path.basename(folder)}", 0.9)
                from processing.worker import run_indexer_worker
                self.indexer_proc = multiprocessing.Process(
                    target=run_indexer_worker,
                    args=(folder, config["db_path"], self.ui_queue),
                    daemon=True
                )
                self.indexer_proc.start()

            # 7. ФИНАЛЬНЫЙ СИГНАЛ
            self.log("Готово!", 1.0)
            time.sleep(0.5)
            self.ui_queue.put({"type": "boot_complete"})
            print(" [Bootstrapper] Сигнал boot_complete отправлен.")

        except Exception as e:
            print(f" [!] Ошибка Bootstrapper: {e}")
            self.ui_queue.put({"type": "error", "data": str(e)})

    def _setup_config(self):
        if os.path.exists(self.config_path):
            with open(self.config_path, "r") as f: return json.load(f)
        cfg = {"db_path": "DocSense.db"}
        with open(self.config_path, "w") as f: json.dump(cfg, f)
        return cfg
