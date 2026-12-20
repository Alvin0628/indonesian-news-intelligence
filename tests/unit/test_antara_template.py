"""Offline regression checks for the scoped ANTARA template."""
import csv
from datetime import datetime, timezone
from pathlib import Path
import importlib.util
import pytest
from sqlalchemy import create_engine, select, inspect
from alembic.migration import MigrationContext
from alembic.operations import Operations
from newsintel.ingestion.sources import antara
from newsintel.ingestion.discovery import discover
from newsintel.ingestion.backfill import numbered_collect
from newsintel.pipelines import acquisition, quality
from newsintel.pipelines.labeling import resolve, label, channel_mapping
from newsintel.storage import models as m


BASE='https://www.antaranews.com'
NOW=datetime(2026,12,11,10,tzinfo=timezone.utc)
URL=BASE+'/berita/123/editorial'
BODY='A substantive editorial paragraph about domestic political institutions. '*4


def article():
    return f'''<meta property="og:title" content="Test"><meta property="article:published_time" content="2026-12-11T17:00:00+07:00"><meta property="article:section" content="Indonesia">
    <div class="wrap__article-detail-content post-content"><p>Jakarta (ANTARA) - {BODY}<br><strong>Baca juga:</strong> <a href="/berita/999/other">Other</a></p>
    <p><script>ad text</script><ins>ad text</ins></p><p>Second editorial paragraph.</p><p class="text-muted mt-2 small">Pewarta: A<br>Editor: B<br>Copyright © ANTARA 2026</p>
    <p class="alert alert-info mt-2 small">Dilarang keras mengambil konten</p></div>'''.encode()


def listing(path='/politik', page=1, url=URL, heading='post_title post_title_medium'):
    return f'''<link rel="canonical" href="{BASE}{path}"><section><div class="col-md-8"><div class="wrapper__list__article">
    <div class="card__post-carousel"><h2><a href="/berita/888/featured">featured</a></h2></div>
    <div class="card__post-list"><h2 class="{heading}"><a href="{url}?utm_source=test">editorial</a></h2></div>
    <div class="card__post-list"><h2><a href="/video/123/video">video</a></h2></div></div></div><aside><a href="/berita/999/sidebar">sidebar</a></aside></section>
    <ul class="pagination"><li class="active"><a href="#">{page}</a></li></ul>'''.encode()


@pytest.mark.parametrize('path,heading',[('/politik','post_title post_title_medium'),('/tekno','post_title post_title_medium'),('/dunia','post_title post_title_medium'),('/ekonomi/bisnis','h5'),('/ekonomi/bursa','h5'),('/ekonomi/finansial','h5')])
def test_scoped_channels(path,heading):
    html=listing(path,heading=heading)
    antara.validate_listing(html,BASE+path,1)
    assert discover(html,BASE+path,antara)==[URL]


def test_parser_removes_noise_and_preserves_metadata():
    a=antara.parse_article(article())
    assert a.main_text==BODY.strip()+'\nSecond editorial paragraph.'
    assert a.raw_category=='Indonesia' and a.dateline=='Jakarta (ANTARA)'
    assert a.parser_version==antara.PARSER_VERSION


def test_parser_fails_closed():
    with pytest.raises(ValueError,match='body container missing'):
        antara.parse_article(b'<article><p>not verified</p></article>')


def test_pagination_validates_identity():
    with pytest.raises(ValueError,match='page number mismatch'):
        antara.validate_listing(listing(),BASE+'/politik/2',2)
    with pytest.raises(ValueError,match='channel mismatch'):
        antara.validate_listing(listing('/tekno'),BASE+'/politik',1)


def test_numbered_callback_uses_verified_first_url():
    class Fetch:
        def get(self,url): return {BASE+'/politik':listing(), BASE+'/politik/2':listing(page=2,url=BASE+'/berita/124/other')}[url]
    out=[]
    channels=[dict(name='politik',first_url=BASE+'/politik',url_template=BASE+'/politik/{page}')]
    urls,pages,truncated,_=numbered_collect(Fetch(),antara,channels,2,lambda *args:out.append(args))
    assert len(urls)==pages==2 and truncated
    assert out[0]==([URL],'politik',BASE+'/politik',1)
    assert out[1][2:]==(BASE+'/politik/2',2)


@pytest.mark.parametrize('channels,expected',[(['politik'],('politics','mapping_candidate')),(['finansial'],('finance','mapping_candidate')),(['bursa'],('market_news','mapping_candidate')),(['finansial','bursa'],(None,'label_conflict')),(['politik','bisnis'],(None,'label_conflict')),([], (None,'review_required')),(['politIK'],(None,'review_required'))])
def test_label_resolution(channels,expected):
    assert resolve(channels,channel_mapping('antara'))[:2]==expected


def migration(name):
    f=Path('db/migrations/versions')/name
    spec=importlib.util.spec_from_file_location(f.stem,f);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def test_additive_migration_preserves_rows():
    e=create_engine('sqlite://')
    first=migration('0001_ingestion.py'); second=migration('0002_antara_template.py')
    with e.begin() as c, Operations.context(MigrationContext.configure(c)):
        first.upgrade()
        c.execute(first.publishers.insert().values(id='antara'))
        c.execute(first.registry.insert().values(url=URL,source='antara',status='parsed'))
        c.execute(first.articles.insert().values(url=URL,source='antara',title='Existing'))
        second.upgrade()
        assert c.execute(select(m.articles.c.title,m.articles.c.dateline)).one()==('Existing',None)
        assert 'article_discoveries' in inspect(c).get_table_names()
        second.downgrade()
        assert c.execute(select(first.articles.c.title)).scalar_one()=='Existing'


def test_acquisition_provenance_conflicts_and_protection(monkeypatch,tmp_path):
    e=create_engine('sqlite://');m.metadata.create_all(e)
    class FakeFetcher:
        def __init__(self,*args): pass
        def get(self,url):
            if url==URL: return article()
            if url==BASE+'/politik': return listing('/politik')
            if url==BASE+'/ekonomi/bisnis': return listing('/ekonomi/bisnis')
            raise AssertionError('unexpected URL '+url)
        def close(self): pass
    class FakeStore:
        def save(self,source,html): return ('key','sha')
        def read(self,key,sha): return article()
    monkeypatch.setattr(acquisition,'Fetcher',FakeFetcher)
    start=datetime(2026,1,1,tzinfo=timezone.utc);end=datetime(2026,12,12,tzinfo=timezone.utc)
    result=acquisition.run(e,FakeStore(),'antara',start,end,'backfill',5,'politik',1)
    assert result['parsed']==1 and result['failed']==0
    with e.connect() as c:
        assert c.execute(select(m.labels.c.candidate_label,m.labels.c.status)).one()==('politics','mapping_candidate')
    # Audit a candidate with blind sampling and score without changing label status.
    sample=quality.sample_labels(e,'antara',tmp_path/'review.csv',1)
    assert sample['sample_size']==1
    with open(sample['path'],encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    assert 'candidate_label' not in rows[0]
    rows[0]['human_label']='politics'
    with open(sample['path'],'w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
    assert quality.score_labels(sample['path'],sample['key'])['by_candidate']['politics']['agreement']==1
    result=acquisition.run(e,None,'antara',start,end,'backfill',5,'bisnis',1,True)
    assert result['attempted']==0
    with e.begin() as c:
        assert c.execute(select(m.discoveries.c.channel).order_by(m.discoveries.c.channel)).scalars().all()==['bisnis','politik']
        assert c.execute(select(m.labels.c.candidate_label,m.labels.c.status)).one()==(None,'label_conflict')
        assert len(c.execute(select(m.articles)).all())==1
        assert c.execute(select(m.registry.c.status)).scalar_one()=='parsed'
        c.execute(m.labels.update().values(status='human_verified',verified_label='politics'))
    label(e,'antara',True)
    with e.connect() as c:
        assert c.execute(select(m.labels.c.status,m.labels.c.verified_label)).one()==('human_verified','politics')
    assert quality.audit(e,'antara')['total']==1


def test_reparse_dry_run_and_apply(monkeypatch):
    # SQLite drops timezone metadata, so mock the parser timestamp as naive only in this test.
    e=create_engine('sqlite://');m.metadata.create_all(e)
    parsed=antara.parse_article(article()); naive=parsed.published_at.replace(tzinfo=None)
    monkeypatch.setattr(quality.antara,'parse_article',lambda _:parsed.model_copy(update={'published_at':naive}))
    with e.begin() as c:
        c.execute(m.publishers.insert().values(id='antara'));c.execute(m.registry.insert().values(url=URL,source='antara',status='parsed'))
        c.execute(m.articles.insert().values(url=URL,source='antara',title=parsed.title,main_text='legacy dirty',published_at=naive,parser_version='0.1',raw_category='Indonesia'))
        c.execute(m.raw.insert().values(url=URL,object_key='key',sha256='sha'))
    class FakeStore:
        def read(self,*args): return article()
    assert quality.reparse(e,FakeStore(),'antara')['counts']['would_reparse']==1
    with e.connect() as c: assert c.execute(select(m.articles.c.main_text)).scalar_one()=='legacy dirty'
    assert quality.reparse(e,FakeStore(),'antara',True)['counts']['reparsed']==1
    assert quality.reparse(e,FakeStore(),'antara',True)['selected']==0
    with e.connect() as c: assert c.execute(select(m.articles.c.main_text,m.articles.c.dateline,m.articles.c.content_hash)).one()==(parsed.main_text,parsed.dateline,quality.content_hash(parsed.main_text))
