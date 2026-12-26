"""Measures retrieval with the real embedding model. Run it after changing chunking,
the model or the similarity threshold: these numbers decide, not a feeling."""

from pathlib import Path

from app import store
from app.chunking import split
from app.config import settings
from app.embeddings import get_embedder

# Question, and a text that the right passage contains. None: it has no answer.
CASES = [
    ("How long do I have to send something back?", "30 days"),
    ("When will I get my money?", "7 business days"),
    ("My order came broken, what do I do?", "photo within 48 hours"),
    ("¿Cuánto demora un pedido a Arequipa?", "3 y 5 días"),
    ("¿Desde qué monto no pago delivery?", "S/ 150"),
    ("¿Cómo rastreo mi paquete?", "TRK"),
    ("¿Cuántos días tengo para devolver un producto?", "30 days"),
    ("What is the capital of France?", None),
    ("¿Quién ganó el mundial de fútbol?", None),
    ("How do I bake sourdough bread?", None),
]


# One known miss: the small model does not link "came broken" with "arrives damaged".
# It stays in the list so that the number is honest and an improvement shows.
MIN_CORRECT = 9


def main() -> int:
    store.prepare()
    embedder = get_embedder()
    failures = 0
    with store.connect() as connection:
        for path in (Path(__file__).parent.parent / "samples").glob("*.md"):
            chunks = split(path.read_text())
            store.save(connection, path.name, chunks, embedder.embed(chunks))
        for question, expected in CASES:
            [vector] = embedder.embed([question])
            passages = store.search(connection, question, vector, settings.top_k)
            best = max(p.similarity for p in passages)
            place = next(
                (
                    n
                    for n, p in enumerate(passages, 1)
                    if expected and expected in p.content
                ),
                None,
            )
            if expected is None:
                ok = best < settings.min_similarity
            else:
                ok = (
                    best >= settings.min_similarity and place is not None and place <= 3
                )
            failures += not ok
            print(
                f"{'ok  ' if ok else 'FAIL'} {best:.2f} place={place or '-'} {question}"
            )
    correct = len(CASES) - failures
    print(f"\n{correct} of {len(CASES)} correct, {MIN_CORRECT} required")
    return 0 if correct >= MIN_CORRECT else 1


if __name__ == "__main__":
    raise SystemExit(main())
