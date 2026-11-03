import pytest
from dotenv import dotenv_values
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.engine import make_url
from fastapi.testclient import TestClient
from app.main import app
from app.database import get_db, Base
from app import models as _models


config = dotenv_values(".env.test")
TEST_DATABASE_URL = config["TEST_DATABASE_URL"]


url = make_url(TEST_DATABASE_URL)  # pyright: ignore[reportArgumentType]

if (
    url.host != "127.0.0.1" or
    url.port != 5433 or
    url.database != "linkpulse_test"
):
    raise RuntimeError("Unsafe test database configuration")




@pytest.fixture(scope="session")
def test_engine():
    engine = create_engine(TEST_DATABASE_URL) # pyright: ignore[reportArgumentType]

    yield engine

    engine.dispose()




@pytest.fixture(scope="session")
def test_table(test_engine):
    Base.metadata.create_all(bind=test_engine)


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
        
