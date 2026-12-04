import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import make_url

from app import models  # noqa: F401 - registers models with Base.metadata
from app.database import Base, connect_args_for, database_url


config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def include_object(object_, name, type_, reflected, compare_to):
    """Keep the API migration diff scoped away from Better Auth tables.

    Auth and resource models share the Supabase Postgres project by deployment
    choice, but Better Auth owns its own schema objects and migration history.
    Alembic must never propose dropping them.
    """
    if type_ == "table" and reflected and (
        name.startswith("auth_") or name == "jwks"
    ):
        return False

    return True


def migration_database_url() -> str:
    """Return the URL the migration should run against.

    ``ALEMBIC_DATABASE_URL`` overrides the application URL so migrations can
    be rehearsed against the guarded test database without ever touching the
    configured environment by accident.
    """
    return os.environ.get(
        "ALEMBIC_DATABASE_URL",
        database_url.render_as_string(hide_password=False),
    )


def run_migrations_offline() -> None:
    """Generate SQL without opening a database connection."""
    context.configure(
        url=migration_database_url(),
            target_metadata=target_metadata,
            literal_binds=True,
            dialect_opts={"paramstyle": "named"},
            compare_type=True,
            include_object=include_object,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations against the selected database."""
    url = make_url(migration_database_url())

    connectable = create_engine(
        url,
        connect_args=connect_args_for(url),
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            include_object=include_object,
        )

        with context.begin_transaction():
            context.run_migrations()

    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
