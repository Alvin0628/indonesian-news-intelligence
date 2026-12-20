"""Regression: ANTARA v2 changes weak Bursa labels without touching other sources."""
from datetime import datetime, timezone
from sqlalchemy import create_engine, select
from newsintel.pipelines import labeling
from newsintel.storage import models as m


def test_bursa_remap_preview_apply_conflicts_protection_and_idempotence():
    engine = create_engine('sqlite://')
    m.metadata.create_all(engine)
    now = datetime(2026, 12, 11, tzinfo=timezone.utc)
    rows = [
        ('bursa_only', 'antara', ['bursa'], 'finance', 'mapping_candidate', None),
        ('finansial_only', 'antara', ['finansial'], 'finance', 'mapping_candidate', None),
        ('both', 'antara', ['bursa','finansial'], 'finance', 'mapping_candidate', None),
        ('business', 'antara', ['bisnis'], 'business', 'mapping_candidate', None),
        ('verified', 'antara', ['bursa'], 'finance', 'human_verified', 'finance'),
        ('excluded', 'antara', ['bursa'], 'finance', 'excluded', None),
        ('unknown', 'antara', [], None, 'review_required', None),
        ('cnn_finance', 'cnn_indonesia', ['keuangan'], 'finance', 'mapping_candidate', None),
        ('idx_market', 'idxchannel', ['market-news'], 'market_news', 'mapping_candidate', None),
        ('media_politics', 'media_indonesia', ['politik-dan-hukum'], 'politics', 'mapping_candidate', None),
    ]
    old_policies = {'antara':'antara-channel-v1', 'cnn_indonesia':'cnn-channel-v1', 'idxchannel':'idx-channel-v2', 'media_indonesia':'media-channel-v1'}
    with engine.begin() as c:
        c.execute(m.publishers.insert(), [{'id': source} for source in old_policies])
        c.execute(m.runs.insert().values(id='sample', mode='backfill', status='completed', started_at=now))
        for i, (url, source, channels, candidate, status, verified) in enumerate(rows):
            c.execute(m.registry.insert().values(url=url, source=source, status='parsed'))
            c.execute(m.articles.insert().values(url=url, source=source, title='Synthetic', main_text='Synthetic editorial body', published_at=now, content_hash=f'{i:064x}'))
            c.execute(m.raw.insert().values(url=url, object_key=f'raw/{url}', sha256='x'))
            c.execute(m.labels.insert().values(url=url, candidate_label=candidate, verified_label=verified, status=status, label_policy_version=old_policies[source]))
            for ch in channels:
                c.execute(m.discoveries.insert().values(article_url=url, source=source, run_id='sample', channel=ch, listing_url='https://example.com/index', page_number=1, discovered_at=now))
    def state():
        with engine.connect() as c:
            return {r.url: tuple(r) for r in c.execute(select(m.labels)).all()}
    before = state()
    preview = labeling.label(engine, 'antara')
    assert preview['policy_version'] == 'antara-channel-v2'
    assert preview['candidate_counts'] == {'market_news':1, 'finance':1, 'business':1}
    assert preview['counts'] == {'mapping_candidate':3, 'label_conflict':1, 'protected':2, 'review_required':1}
    assert state() == before
    assert labeling.label(engine, 'antara', apply=True)['applied']
    after = state()
    with engine.connect() as c:
        data = {r.url:r for r in c.execute(select(m.labels))}
        assert data['bursa_only'].candidate_label == 'market_news'
        assert data['finansial_only'].candidate_label == 'finance'
        assert data['business'].candidate_label == 'business'
        assert data['both'].candidate_label is None and data['both'].status == 'label_conflict'
        assert data['unknown'].status == 'review_required'
        for url in ('bursa_only','finansial_only','business','both','unknown'):
            assert data[url].label_policy_version == 'antara-channel-v2'
        for table in (m.articles, m.raw, m.registry):
            assert len(c.execute(select(table)).all()) == len(rows)
    for url in ('verified','excluded','cnn_finance','idx_market','media_politics'):
        assert after[url] == before[url]
    labeling.label(engine, 'antara', apply=True)
    assert state() == after
