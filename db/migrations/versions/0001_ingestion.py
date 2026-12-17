from alembic import op
from sqlalchemy import MetaData, Table, Column, String, Text, DateTime, Integer, ForeignKey, UniqueConstraint
metadata=MetaData()
def table(name,*cols): return Table(name,metadata,*cols)
publishers=table('publishers',Column('id',String,primary_key=True))
runs=table('scrape_runs',Column('id',String,primary_key=True),Column('mode',String),Column('status',String),Column('started_at',DateTime(timezone=True)))
registry=table('url_registry',Column('url',Text,primary_key=True),Column('source',ForeignKey('publishers.id')),Column('status',String),Column('error',Text))
items=table('scrape_run_items',Column('run_id',ForeignKey('scrape_runs.id'),primary_key=True),Column('url',ForeignKey('url_registry.url'),primary_key=True),Column('status',String),Column('error',Text))
raw=table('raw_documents',Column('url',ForeignKey('url_registry.url'),primary_key=True),Column('object_key',Text,nullable=False),Column('sha256',String,nullable=False))
articles=table('articles',Column('url',ForeignKey('url_registry.url'),primary_key=True),Column('source',String),Column('title',Text),Column('main_text',Text),Column('published_at',DateTime(timezone=True)),Column('scraped_at',DateTime(timezone=True)),Column('raw_category',String),Column('parser_version',String),Column('content_hash',String,index=True))
labels=table('article_labels',Column('url',ForeignKey('articles.url'),primary_key=True),Column('candidate_label',String),Column('verified_label',String),Column('status',String))
coverage=table('ingestion_coverage',Column('run_id',ForeignKey('scrape_runs.id'),primary_key=True),Column('source',String,primary_key=True),Column('start_at',DateTime(timezone=True)),Column('end_at',DateTime(timezone=True)),Column('discovered',Integer),Column('status',String))
revision='0001'
down_revision=None
branch_labels=None
depends_on=None
def upgrade(): metadata.create_all(op.get_bind())
def downgrade(): metadata.drop_all(op.get_bind())
