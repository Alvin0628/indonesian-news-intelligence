import sys
from datetime import datetime, timezone
import httpx
import pytest
from sqlalchemy import create_engine, select
from newsintel import cli
from newsintel.ingestion import http_client
from newsintel.pipelines import acquisition
from newsintel.storage import models as m

BASE='https://www.antaranews.com'

@pytest.mark.parametrize('statuses,expected', [([500,200],2),([500,500,500],3),([302],1),([403],1),([429],1),([503],1)])
def test_bounded_http_policy(monkeypatch,statuses,expected):
    monkeypatch.setattr(http_client.time,'sleep',lambda _:None)
    calls=[]
    def handler(request):
        status=statuses[len(calls)]; calls.append(request.url)
        return httpx.Response(status,content=b'ok',headers={'Location':BASE+'/other'} if status==302 else {})
    f=http_client.Fetcher('antaranews.com'); f.client.close()
    f.client=httpx.Client(transport=httpx.MockTransport(handler),follow_redirects=False)
    try:
        if statuses[-1]==200: assert f._request(BASE+'/politik',2)==b'ok'
        else:
            with pytest.raises(httpx.HTTPStatusError): f._request(BASE+'/politik',2)
        assert len(calls)==expected
    finally: f.close()


def test_retry_after_stops(monkeypatch):
    monkeypatch.setattr(http_client.time,'sleep',lambda _:None)
    calls=[]
    def handler(request):
        calls.append(request.url)
        return httpx.Response(500,headers={'Retry-After':'120'})
    f=http_client.Fetcher('antaranews.com'); f.client.close()
    f.client=httpx.Client(transport=httpx.MockTransport(handler))
    try:
        with pytest.raises(httpx.HTTPStatusError): f._request(BASE+'/politik',2)
        assert len(calls)==1
    finally: f.close()


def test_cli_resume(monkeypatch,capsys):
    monkeypatch.setattr(cli,'engine',lambda:None)
    called={}
    def run(*args,**kwargs): called.update(kwargs);return {}
    monkeypatch.setattr(cli,'run',run)
    monkeypatch.setattr(sys,'argv',['newsintel','ingest','--source','antara','--mode','backfill','--channel','bisnis','--start-page','92','--max-pages','100','--start-date','2026-01-01','--end-date','2026-12-11','--discover-only'])
    cli.main(); assert called['start_page']==92 and called['max_pages']==100


def test_resume_actual_acquisition(monkeypatch):
    e=create_engine('sqlite://');m.metadata.create_all(e);calls=[]
    class FakeFetcher:
        def __init__(self,*args): pass
        def get(self,url):
            calls.append(url);page=int(url.rsplit('/',1)[1]);
            return f'<link rel="canonical" href="{BASE}/ekonomi/bisnis"><section><div class="col-md-8"><div class="wrapper__list__article"><div class="card__post-list"><h2><a href="/berita/{page}/test">Article</a></h2></div></div></div></section>'.encode()
        def close(self): pass
    monkeypatch.setattr(acquisition,'Fetcher',FakeFetcher)
    from newsintel.ingestion.sources import antara
    monkeypatch.setattr(antara,'validate_listing',lambda *args:None)
    start=datetime(2026,1,1,tzinfo=timezone.utc);end=datetime(2026,12,12,tzinfo=timezone.utc)
    result=acquisition.run(e,None,'antara',start,end,'backfill',20,'bisnis',93,True,start_page=92)
    assert calls==[BASE+'/ekonomi/bisnis/92',BASE+'/ekonomi/bisnis/93']
    assert result['listing_pages']==2
    with e.connect() as c:
        assert c.execute(select(m.discoveries.c.page_number).order_by(m.discoveries.c.page_number)).scalars().all()==[92,93]
        assert len(c.execute(select(m.registry)).all())==2
