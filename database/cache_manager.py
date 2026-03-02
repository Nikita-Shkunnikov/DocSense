# Copyright (C) 2026 Nikita Shkunnikov
# Licensed under GNU AGPL v3, see <https://www.gnu.org>

import numpy as np


class CacheManager:
    def __init__(self, db):
        self.db = db
        self.vectors = None
        self.rows = None
        self._last_version = -1

    def is_dirty(self) -> bool:
        return self._last_version != self.db.get_version()

    def update(self):
        # Используем блокировку или проверку версии, чтобы не читать
        # базу в момент, когда Indexer делает COMMIT.
        try:
            new_version = self.db.get_version()
            rows = self.db.fetch_all_embeddings_with_content()

            if rows:
                self.vectors = np.vstack([
                    np.frombuffer(r['vector'], dtype=np.float32) for r in rows
                ])
                self.rows = rows
                self._last_version = new_version
        except Exception as e:
            print(f" [!] Ошибка обновления кэша: {e}")

    def invalidate(self):
        self._last_version = -1


