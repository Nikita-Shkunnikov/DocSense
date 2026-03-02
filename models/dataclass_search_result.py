# Copyright (C) 2026 Nikita Shkunnikov
# Licensed under GNU AGPL v3, see <https://www.gnu.org>

from dataclasses import dataclass


@dataclass
class SearchResult:
    score: float
    content: str
    path: str
