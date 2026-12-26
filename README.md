# Docs QA

[![CI](https://github.com/pierovillanuevagx18-lab/docs-qa-rag/actions/workflows/ci.yml/badge.svg)](https://github.com/pierovillanuevagx18-lab/docs-qa-rag/actions/workflows/ci.yml)

Upload documents, ask a question and get an answer with its sources. If the documents do not contain the answer, it says so instead of inventing one. Works in English and Spanish, even when the question and the document use different languages.

**Stack:** Python, FastAPI, PostgreSQL with pgvector, local embeddings, Claude API (optional), React, TypeScript, Docker.

![A question answered with its source](docs/panel.png)

## How it works

```mermaid
flowchart LR
    D[Document] --> C[Split by heading and paragraph] --> E[Embed locally] --> DB[(PostgreSQL)]
    Q[Question] --> S[Search by meaning and by words]
    DB --> S
    S --> T{Close enough?}
    T -- no --> N[Not in the documents]
    T -- yes --> W[Write statements with sources]
    W --> V{Is every source real?}
    V -- no --> X[Drop the statement]
    V -- yes --> A[Answer]
```

| Decision | Why |
|---|---|
| Search by meaning **and** by words | Embeddings miss codes such as `TRK12345678`. Word search misses synonyms. Reciprocal rank fusion merges both lists |
| Each passage keeps its heading | "It takes 5 days" is useless without knowing what "it" is |
| A similarity threshold before the model | A model that receives unrelated passages is more likely to invent |
| Sources are checked in code | A statement that cites a passage we did not retrieve is dropped |
| Embeddings run locally | Documents are not sent anywhere to be indexed |
| One database for everything | A document is replaced in a single transaction, so nobody sees half of it |

## Run it

```bash
docker compose up --build
```

Open http://localhost:5173 and upload the files in `samples/`. The API docs are at http://localhost:8000/docs.

**Without an API key,** the answer is the best passage, word for word. **With one,** Claude writes it in the language of the question. In that case, the question and the retrieved passages are sent to the Claude API:

```bash
ANTHROPIC_API_KEY=... docker compose up --build
```

## Tests and evaluation

```bash
cd backend
pip install -r requirements-dev.txt
docker compose up -d --wait db
pytest
python evaluate.py
```

- **`pytest`** checks the behavior with a simple test embedder: sources, thresholds, uploads and invented citations.
- **`evaluate.py`** checks the search with the real model. It has ten questions in two languages, three of them with no answer in the documents. It runs on every push, and fewer than nine correct answers fail the build.

The evaluation has already changed the code:

- **The threshold.** My first guess, 0.35, rejected valid questions that scored 0.27. Unrelated ones never passed 0.10, so it is now 0.15.
- **The word search.** Filler such as "what do I do" matched almost any passage, so now only long words and codes count.
- **One miss remains.** "My order came broken" does not find the passage about products that arrive *damaged*. The embedding model is small, and a larger one is the next thing to try. The case stays in the list, so the score is 9 of 10.

## Limits

- **The threshold only stops unrelated questions.** A question on the right topic without an answer still reaches the writer. Claude is told to return nothing in that case, but without an API key you will see the closest passage.
- **Ten questions are a smoke test,** not a benchmark. Before trusting it with your documents, add your own cases to `evaluate.py`.
- **A cited source can still be misread.** The code checks that the source exists, not that the statement follows from it. That is why the panel shows the full passage.
- **Scanned PDFs are rejected,** because there is no OCR.
- **There is no login.** Do not expose it as it is.

## AI-assisted development

I built this project with Claude as a coding agent. The code, tests and documentation were generated with it, and the automated tests above check the behavior.

## Resumen en español

Subes documentos, haces una pregunta y recibes la respuesta con su fuente. Si no está en los documentos, lo dice. Combina búsqueda por significado y por palabras en PostgreSQL, y descarta en código cualquier afirmación con una fuente inventada.
