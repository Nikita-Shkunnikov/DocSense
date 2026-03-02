# Copyright (C) 2026 Nikita Shkunnikov
# Licensed under GNU AGPL v3, see <https://www.gnu.org>

import os
from abc import ABC, abstractmethod

import docx
import fitz


class BaseReader(ABC):
    @abstractmethod
    def read(self, path: str) -> str: pass


class TxtReader(BaseReader):
    def read(self, path: str) -> str:
        for enc in ["utf-8", "cp1251"]:
            try:
                with open(path, "r", encoding=enc) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()


class PdfReader(BaseReader):
    def read(self, path: str) -> str:
        with fitz.open(path) as doc:
            return "\n".join(page.get_text() for page in doc)


class DocxReader(BaseReader):
    def read(self, path: str) -> str:
        doc = docx.Document(path)
        return "\n".join(p.text for p in doc.paragraphs)


class ReaderFactory:
    _readers = {
        ".txt": TxtReader(),
        ".pdf": PdfReader(),
        ".docx": DocxReader()
    }

    @classmethod
    def get_reader(cls, path: str):
        ext = os.path.splitext(path)[1].lower()
        return cls._readers.get(ext)
