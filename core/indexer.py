# Copyright (C) 2026 Nikita Shkunnikov
# Licensed under GNU AGPL v3, see <https://www.gnu.org>

import hashlib

from processing.readers import ReaderFactory


class Indexer:
    def __init__(self, db, chunker, embedder, cache):
        self.db = db
        self.chunker = chunker
        self.embedder = embedder
        self.cache = cache

    @staticmethod
    def file_hash(path):
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()

    def index_file(self, path: str):
        reader = ReaderFactory.get_reader(path)
        if not reader:
            return

        f_hash = self.file_hash(path)

        file_id, need_reindex = self.db.upsert_file(path, f_hash)
        if not need_reindex:
            return

        self.db.delete_snippets_by_file(file_id)

        text = reader.read(path)
        chunks = self.chunker.chunk(text)
        if not chunks:
            return

        vectors = self.embedder.encode(chunks)

        self.db.save_file_content(file_id, chunks, vectors)

        self.cache.invalidate()
