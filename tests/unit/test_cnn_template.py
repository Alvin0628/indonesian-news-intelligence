from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine, select
from newsintel.ingestion.sources import cnn_indonesia as cnn
from newsintel.ingestion.discovery import discover
from newsintel.pipelines import acquisition
from newsintel.storage import models as m
import yaml
from pathlib import Path

BASE='https://www.cnnindonesia.com'
INDEX=BASE+'/bisnis/indeks/40'
ARTICLE=BASE+'/ekonomi/20261210120000-92-123456/test'
def listing(page):
    return f'<link rel="canonical" href="{INDEX}"><div class="w-leftcontent"><div class="flex flex-col gap-5"><article><a href="{ARTICLE}">News</a></article></div></div><a class="bg-cnn_red" dtr-evt="halaman">{page}</a><aside><a href="{BASE}/nasional/20261210120000-1-123/other">Other</a></aside>'
def article():
    return '<meta property="og:title" content="Test"><meta property="article:published_time" content="2026-12-10T12:00:00+07:00"><meta name="subkanal" content="bisnis"><div id="article-content-body" class="detail__body-text"><strong>Jakarta, CNN Indonesia</strong> -- <p>'+('Editorial content '*20)+'</p><table class="linksisip"><tr><td><p>Related noise</p></td></tr></table><p>[Gambas:Video CNN]</p></div>'
def test_scope_and_parser():
    assert discover(listing(1),INDEX,cnn)==[ARTICLE]
    cnn.validate_listing(listing(1),INDEX,1)
    with pytest.raises(ValueError): cnn.validate_listing(listing(1),INDEX+'?page=2',2)
    a=cnn.parse_article(article()); assert a.raw_category=='bisnis' and a.dateline=='Jakarta, CNN Indonesia' and 'Related noise' not in a.main_text and 'Gambas' not in a.main_text
    with pytest.raises(ValueError): cnn.parse_article('<article>wrong</article>')
def test_cnn_end_to_end(monkeypatch,tmp_path):
    cfg=yaml.safe_load(Path('configs/ingestion.yaml').read_text()); cfg['publishers']['cnn_indonesia']['approved']=True
    monkeypatch.chdir(tmp_path); Path('configs').mkdir(); Path('configs/ingestion.yaml').write_text(yaml.safe_dump(cfg)); p=Path('src/newsintel/config/labels');p.mkdir(parents=True);(p/'label_map.yaml').write_text('source_category_mappings: {cnn_indonesia: []}')
    e=create_engine('sqlite://');m.metadata.create_all(e); calls=[]
    class Fetch:
        def __init__(self,*args): pass
        def get(self,url):
            calls.append(url);return (article() if url==ARTICLE else listing(1)).encode()
        def close(self): pass
    class Store:
        def save(self,source,html): return 'test','hash'
    monkeypatch.setattr(acquisition,'Fetcher',Fetch)
    start=datetime(2026,1,1,tzinfo=timezone.utc);end=datetime(2026,12,12,tzinfo=timezone.utc)
    acquisition.run(e,None,'cnn_indonesia',start,end,'backfill',20,'bisnis',1,True)
    result=acquisition.run(e,Store(),'cnn_indonesia',start,end,'recovery',20,'bisnis')
    assert result['parsed']==1 and calls==[INDEX,ARTICLE]
    with e.connect() as c:
        assert c.execute(select(m.labels.c.candidate_label)).scalar_one()=='business'
        assert c.execute(select(m.discoveries.c.channel)).scalar_one()=='bisnis'
