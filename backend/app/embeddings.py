import hashlib
import math
import re
import unicodedata
from functools import lru_cache
from typing import Protocol

from .config import settings

DIMENSIONS = 384


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class FastEmbedder:
    """Runs on the CPU, locally: documents are not sent anywhere to be indexed."""

    MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

    def __init__(self):
        from fastembed import TextEmbedding

        self.model = TextEmbedding(self.MODEL)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self.model.embed(texts)]


class HashingEmbedder:
    """Counts words into buckets. It knows no synonyms: only for fast, offline tests."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def _embed(self, text: str) -> list[float]:
        plain = unicodedata.normalize("NFKD", text.lower())
        plain = "".join(c for c in plain if not unicodedata.combining(c))
        vector = [0.0] * DIMENSIONS
        for word in re.findall(r"\w{4,}", plain):
            digest = hashlib.md5(word[:6].encode(), usedforsecurity=False).digest()
            vector[int.from_bytes(digest[:4]) % DIMENSIONS] += 1.0
        norm = math.sqrt(sum(x * x for x in vector))
        # A zero vector has no direction, and cosine distance would be NaN.
        return [x / norm for x in vector] if norm else [1.0] + [0.0] * (DIMENSIONS - 1)


@lru_cache
def get_embedder() -> Embedder:
    return HashingEmbedder() if settings.embedder == "hashing" else FastEmbedder()
