from alembic import context
from dotenv import load_dotenv
from newsintel.storage.database import engine
from newsintel.storage.models import metadata
load_dotenv()
with engine().connect() as connection:
    context.configure(connection=connection,target_metadata=metadata)
    with context.begin_transaction(): context.run_migrations()
