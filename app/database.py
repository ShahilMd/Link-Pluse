from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_env


database_url = make_url(get_env.DATABASE_URL)
DATABASE_CONNECT_ARGS = {
    "connect_timeout": 10,
    "sslmode": "require",
}

# Use Psycopg 3 explicitly and require an encrypted connection to Supabase.
if database_url.drivername == "postgresql":
    database_url = database_url.set(drivername="postgresql+psycopg")


engine = create_engine(
    database_url,
    connect_args=DATABASE_CONNECT_ARGS,
    pool_size=5,  # Number of permanent connections to keep open in the pool
    max_overflow=10,  # Extra temporary connections allowed if pool_size is exhausted
    pool_timeout=30, # Seconds to wait for a connection from the pool before throwing a timeout error
    pool_recycle=1800,    # Recycles connections every 30 minutes (prevents drops from DB firewalls/idle timeouts)
    pool_pre_ping=True,  # Tests the connection's health before handing it out (handles dropped DB connections)
)


SessionLocal = sessionmaker(
    bind= engine,
    autoflush= False,
    autocommit = False
)

class Base(DeclarativeBase):
    pass



def get_db():
    db = SessionLocal()
    
    try:
        yield db
    finally:
        db.close()
