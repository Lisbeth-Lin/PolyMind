from alembic import context
from packages.polymind_core.store import M,engine
with engine.connect() as connection:
    context.configure(connection=connection,target_metadata=M)
    with context.begin_transaction():context.run_migrations()
