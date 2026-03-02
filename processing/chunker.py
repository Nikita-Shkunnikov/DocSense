# Copyright (C) 2026 Nikita Shkunnikov
# Licensed under GNU AGPL v3, see <https://www.gnu.org>

import re


class TextChunker:
    def __init__(self, target_words: int = 80, overlap_sentences: int = 1):
        self.target_words = target_words
        self.overlap_sentences = overlap_sentences

    def chunk(self, text: str) -> list[str]:
        text = text.strip()
        if not text:
            return []

        pattern = r'(?<![А-Яа-я]\.[а-я])(?<![А-Яа-я]\.)(?<=[.!?])\s+(?=[А-ЯЁA-Z])'
        sentences = [s.strip() for s in re.split(pattern, text) if s.strip()]

        is_canvas = len(sentences) <= 1 and not re.search(r'[.!?]', text)

        if is_canvas:
            # Стратегия Б: Динамическое полотно для коротких файлов
            words = text.split()
            total_words = len(words)

            dynamic_size = max(60, min(120, total_words // 4)) if total_words > 0 else self.target_words
            overlap_words = int(dynamic_size * 0.15)

            chunks = []
            i = 0
            while i < total_words:
                chunk_slice = words[i: i + dynamic_size]
                chunks.append(" ".join(chunk_slice))
                if i + dynamic_size >= total_words:
                    break
                i += (dynamic_size - overlap_words)
            return chunks

        else:
            # Стратегия А: Чанки по предложениям
            chunks = []
            i = 0
            while i < len(sentences):
                current_chunk = []
                current_count = 0

                j = i
                while j < len(sentences) and current_count < self.target_words:
                    s = sentences[j]
                    current_chunk.append(s)
                    current_count += len(s.split())
                    j += 1

                if current_chunk:
                    chunks.append(" ".join(current_chunk))

                if j >= len(sentences):
                    break

                # Сдвиг с нахлестом
                i = max(i + 1, j - self.overlap_sentences)

            return chunks
