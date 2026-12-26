import io
from contextlib import asynccontextmanager
from pathlib import PurePath
from typing import Annotated

import psycopg
from fastapi import Depends, FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from . import store
from .answers import NOT_FOUND, Writer, get_writer, keep_supported
from .chunking import split
from .config import settings
from .embeddings import Embedder, get_embedder


@asynccontextmanager
async def lifespan(_: FastAPI):
    store.prepare()
    yield


app = FastAPI(title="Docs QA", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


def database():
    with store.connect() as connection:
        yield connection


Database = Annotated[psycopg.Connection, Depends(database)]
Embeddings = Annotated[Embedder, Depends(get_embedder)]


class Question(BaseModel):
    text: str = Field(min_length=3, max_length=500)


class Source(BaseModel):
    id: int
    document: str
    content: str


class StatementOut(BaseModel):
    text: str
    sources: list[int]


class Answer(BaseModel):
    found: bool
    statements: list[StatementOut]
    sources: list[Source]


def read_text(name: str, data: bytes) -> str:
    suffix = PurePath(name).suffix.lower()
    if suffix == ".pdf":
        try:
            pages = PdfReader(io.BytesIO(data)).pages
            return "\n\n".join(page.extract_text() for page in pages)
        except (PyPdfError, ValueError):
            raise HTTPException(422, "The PDF could not be read") from None
    if suffix in {".md", ".txt"}:
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HTTPException(422, "The file is not UTF-8 text") from None
    raise HTTPException(415, "Use a .pdf, .md or .txt file")


@app.get("/documents")
def list_documents(database: Database) -> list[str]:
    rows = database.execute("SELECT name FROM documents ORDER BY name")
    return [name for (name,) in rows]


@app.post("/documents", status_code=201)
def add_document(file: UploadFile, database: Database, embedder: Embeddings):
    name = PurePath(file.filename or "").name[:200]
    data = file.file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, "The file is too large")
    # PostgreSQL text cannot hold NUL characters, and some PDFs contain them.
    chunks = split(read_text(name, data).replace("\x00", ""))
    if not chunks:
        raise HTTPException(422, "The file has no text. Is it a scanned PDF?")
    store.save(database, name, chunks, embedder.embed(chunks))
    return {"name": name, "chunks": len(chunks)}


@app.post("/ask", response_model=Answer)
def ask(
    question: Question,
    database: Database,
    embedder: Embeddings,
    writer: Annotated[Writer, Depends(get_writer)],
):
    [vector] = embedder.embed([question.text])
    passages = store.search(database, question.text, vector, settings.top_k)
    nothing = Answer(
        found=False, statements=[StatementOut(text=NOT_FOUND, sources=[])], sources=[]
    )
    # Stop here when nothing is close enough: a model with bad context invents.
    if max((p.similarity for p in passages), default=0) < settings.min_similarity:
        return nothing
    statements = keep_supported(writer.write(question.text, passages), passages)
    if not statements:
        return nothing
    cited = {source for statement in statements for source in statement.sources}
    return Answer(
        found=True,
        statements=[StatementOut(text=s.text, sources=s.sources) for s in statements],
        sources=[
            Source(id=p.id, document=p.document, content=p.content)
            for p in passages
            if p.id in cited
        ],
    )
