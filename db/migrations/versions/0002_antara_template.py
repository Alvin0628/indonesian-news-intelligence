"""Add provenance and parser/label metadata; no article rows deleted."""
from alembic import op
import sqlalchemy as sa
revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('articles', sa.Column('dateline', sa.Text()))
    op.add_column('article_labels', sa.Column('label_policy_version', sa.String()))
    op.add_column('article_labels', sa.Column('label_notes', sa.Text()))
    op.create_table('article_discoveries',
        sa.Column('discovery_id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('article_url', sa.Text(), sa.ForeignKey('url_registry.url'), nullable=False),
        sa.Column('run_id', sa.String(), sa.ForeignKey('scrape_runs.id'), nullable=False),
        sa.Column('source', sa.String(), sa.ForeignKey('publishers.id'), nullable=False),
        sa.Column('channel', sa.String(), nullable=False),
        sa.Column('listing_url', sa.Text(), nullable=False),
        sa.Column('page_number', sa.Integer(), nullable=False),
        sa.Column('discovered_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('article_url','run_id','channel','listing_url','page_number',name='uq_article_discovery_observation'))
    op.create_index('ix_article_discoveries_article_url','article_discoveries',['article_url'])


def downgrade():
    op.drop_table('article_discoveries')
    op.drop_column('article_labels','label_notes')
    op.drop_column('article_labels','label_policy_version')
    op.drop_column('articles','dateline')
