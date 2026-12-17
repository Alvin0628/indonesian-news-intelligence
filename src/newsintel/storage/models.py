from sqlalchemy import MetaData, Table, Column, String, Text, DateTime, Integer, ForeignKey, UniqueConstraint
metadata=MetaData()
def table(name,*cols): return Table(name,metadata,*cols)
publishers=table('publishers',Column('id',String,primary_key=True))
runs=table('scrape_runs',Column('id',String,primary_key=True),Column('mode',String),Column('status',String),Column('started_at',DateTime(timezone=True)))
registry=table('url_registry',Column('url',Text,primary_key=True),Column('source',ForeignKey('publishers.id')),Column('status',String),Column('error',Text))
items=table('scrape_run_items',Column('run_id',ForeignKey('scrape_runs.id'),primary_key=True),Column('url',ForeignKey('url_registry.url'),primary_key=True),Column('status',String),Column('error',Text))
raw=table('raw_documents',Column('url',ForeignKey('url_registry.url'),primary_key=True),Column('object_key',Text,nullable=False),Column('sha256',String,nullable=False))
articles=table('articles',Column('url',ForeignKey('url_registry.url'),primary_key=True),Column('source',String),Column('title',Text),Column('main_text',Text),Column('published_at',DateTime(timezone=True)),Column('scraped_at',DateTime(timezone=True)),Column('raw_category',String),Column('parser_version',String),Column('content_hash',String,index=True),Column('dateline',Text))
labels=table('article_labels',Column('url',ForeignKey('articles.url'),primary_key=True),Column('candidate_label',String),Column('verified_label',String),Column('status',String),Column('label_policy_version',String),Column('label_notes',Text))
coverage=table('ingestion_coverage',Column('run_id',ForeignKey('scrape_runs.id'),primary_key=True),Column('source',String,primary_key=True),Column('start_at',DateTime(timezone=True)),Column('end_at',DateTime(timezone=True)),Column('discovered',Integer),Column('status',String))

# One URL can have multiple independently observed listing memberships.
discoveries=table('article_discoveries',
    Column('discovery_id',Integer,primary_key=True,autoincrement=True),
    Column('article_url',ForeignKey('url_registry.url'),nullable=False,index=True),
    Column('run_id',ForeignKey('scrape_runs.id'),nullable=False),
    Column('source',ForeignKey('publishers.id'),nullable=False),
    Column('channel',String,nullable=False),
    Column('listing_url',Text,nullable=False),
    Column('page_number',Integer,nullable=False),
    Column('discovered_at',DateTime(timezone=True),nullable=False),
    UniqueConstraint('article_url','run_id','channel','listing_url','page_number',name='uq_article_discovery_observation'))
