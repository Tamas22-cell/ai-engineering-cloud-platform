from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True)

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/aiplatform"

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Normalize provider PostgreSQL URLs for SQLAlchemy's asyncpg driver."""
        if not isinstance(value, str):
            return value

        if value.startswith("postgres://"):
            value = "postgresql+asyncpg://" + value[len("postgres://"):]
        elif value.startswith("postgresql://"):
            value = "postgresql+asyncpg://" + value[len("postgresql://"):]

        # asyncpg expects "ssl", not libpq's "sslmode". It also does not
        # support libpq's "channel_binding" URL parameter. Leaving either
        # parameter in the URL makes SQLAlchemy pass an unsupported keyword
        # to asyncpg.connect() during application startup.
        parts = urlsplit(value)
        query_items = parse_qsl(parts.query, keep_blank_values=True)
        has_ssl = any(key.lower() == "ssl" for key, _ in query_items)
        normalized_query = []

        for key, item_value in query_items:
            normalized_key = key.lower()
            if normalized_key == "sslmode":
                if not has_ssl:
                    normalized_query.append(("ssl", item_value))
                    has_ssl = True
            elif normalized_key == "channel_binding":
                # asyncpg negotiates TLS itself; it has no channel_binding
                # connect() argument. Drop this libpq-only option.
                continue
            else:
                normalized_query.append((key, item_value))

        return urlunsplit(
            (parts.scheme, parts.netloc, parts.path, urlencode(normalized_query), parts.fragment)
        )

    database_pool_size: int = Field(default=5, ge=1, le=32)
    database_max_overflow: int = Field(default=10, ge=0, le=32)
    database_pool_timeout: int = Field(default=5, ge=1, le=30)
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = "dev-secret-change-me-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    environment: str = "local"
    log_level: str = "INFO"
    max_concurrent_requests: int = Field(default=16, ge=1, le=128)
    max_concurrent_uploads: int = Field(default=2, ge=1, le=16)
    max_concurrent_probes: int = Field(default=4, ge=1, le=16)
    llm_provider: str = "ollama"
    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "qwen3:8b"
    ollama_rag_model: str = "qwen2.5:7b"
    rag_ollama_timeout: float = Field(default=45.0, ge=1, le=300)
    embedding_provider: str = "ollama"
    ollama_embedding_model: str = "nomic-embed-text"
    openai_api_key: str = ""
    hf_token: str = ""
    hf_base_url: str = "https://router.huggingface.co/v1"
    hf_model: str = "Qwen/Qwen3.5-9B"
    cors_origins: str = "http://localhost:3000,https://ai-engineering-cloud-platform.vercel.app"

    @field_validator("environment")
    @classmethod
    def normalize_environment(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("cors_origins")
    @classmethod
    def reject_wildcard_origins(cls, value: str) -> str:
        if "*" in [origin.strip() for origin in value.split(",")]:
            raise ValueError("Wildcard CORS origins are not allowed")
        return value

    @model_validator(mode="after")
    def validate_production_security(self):
        if self.environment.lower() in {"production", "prod"}:
            if (
                len(self.secret_key) < 32
                or self.secret_key != self.secret_key.strip()
                or any(c.isspace() or not c.isprintable() for c in self.secret_key)
                or len(set(self.secret_key)) < 8
                or self.secret_key.casefold().startswith(("dev-secret", "change-me", "changeme", "replace-me"))
                or any(
                    self.secret_key == (self.secret_key[:period] * ((len(self.secret_key) + period - 1) // period))[:len(self.secret_key)]
                    for period in range(1, min(16, len(self.secret_key) // 2) + 1)
                )
            ):
                raise ValueError("Production SECRET_KEY must be a strong, unique secret")
            if self.algorithm != "HS256":
                raise ValueError("Unsupported JWT algorithm")
        return self


settings = Settings()
