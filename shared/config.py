"""Конфиг сервиса — всё из переменных окружения Azure Function App Settings."""
import os
from dataclasses import dataclass


def _bool(name: str, default: bool = False) -> bool:
    v = os.getenv(name)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "y", "on")


@dataclass(frozen=True)
class DBConfig:
    host: str
    port: int
    database: str
    user: str
    password: str
    sslmode: str = "require"  # Azure PG требует SSL


@dataclass(frozen=True)
class SMTPConfig:
    host: str
    port: int
    user: str
    password: str
    use_tls: bool
    sender: str
    recipients: list  # list[str]


@dataclass(frozen=True)
class ScreenerConfig:
    min_marketcap: float
    require_medium: bool
    require_long: bool


@dataclass(frozen=True)
class StorageConfig:
    """Azure Blob Storage для презентаций (карточек)."""
    connection_string: str
    container: str


def load_db() -> DBConfig:
    return DBConfig(
        host=os.environ["PG_HOST"],
        port=int(os.getenv("PG_PORT", "5432")),
        database=os.environ["PG_DATABASE"],
        user=os.environ["PG_USER"],
        password=os.environ["PG_PASSWORD"],
        sslmode=os.getenv("PG_SSLMODE", "require"),
    )


def load_smtp() -> SMTPConfig:
    raw = os.environ["EMAIL_RECIPIENTS"]  # запятая или ;
    recipients = [x.strip() for x in raw.replace(";", ",").split(",") if x.strip()]
    return SMTPConfig(
        host=os.environ["SMTP_HOST"],
        port=int(os.getenv("SMTP_PORT", "587")),
        user=os.environ["SMTP_USER"],
        password=os.environ["SMTP_PASSWORD"],
        use_tls=_bool("SMTP_USE_TLS", True),
        sender=os.environ["SMTP_SENDER"],
        recipients=recipients,
    )


def load_screener() -> ScreenerConfig:
    return ScreenerConfig(
        min_marketcap=float(os.getenv("SCREENER_MIN_MARKETCAP", "1000000000")),
        require_medium=_bool("SCREENER_REQUIRE_MEDIUM", True),
        require_long=_bool("SCREENER_REQUIRE_LONG", True),
    )


def load_storage() -> StorageConfig:
    return StorageConfig(
        connection_string=os.environ["AZURE_STORAGE_CONNECTION_STRING"],
        container=os.getenv("AZURE_STORAGE_CONTAINER", "recommendations"),
    )
