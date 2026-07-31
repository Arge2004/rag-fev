from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # Base de Datos
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "rag_fev"
    db_user: str = "postgres"
    db_password: str = "postgres"

    # Embeddings
    embedding_provider: str = "local"
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    embedding_dimension: int = 384

    # Chunking
    chunk_max_tokens: int = 512
    chunk_overlap_tokens: int = 50

    # Servidor MCP
    mcp_transport: str = "stdio"
    mcp_host: str = "0.0.0.0"
    mcp_port: int = 8000

    # Rutas
    pdf_directory: Path = Path("data/pdfs")

    @property
    def database_url(self) -> str:
        return f"postgresql://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"


settings = Settings()
