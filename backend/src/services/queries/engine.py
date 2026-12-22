"""The database engine and sessions. Only queries open sessions (docs/CODE_RULES.md §1)."""

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


@contextmanager
def get_db(db: Session | None = None) -> Generator[Session]:
    """A session for one query function: the caller's `db` to join its transaction, else a new
    one that is closed afterwards (the function commits what it writes)."""
    if db is not None:
        yield db
        return
    with SessionLocal() as session:
        yield session
