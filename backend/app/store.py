import re
from dataclasses import dataclass

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector

from .config import settings
from .embeddings import DIMENSIONS

SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS documents (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name TEXT NOT NULL UNIQUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS chunks (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  document_id BIGINT NOT NULL REFERENCES documents ON DELETE CASCADE,
  position INT NOT NULL,
  content TEXT NOT NULL,
  embedding VECTOR({DIMENSIONS}) NOT NULL,
  search TSVECTOR GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED
);
CREATE INDEX IF NOT EXISTS chunks_embedding ON chunks
  USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS chunks_search ON chunks USING gin (search);
CREATE INDEX IF NOT EXISTS chunks_document ON chunks (document_id);
"""

# Meaning and exact words fail in different ways: embeddings miss codes and names, and
# word search misses synonyms. Reciprocal rank fusion merges both lists by position, so
# their scores, which use unrelated scales, never have to be compared.
SEARCH = """
WITH by_meaning AS (
  SELECT id, row_number() OVER (ORDER BY embedding <=> %(vector)s) AS place
  FROM chunks ORDER BY embedding <=> %(vector)s LIMIT 20
), words AS (
  -- Any word may match. The rank puts passages with more matches first.
  SELECT replace(plainto_tsquery('simple', %(words)s)::text, '&', '|')::tsquery AS q
), by_words AS (
  SELECT id, row_number() OVER (ORDER BY ts_rank_cd(search, q) DESC, id) AS place
  FROM chunks, words WHERE search @@ q
  ORDER BY ts_rank_cd(search, q) DESC, id LIMIT 20
)
SELECT c.id, d.name, c.content, 1 - (c.embedding <=> %(vector)s) AS similarity
FROM chunks c
JOIN documents d ON d.id = c.document_id
LEFT JOIN by_meaning m ON m.id = c.id
LEFT JOIN by_words w ON w.id = c.id
WHERE m.id IS NOT NULL OR w.id IS NOT NULL
ORDER BY COALESCE(1.0 / (60 + m.place), 0) + COALESCE(1.0 / (60 + w.place), 0) DESC,
  c.id
LIMIT %(limit)s
"""


def keywords(question: str) -> str:
    """Keeps long words and codes. "What do I do?" would match almost any passage."""
    words = re.findall(r"\w+", question)
    return " ".join(w for w in words if len(w) > 4 or any(c.isdigit() for c in w))


@dataclass(frozen=True)
class Passage:
    id: int
    document: str
    content: str
    similarity: float


def connect() -> psycopg.Connection:
    connection = psycopg.connect(settings.database_url)
    register_vector(connection)
    return connection


def prepare() -> None:
    with psycopg.connect(settings.database_url) as connection:
        connection.execute(SCHEMA)


def save(
    connection: psycopg.Connection,
    name: str,
    chunks: list[str],
    vectors: list[list[float]],
) -> None:
    """Replaces a document in one transaction: readers see one version or the other."""
    with connection.transaction():
        connection.execute("DELETE FROM documents WHERE name = %s", (name,))
        document_id = connection.execute(
            "INSERT INTO documents (name) VALUES (%s) RETURNING id", (name,)
        ).fetchone()[0]
        with connection.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO chunks (document_id, position, content, embedding) "
                "VALUES (%s, %s, %s, %s)",
                [
                    (document_id, position, chunk, Vector(vector))
                    for position, (chunk, vector) in enumerate(
                        zip(chunks, vectors, strict=True)
                    )
                ],
            )


def search(
    connection: psycopg.Connection, question: str, vector: list[float], limit: int
) -> list[Passage]:
    rows = connection.execute(
        SEARCH,
        {"words": keywords(question), "vector": Vector(vector), "limit": limit},
    )
    return [Passage(*row) for row in rows]
