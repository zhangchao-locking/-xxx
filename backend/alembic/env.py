"""Alembic env placeholder — use `python -m app.db.init_db` for phase 1."""

from logging.config import fileConfig

from alembic import context

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = None


def run_migrations_offline() -> None:
    context.configure(url=config.get_main_option("sqlalchemy.url"), literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    raise RuntimeError("Configure Alembic with app metadata before online migrations.")


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()