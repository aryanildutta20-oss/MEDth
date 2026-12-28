"""SQLAlchemy engine, session factory, and PostgreSQL RLS context binder."""
from __future__ import annotations

from typing import Generator, Optional

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


connect_args = {}
if settings.is_sqlite:
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
    future=True,
)

# Enforce foreign keys on SQLite
if settings.is_sqlite:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def set_rls_context(
    db: Session,
    user_id: Optional[str] = None,
    role: Optional[str] = None,
    hospital_id: Optional[str] = None,
) -> None:
    """Bind tenant context per transaction on PostgreSQL so RLS policies execute."""
    if not settings.is_postgres:
        return
    if user_id:
        db.execute(text("SELECT set_config('app.current_user_id', :v, true)"), {"v": user_id})
    if role:
        db.execute(text("SELECT set_config('app.current_role', :v, true)"), {"v": role})
    if hospital_id:
        db.execute(text("SELECT set_config('app.current_hospital_id', :v, true)"), {"v": hospital_id})


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
