# Copyright (C) 2026 Nikita Shkunnikov
# Licensed under GNU AGPL v3, see <https://www.gnu.org>

from core.search import SemanticSearchEngine
from database.cache_manager import CacheManager


class DocSenseManager:
    def __init__(self, db, config):
        self.db = db
        self.config = config
        self.engine = None
        self.is_ready = False

    def assemble_engine(self, remote_embedder):
        cache = CacheManager(self.db)
        cache.update()
        self.engine = SemanticSearchEngine(cache, remote_embedder)
        self.is_ready = True

    def search_execute(self, query):
        if not self.is_ready: return []
        return self.engine.search(query, top_k=5)

    def get_folder_from_db(self):
        return self.db.get_settings()

    def set_folder_to_db(self, path):
        self.db.save_settings(path)
