# Copyright (C) 2026 Nikita Shkunnikov
# Licensed under GNU AGPL v3, see <https://www.gnu.org>

import numpy as np
import torch
from sentence_transformers import SentenceTransformer, CrossEncoder


class EmbeddingService:
    def __init__(self, bi_model, cross_model):
        self.bi_model = bi_model
        self.cross_model = cross_model

    @classmethod
    def default(cls, ui_queue=None):
        device = "cuda" if torch.cuda.is_available() else "cpu"

        def notify(text):
            if ui_queue:
                ui_queue.put({"type": "system", "data": f"Модели: {text} [{device.upper()}]"})

        notify("Загрузка Bi-Encoder...")
        bi = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2", device=device)

        notify("Загрузка Cross-Encoder...")
        cross = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2", device=device)

        notify("Готово")
        return cls(bi, cross)

    def encode(self, texts: list[str]) -> np.ndarray:
        return self.bi_model.encode(
            texts, batch_size=32, convert_to_numpy=True, normalize_embeddings=True
        ).astype(np.float32)

    def encode_query(self, query: str) -> np.ndarray:
        return self.encode([query])[0]

    def rerank(self, query: str, candidates: list[str]) -> np.ndarray:
        return self.cross_model.predict([[query, c] for c in candidates])
