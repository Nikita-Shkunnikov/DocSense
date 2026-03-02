# Copyright (C) 2026 Nikita Shkunnikov
# Licensed under GNU AGPL v3, see <https://www.gnu.org>

def run_indexer_worker(folder, db_path, ui_queue):
    try:
        from models.embedding_server import get_remote_embedder
        from processing.watcher import IndexerService

        print(f" [Worker] Подключение к серверу моделей...")
        embedder = get_remote_embedder()

        service = IndexerService(folder, db_path, embedder, ui_queue)
        service.start()
    except Exception as e:
        ui_queue.put({"type": "error", "data": f"Ошибка воркера: {e}"})
