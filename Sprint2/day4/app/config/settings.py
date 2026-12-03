from typing import Any

from pydantic import Field, PrivateAttr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

from app.config.app_secrets import get_secrets


class Settings(BaseSettings):
    token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    token_algorithm: str = "HS256"
    allowed_cors_origins: str = "http://localhost:3000"
    api_version: str = "v1"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "film_review"
    database_url_override: str | None = Field(
        default=None,
        validation_alias="DATABASE_URL",
    )

    # Redis Configuration & TTL
    redis_url: str = "redis://localhost:6379/0"
    film_cache_ttl_seconds: int = 60

    test_database_url: str | None = None

    aws_region: str = Field(default="us-east-1", validation_alias="AWS_DEFAULT_REGION")
    aws_secrets_endpoint_url: str | None = None
    aws_secrets_secret_name: str = "film-review/secrets"
    aws_s3_endpoint_url: str | None = Field(default=None, validation_alias="AWS_S3_ENDPOINT_URL")
    s3_bucket_name: str = Field(default="film-review-storage", validation_alias="S3_BUCKET_NAME")
    aws_sqs_endpoint_url: str | None = Field(default=None, validation_alias="AWS_SQS_ENDPOINT_URL")
    sqs_queue_name: str = Field(default="review-events", validation_alias="SQS_QUEUE_NAME")
    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        populate_by_name=True,
    )

    _token_secret_key: str = PrivateAttr()
    _postgres_user: str = PrivateAttr()
    _postgres_password: str = PrivateAttr()

    def __init__(self, **values: Any) -> None:
        super().__init__(**values)
        secrets = get_secrets(self)
        self._token_secret_key = secrets["TOKEN_SECRET_KEY"]
        self._postgres_user = secrets["POSTGRES_USER"]
        self._postgres_password = secrets["POSTGRES_PASSWORD"]

    @property
    def token_secret_key(self) -> str:
        return self._token_secret_key

    @property
    def database_url(self) -> str:
        if self.database_url_override:
            return self.database_url_override

        return URL.create(
            "postgresql+asyncpg",
            username=self._postgres_user,
            password=self._postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        ).render_as_string(hide_password=False)


settings = Settings()
