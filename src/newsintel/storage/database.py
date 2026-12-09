import os
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import insert

def engine(): return create_engine(os.environ['DATABASE_URL'],pool_pre_ping=True)
def upsert(conn,table,values,keys):
    stmt=insert(table).values(**values)
    updates={k:v for k,v in values.items() if k not in keys}
    conn.execute(stmt.on_conflict_do_update(index_elements=keys,set_=updates) if updates else stmt.on_conflict_do_nothing(index_elements=keys))
