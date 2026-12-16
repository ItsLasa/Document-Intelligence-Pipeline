from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Document Intelligence API"
    frontend_origin: str = "http://localhost:3000"

    # XAMPP MySQL default: user root, empty password, port 3306.
    database_url: str = (
        "mysql+pymysql://root:@127.0.0.1:3306/document_intelligence"
    )

    upload_dir: Path = Path("../storage/uploads")
    max_upload_mb: int = 10
    allowed_extensions: tuple[str, ...] = (".pdf",)

    # OpenRouter (OpenAI-compatible) settings
    llm_api_key: str = ""
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_model: str = ""
    embedding_model: str = ""

    # OCR settings. Tesseract must be installed on the operating system.
    # Leave tesseract_cmd empty to use PATH or common Windows install paths.
    tesseract_cmd: str = ""
    ocr_language: str = "eng"
    ocr_dpi: int = 300
    ocr_min_chars: int = 25

    # Text chunking settings for semantic search.
    chunk_size: int = 1200
    chunk_overlap: int = 200

    @property
    def upload_path(self) -> Path:
        path = self.upload_dir
        if not path.is_absolute():
            path = (BACKEND_DIR / path).resolve()
        return path

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
