"""Application configuration via environment variables."""

from __future__ import annotations

import os
from pathlib import Path
from typing import List

from pydantic import BaseModel, Field

DEFAULT_CORS = (
    "http://localhost:5173,http://127.0.0.1:5173,"
    "http://localhost:5174,http://127.0.0.1:5174,"
    "http://localhost:5175,http://127.0.0.1:5175"
)

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict

    class Settings(BaseSettings):
        model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

        database_url: str = "sqlite:///./data/athletelens.db"
        redis_url: str = "redis://localhost:6379/0"
        use_arq_queue: bool = False

        storage_backend: str = "local"
        media_dir: str = "./data/media"
        s3_endpoint: str = ""
        s3_bucket: str = "athletelens-media"

        pose_model_path: str = "./data/models/pose_landmarker_heavy.task"

        llm_provider: str = "template"
        llm_model: str = "gemini-2.5-flash"
        gemini_api_key: str = ""
        nvidia_api_key: str = ""
        ollama_host: str = "http://localhost:11434"

        jwt_secret: str = "dev-only-secret-change-in-production"
        jwt_algorithm: str = "HS256"
        jwt_expire_minutes: int = 480

        log_level: str = "INFO"
        cors_origins: str = DEFAULT_CORS

        @property
        def cors_origin_list(self) -> List[str]:
            return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

        @property
        def media_root(self) -> Path:
            p = Path(self.media_dir)
            p.mkdir(parents=True, exist_ok=True)
            return p

except ImportError:

    class Settings(BaseModel):  # type: ignore[no-redef]
        database_url: str = Field(default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///./data/athletelens.db"))
        redis_url: str = Field(default_factory=lambda: os.getenv("REDIS_URL", "redis://localhost:6379/0"))
        use_arq_queue: bool = Field(default_factory=lambda: os.getenv("USE_ARQ_QUEUE", "false").lower() == "true")

        storage_backend: str = Field(default_factory=lambda: os.getenv("STORAGE_BACKEND", "local"))
        media_dir: str = Field(default_factory=lambda: os.getenv("MEDIA_DIR", "./data/media"))
        s3_endpoint: str = Field(default_factory=lambda: os.getenv("S3_ENDPOINT", ""))
        s3_bucket: str = Field(default_factory=lambda: os.getenv("S3_BUCKET", "athletelens-media"))

        pose_model_path: str = Field(default_factory=lambda: os.getenv("POSE_MODEL_PATH", "./data/models/pose_landmarker_heavy.task"))

        llm_provider: str = Field(default_factory=lambda: os.getenv("LLM_PROVIDER", "template"))
        llm_model: str = Field(default_factory=lambda: os.getenv("LLM_MODEL", "gemini-2.5-flash"))
        gemini_api_key: str = Field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
        nvidia_api_key: str = Field(default_factory=lambda: os.getenv("NVIDIA_API_KEY", ""))
        ollama_host: str = Field(default_factory=lambda: os.getenv("OLLAMA_HOST", "http://localhost:11434"))

        jwt_secret: str = Field(default_factory=lambda: os.getenv("JWT_SECRET", "dev-only-secret-change-in-production"))
        jwt_algorithm: str = Field(default_factory=lambda: os.getenv("JWT_ALGORITHM", "HS256"))
        jwt_expire_minutes: int = Field(default_factory=lambda: int(os.getenv("JWT_EXPIRE_MINUTES", "480")))

        log_level: str = Field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
        cors_origins: str = Field(default_factory=lambda: os.getenv("CORS_ORIGINS", DEFAULT_CORS))

        @property
        def cors_origin_list(self) -> List[str]:
            return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

        @property
        def media_root(self) -> Path:
            p = Path(self.media_dir)
            p.mkdir(parents=True, exist_ok=True)
            return p


settings = Settings()
