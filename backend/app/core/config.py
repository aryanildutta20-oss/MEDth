from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ENVIRONMENT: str = "development"
    APP_NAME: str = "MEDth"
    APP_VERSION: str = "2.2.0"
    DEBUG: bool = True

    DATABASE_URL: str = "sqlite:///./medth_dev.db"

    SECRET_KEY: str = "dev-only-change-this-in-production-to-64-hex-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    ADMIN_SESSION_EXPIRE_MINUTES: int = 15
    FILE_SIGNING_SECRET: str = "dev-only-file-signing-secret-change-in-production"
    SIGNED_URL_TTL_SECONDS: int = 300
    FIELD_ENCRYPTION_KEY: str = ""

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080"

    STORAGE_BACKEND: str = "local"  # local | s3
    LOCAL_STORAGE_PATH: str = "./storage"
    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_BUCKET_NAME: str = "medth-vault"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_REGION: str = "ap-south-1"

    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    PAYMENT_PROVIDER: str = "mock"
    SMS_PROVIDER: str = "mock"
    EMAIL_PROVIDER: str = "mock"

    WEBRTC_STUN_URL: str = "stun:stun.l.google.com:19302"
    WEBRTC_TURN_URL: str = ""

    ABDM_ENV: str = "sandbox"
    ABDM_ENABLED: bool = False
    ABDM_BASE_URL: str = "https://dev.abdm.gov.in"
    ABDM_CLIENT_ID: str = ""
    ABDM_CLIENT_SECRET: str = ""
    ABDM_HIP_ID: str = ""
    ABDM_HIU_ID: str = ""

    ADMIN_MTLS_REQUIRED: bool = False
    ADMIN_ALLOWED_CIDRS: str = "127.0.0.1/32,10.0.0.0/8"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql")

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
