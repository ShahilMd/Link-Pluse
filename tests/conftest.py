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

# The auth server publishes its signing keys on a JWKS endpoint. The tests
# replace the fetcher with a local key pair, so the real verification path
# is exercised without a running auth server.
AUTH_ISSUER = "https://auth.links.test"
AUTH_AUDIENCE = "https://auth.links.test"
AUTH_JWKS_URL = "https://auth.links.test/api/auth/jwks"
AUTH_KEY_ID = "test-signing-key"

os.environ["AUTH_JWKS_URL"] = AUTH_JWKS_URL
os.environ["AUTH_ISSUER"] = AUTH_ISSUER
os.environ["AUTH_AUDIENCE"] = AUTH_AUDIENCE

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

@pytest.fixture(scope="session")
def signing_key():
    """The key pair the tests sign tokens with."""
    from cryptography.hazmat.primitives.asymmetric import rsa

    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="session", autouse=True)
def auth_keys(monkeypatch_session, signing_key):
    """Serve the test key pair to the token verifier."""
    import json

    from jwt.algorithms import RSAAlgorithm

    from app.auth import jwks as jwks_module

    public_jwk = json.loads(RSAAlgorithm.to_jwk(signing_key.public_key()))

    public_jwk.update({"kid": AUTH_KEY_ID, "alg": "RS256", "use": "sig"})

    key = jwks_module.RSAAlgorithm.from_jwk(json.dumps(public_jwk))

    def fake_fetch(self):
        return {AUTH_KEY_ID: key}

    monkeypatch_session.setattr(jwks_module.JwksCache, "_fetch", fake_fetch)


@pytest.fixture(scope="session")
def monkeypatch_session():
    """A session scoped monkeypatch, used to patch the key fetcher."""
    from _pytest.monkeypatch import MonkeyPatch

    patcher = MonkeyPatch()

    yield patcher

    patcher.undo()


def make_token(
    signing_key,
    *,
    user_id: str = "auth-user-1",
    email: str = "creator@links.test",
    email_verified: bool = True,
    expires_in: int = 3600,
    issuer: str | None = None,
    audience: str | None = None,
) -> str:
    """Mint a token the way the auth server would."""
    import time

    import jwt

    now = int(time.time())

    payload = {
        "sub": user_id,
        "email": email,
        "emailVerified": email_verified,
        "name": "Test Creator",
        "iat": now,
        "exp": now + expires_in,
        "iss": issuer if issuer is not None else AUTH_ISSUER,
        "aud": audience if audience is not None else AUTH_AUDIENCE,
    }

    return jwt.encode(
        payload,
        signing_key,
        algorithm="RS256",
        headers={"kid": AUTH_KEY_ID},
    )


@pytest.fixture
def auth_token(signing_key):
    """A token for the default creator."""

    def _token(**overrides):
        return make_token(signing_key, **overrides)

    return _token


@pytest.fixture
def client(test_connection, signing_key):
    """A client that acts as the signed in creator."""

    def override_get_db():
        with Session(
            bind=test_connection,
            join_transaction_mode="create_savepoint",
        ) as session:
            yield session

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db

    token = make_token(signing_key)

    try:
        with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as test_client:
            yield test_client
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override


@pytest.fixture
def client_factory(test_connection, signing_key):
    """Build a client that acts as a chosen creator."""

    def _make(**token_overrides):
        def override_get_db():
            with Session(
                bind=test_connection,
                join_transaction_mode="create_savepoint",
            ) as session:
                yield session

        previous_override = app.dependency_overrides.get(get_db)
        app.dependency_overrides[get_db] = override_get_db

        token = make_token(signing_key, **token_overrides)

        return TestClient(app, headers={"Authorization": f"Bearer {token}"})

    return _make


@pytest.fixture
def anonymous_client(test_connection):
    """A client without any credentials."""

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
