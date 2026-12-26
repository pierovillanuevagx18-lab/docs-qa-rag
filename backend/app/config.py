from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RAG_")

    database_url: str = "postgresql://postgres:rag@localhost:5432/postgres"
    embedder: str = "fastembed"  # or "hashing", for tests without a model download
    answer_model: str = "claude-sonnet-5-6"
    top_k: int = 5
    # Below this similarity, the closest passage is not about the question. Chosen with
    # evaluate.py: unrelated questions stay under 0.10, and valid ones start at 0.22.
    min_similarity: float = 0.15
    max_upload_bytes: int = 5_000_000
    cors_origins: list[str] = ["http://localhost:5173"]


settings = Settings()
