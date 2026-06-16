from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # AWS / Bedrock
    aws_profile: str = ""
    aws_region: str = "eu-central-1"
    bedrock_model_id: str = "eu.anthropic.claude-sonnet-4-5-20250929-v1:0"

    # Bitbucket source
    bitbucket_repo_url: str = ""
    bitbucket_token: str = ""
    # Required only for Personal API tokens (ATATT...). Leave blank for
    # Repository/Workspace access tokens (ATBB...).
    bitbucket_username: str = ""

    # Embedding model (runs locally — never an external API)
    embedding_model: str = "BAAI/bge-base-en-v1.5"
    embedding_dim: int = 768

    # Retrieval / context
    top_k: int = 8
    max_context_chars: int = 16000

    # Data directories (all gitignored)
    data_dir: Path = Path("./data")

    @property
    def repo_dir(self) -> Path:
        return self.data_dir / "repo"

    @property
    def qdrant_dir(self) -> Path:
        return self.data_dir / "qdrant"

    @property
    def audit_dir(self) -> Path:
        return self.data_dir / "audit"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
