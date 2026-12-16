import logging
from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

# pool_pre_ping checks dead connections, common with local XAMPP MySQL restarts.
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _ensure_database_exists() -> None:
    """Create the database when it is missing (fresh XAMPP install)."""
    url = make_url(settings.database_url)
    if not url.database:
        return

    server_url = URL.create(
        drivername=url.drivername,
        username=url.username,
        password=url.password,
        host=url.host,
        port=url.port,
        query=url.query,
    )
    server_engine = create_engine(server_url, pool_pre_ping=True)
    try:
        with server_engine.connect() as connection:
            database_name = url.database.replace("`", "``")
            connection.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{database_name}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
    finally:
        server_engine.dispose()


def _add_missing_columns() -> None:
    """Add new nullable columns to existing tables (simple migration).

    Alembic is installed, but this project runs from a fresh database often.
    Adding these columns here keeps older local databases working.
    """
    inspector = inspect(engine)
    if "documents" not in inspector.get_table_names():
        return

    existing = {column["name"] for column in inspector.get_columns("documents")}
    additions = {
        "ocr_pages": "LONGTEXT NULL",
        "ocr_failures": "LONGTEXT NULL",
    }

    with engine.begin() as connection:
        for name, ddl in additions.items():
            if name not in existing:
                connection.execute(
                    text(f"ALTER TABLE documents ADD COLUMN {name} {ddl}")
                )


def init_db() -> None:
    """Create the database and tables if they do not exist."""
    from app.db import models  # noqa: F401  # Registers models with Base

    try:
        _ensure_database_exists()
    except SQLAlchemyError:
        # The database may already exist. If MySQL is offline,
        # create_all below reports the real connection error.
        logger.debug("Skipping database auto-create.", exc_info=True)

    Base.metadata.create_all(bind=engine)
    _add_missing_columns()
