from alembic import context

from jobsense.db import make_engine
from jobsense.models import Base

# A URL set on the Alembic config (tests do this) wins over the environment.
url = context.config.get_main_option("sqlalchemy.url")

with make_engine(url).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
