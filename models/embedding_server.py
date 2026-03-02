# Copyright (C) 2026 Nikita Shkunnikov
# Licensed under GNU AGPL v3, see <https://www.gnu.org>

import socket
import time
from multiprocessing.managers import BaseManager, BaseProxy


class EmbeddingServiceProxy(BaseProxy):
    def encode(self, texts): return self._callmethod('encode', (texts,))

    def encode_query(self, query): return self._callmethod('encode_query', (query,))

    def rerank(self, query, candidates): return self._callmethod('rerank', (query, candidates))


class ModelManager(BaseManager):
    pass


ModelManager.register('get_embedder', proxytype=EmbeddingServiceProxy)


def run_model_server(ui_queue, address=('127.0.0.1', 50000), authkey=b'secret'):
    manager = None
    try:
        from models.embedding_service import EmbeddingService
        instance = EmbeddingService.default(ui_queue)

        ModelManager.register('get_embedder', callable=lambda: instance, proxytype=EmbeddingServiceProxy)

        manager = ModelManager(address=address, authkey=authkey)
        server = manager.get_server()

        server.address_family = socket.AF_INET

        ui_queue.put({"type": "ready", "data": "ModelServer запущен"})
        server.serve_forever()
    except Exception as e:
        ui_queue.put({"type": "error", "data": f"Ошибка сервера моделей: {e}"})
    finally:
        if manager:
            manager.shutdown()


def get_remote_embedder(address=('127.0.0.1', 50000), authkey=b'secret'):
    manager = ModelManager(address=address, authkey=authkey)
    for _ in range(30):
        try:
            manager.connect()
            return manager.get_embedder()
        except (ConnectionRefusedError, EOFError):
            time.sleep(1)
    raise ConnectionError("ModelServer не ответил вовремя.")
