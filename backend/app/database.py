import os
from pathlib import Path

from fastapi import Request
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def get_database_url() -> str:
    configured_url = os.getenv("EXITDRILL_DATABASE_URL")

    if configured_url:
        return configured_url

    project_root = Path(__file__).resolve().parents[2]
    data_directory = project_root / "data"
    data_directory.mkdir(parents=True, exist_ok=True)

    return f"sqlite:///{data_directory / 'exitdrill.db'}"


def build_engine(database_url: str):
    connect_args = {}

    if database_url.startswith("sqlite:"):
        connect_args["check_same_thread"] = False

    engine = create_engine(
        database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
    )

    if database_url.startswith("sqlite:"):

        @event.listens_for(engine, "connect")
        def enable_foreign_keys(connection, connection_record):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys = ON")
            cursor.close()

    return engine


def get_session(request: Request):
    session_factory = request.app.state.session_factory

    with session_factory() as session:
        yield session
