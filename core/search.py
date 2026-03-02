# Copyright (C) 2026 Nikita Shkunnikov
# Licensed under GNU AGPL v3, see <https://www.gnu.org>

import numpy as np

from models.dataclass_search_result import SearchResult


class SemanticSearchEngine:
    def __init__(self, cache, embedder):
        self.cache = cache
        self.embedder = embedder

    def search(self, query, top_k=5):

        if self.cache.vectors is None or self.cache.is_dirty():
            self.cache.update()

        if self.cache.vectors is None:
            return []

        q_vec = self.embedder.encode_query(query)
        scores = np.dot(self.cache.vectors, q_vec)
        top_idx = np.argsort(-scores)[:top_k * 3]
        candidates = [self.cache.rows[i][1] for i in top_idx]
        cross_scores = self.embedder.rerank(query, candidates)

        results = sorted(
            zip(top_idx, cross_scores),
            key=lambda x: x[1],
            reverse=True
        )[:top_k]

        output = []

        for idx, score in results:
            _, content, path = self.cache.rows[idx]
            output.append(SearchResult(score, content, path))

        return output
