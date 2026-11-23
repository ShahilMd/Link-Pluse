import os

import pytest
from dotenv import dotenv_values
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.engine import make_url
from fastapi.testclient import TestClient


def _test_database_url() -> str:
    """Resolve the guarded test database URL.

    The environment variable wins so CI and local runs can point at the
    guarded instance without committing a credentials file.
    """
    from_environ = os.environ.get("TEST_DATABASE_URL")

    if from_environ:
        return from_environ

    config = dotenv_values(".env.test")
    return config["TEST_DATABASE_URL"]


TEST_DATABASE_URL = _test_database_url()


url = make_url(TEST_DATABASE_URL)  # pyright: ignore[reportArgumentType]

if (
    url.host != "127.0.0.1" or
    url.port != 5433 or
    url.database != "linkpulse_test"
):
    raise RuntimeError("Unsafe test database configuration")


# The application must never reach the configured production-like database
# while tests run. Point the application engine at the guarded test instance
# and pin the trusted public origin so short URL assertions are deterministic.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["PUBLIC_BASE_URL"] = "https://links.test"

from app.main import app  # noqa: E402 - must follow the environment setup
from app.database import get_db, Base, connect_args_for  # noqa: E402
from app import models as _models  # noqa: E402,F401 - registers the tables




@pytest.fixture(scope="session")
def test_engine():
    engine = create_engine(
        TEST_DATABASE_URL,  # pyright: ignore[reportArgumentType]
        connect_args=connect_args_for(url),
    )

    # The schema under test is the migrated schema, not a create_all copy.
    # Rebuilding from the migration chain proves the migrations apply on a
    # fresh database and keeps the models honest.
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import text

    os.environ["ALEMBIC_DATABASE_URL"] = TEST_DATABASE_URL

    alembic_config = Config("alembic.ini")

    # The version stamp is not part of the model metadata, so it has to be
    # cleared explicitly. Otherwise a stale stamp would make Alembic believe
    # the database is already at head while the tables are gone.
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version CASCADE"))

    Base.metadata.drop_all(bind=engine)
    command.upgrade(alembic_config, "head")

    yield engine

    engine.dispose()




@pytest.fixture(scope="session")
def test_table(test_engine):
    """Kept for tests that depend on the schema being present."""
    return test_engine



@pytest.fixture
def test_connection(test_engine, test_table):

    with test_engine.connect() as connection:
        transaction = connection.begin()

        try:
            yield connection
        finally:
            connection.rollback()



#  this helps to register a reusable pytest fixture

@pytest.fixture
def client(test_connection):

    def override_get_db():
        with Session(
            bind=test_connection,
            join_transaction_mode="create_savepoint",
        ) as session:
            yield session

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override
