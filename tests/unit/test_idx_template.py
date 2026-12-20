from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import pytest
import yaml
from sqlalchemy import create_engine, select
from newsintel.ingestion.sources import idxchannel as idx
from newsintel.ingestion.daily_archive import daily_collect
from newsintel.pipelines import acquisition, labeling, quality
from newsintel.storage import models as m

DAY = date(2026, 12, 11)
TZ = ZoneInfo('Asia/Jakarta')
START = datetime(2026, 12, 11, tzinfo=TZ)
END = START + timedelta(days=1)
MARKET = idx.daily_url(DAY, 'market-news')
TECH = idx.daily_url(DAY, 'technology')
MORE = idx.BASE + '/indeks/more/9?idkanal=1&date=11-12-2026'
MORE2 = idx.BASE + '/indeks/more/18?idkanal=1&date=11-12-2026'
A = idx.BASE + '/market-news/test-market'
B = idx.BASE + '/market-news/second-market'
C = idx.BASE + '/technology/test-tech'


def card(url, day=DAY):
    return f'<div class="bt-con"><h2 class="list-berita-baru"><a href="{url}">Title</a></h2><span class="mh-clock">{day:%d/%m/%Y} 08:00 WIB</span></div>'


def fragment_card(url, day=DAY):
    return card(url,day).replace('<h2 class="list-berita-baru">','<div class="list-berita-baru">').replace('</h2>','</div>')


def more(url):
    return f'<a id="NextRow" onclick="myFunction(\'{url}\'); return false;">More</a>'


def listing(channel, cards='', nxt='', day=DAY):
    return f'<div class="indeks-berita"><div id="left"><form id="filter"><input name="date" value="{day}"><select name="idkanal"><option selected value="{idx.CHANNEL_IDS[channel]}">Selected</option></select></form><div class="container-news">{cards}</div>{nxt}</div><aside>{card(C)}</aside></div>'


def article(url, published=START):
    return f'''<link rel="canonical" href="{url}"><meta property="og:title" content="Test">
    <meta property="article:published_time" content="{published.isoformat()}">
    <div class="detail--article"><div class="article--content"><div id="detail">
    <div class="content"><div class="text-body--"><p><strong>IDXChannel</strong> – {'Synthetic editorial text. '*10}</p>
    <div class="baca-juga-new"><p>Related noise</p></div><p>Baca Juga: extra</p><p>Another paragraph.</p>
    </div></div></div></div></div><aside><p>Sidebar noise</p></aside>'''


class Fake:
    def __init__(self, pages): self.pages = pages; self.calls = []
    def get(self, url): self.calls.append(url); return self.pages[url]
    def close(self): pass


def test_idx_initial_and_fragment():
    assert idx.listing_page(listing('market-news', card(A+'?utm_source=foo'), more(MORE)), MARKET) == ([A], MORE)
    assert idx.listing_page(card(B)+more(MORE2), MORE) == ([B], MORE2)
    assert idx.listing_page(card(B), MORE) == ([B], None)
    assert idx.listing_page(b'', MORE) == ([], None)
    assert idx.listing_page('<div class="container-news"></div>', MORE) == ([], None)
    assert idx.listing_page(listing('technology'), TECH) == ([], None)


@pytest.mark.parametrize('html,url', [
    (listing('technology', card(C)), MARKET),
    (listing('market-news', card(A, date(2026,12,10))), MARKET),
    (listing('market-news', card(C)), MARKET),
    (listing('market-news', card(A), more(MORE.replace('11-12-2026','10-12-2026'))), MARKET),
    (listing('market-news', card(A), more(MORE.replace('idkanal=1','idkanal=89397'))), MARKET),
    (listing('market-news', card(A), more('https://example.com/indeks/more/9?idkanal=1&date=11-12-2026')), MARKET),
    ('<html>Access denied</html>', MORE),
    ('<p>Unexpected error</p>', MORE),
])
def test_idx_mismatch_fails(html, url):
    with pytest.raises(ValueError):
        idx.listing_page(html, url)


def test_idx_article_scope():
    parsed = idx.parse_article(article(A))
    assert parsed.raw_category == 'market-news' and parsed.published_at == START
    assert parsed.dateline == 'IDXChannel' and parsed.parser_version == idx.PARSER_VERSION
    assert parsed.main_text.startswith('Synthetic')
    assert all(x not in parsed.main_text for x in ('Related noise', 'Sidebar noise', 'Baca Juga'))
    assert idx.parse_article(article(C)).raw_category == 'technology'
    with pytest.raises(ValueError,match='canonical identity'): idx.parse_article(article(C),expected_url=A)
    with pytest.raises(ValueError): idx.parse_article('<article>generic body</article>')


def test_daily_inclusive_and_provenance():
    yesterday = date(2026,12,10)
    previous = idx.daily_url(yesterday, 'market-news')
    f = Fake({previous: listing('market-news', day=yesterday), MARKET:listing('market-news',card(A),more(MORE)), MORE:card(B)})
    saved = []
    urls, pages, truncated, reports = daily_collect(f,idx,[{'name':'market-news'}],10,lambda *x:saved.append(x),START-timedelta(days=1),END)
    assert f.calls == [previous, previous, MARKET, MORE]
    assert set(urls) == {A,B} and pages == 3 and not truncated
    assert reports[0]['stop_reason'] == 'empty_day' and reports[0]['empty_rechecks'] == 1
    assert saved[-1] == ([B],'market-news',MORE,2)


def test_daily_utc_incremental_window():
    f = Fake({MARKET:listing('market-news',card(A))})
    start = START.astimezone(timezone.utc)
    end = start + timedelta(hours=4)
    assert daily_collect(f,idx,[{'name':'market-news'}],1,lambda *x:None,start,end)[0] == [A]


@pytest.mark.parametrize('cap,second,reason', [(1,card(B),'page_cap'), (3,card(A),'repeated_articles'), (3,card(B)+more(MORE),'repeated_next')])
def test_daily_guardrails(cap,second,reason):
    f = Fake({MARKET:listing('market-news',card(A),more(MORE)),MORE:second})
    _,_,truncated,reports = daily_collect(f,idx,[{'name':'market-news'}],cap,lambda *x:None,START,END)
    assert truncated and reports[0]['stop_reason']==reason


def test_daily_interrupted_page_committed():
    f = Fake({MARKET:listing('market-news',card(A),more(MORE))})
    saved=[]
    with pytest.raises(KeyError):
        daily_collect(f,idx,[{'name':'market-news'}],10,lambda *x:saved.append(x),START,END)
    assert saved == [([A],'market-news',MARKET,1)]


def test_idx_discovery_recovery_audit_and_idempotence(monkeypatch,tmp_path):
    config = yaml.safe_load(Path('configs/ingestion.yaml').read_text())
    config['publishers']['idxchannel']['approved'] = True
    labels = Path('src/newsintel/config/labels/label_map.yaml').read_text()
    monkeypatch.chdir(tmp_path)
    Path('configs').mkdir()
    Path('configs/ingestion.yaml').write_text(yaml.safe_dump(config))
    p=Path('src/newsintel/config/labels');p.mkdir(parents=True);(p/'label_map.yaml').write_text(labels)
    e=create_engine('sqlite://');m.metadata.create_all(e)
    f=Fake({MARKET:listing('market-news',card(A),more(MORE)),MORE:fragment_card(B),TECH:listing('technology',card(C)),
            A:article(A),B:article(B,START-timedelta(days=1)),C:article(C)})
    monkeypatch.setattr(acquisition,'Fetcher',lambda *a:f)
    class Store:
        def save(self,source,html): return 'test', 'hash'
    r=acquisition.run(e,None,'idxchannel',START,END,'backfill',20,discover_only=True)
    assert r['discovered']==3 and r['listing_pages']==3 and r['status']=='discovery_only' and not r['attempted']
    assert f.calls == [MARKET,MORE,TECH]
    r=acquisition.run(e,Store(),'idxchannel',START,END,'recovery',20)
    assert r['parsed']==2 and r['out_of_window']==1
    assert set(f.calls[3:])=={A,B,C}
    with e.connect() as conn:
        assert dict(conn.execute(select(m.labels.c.url,m.labels.c.candidate_label)).all()) == {A:'market_news',C:'technology'}
        assert len(conn.execute(select(m.raw)).all())==3
        assert set(conn.execute(select(m.discoveries.c.page_number)).scalars())=={1,2}
    assert quality.audit(e,'idxchannel')['total']==2
    assert labeling.label(e,'idxchannel')['policy_version']=='idx-channel-v2'
    assert quality.sample_labels(e,'idxchannel','review.csv')['sample_size']==2
    assert acquisition.run(e,Store(),'idxchannel',START,END,'recovery',20)['attempted']==0
    assert len(f.calls)==6


# Regression: the actual 11 December HTTPX Technology response uses this
# marker instead of rendering a .container-news root.
NOT_FOUND = '<div class="index-content--notfound"><i>search</i><h5>Not Found</h5></div>'


def empty_listing(channel):
    return listing(channel).replace('<div class="container-news"></div>', NOT_FOUND)


def test_idx_real_empty_marker():
    assert idx.listing_page(empty_listing('technology'), TECH) == ([], None)
    assert idx.listing_page(NOT_FOUND, MORE) == ([], None)


@pytest.mark.parametrize('html', [
    empty_listing('technology').replace('Not Found', 'Service unavailable'),
    empty_listing('technology').replace(NOT_FOUND, '<div><h5>Not Found</h5></div>'),
    empty_listing('technology').replace(NOT_FOUND, '<div class="index-content--notfound"><h5>Forbidden</h5></div>'),
    empty_listing('technology').replace(NOT_FOUND, '<div class="unknown"></div>'),
    empty_listing('market-news').replace(NOT_FOUND, NOT_FOUND+'<div class="container-news">'+card(A)+'</div>'),
    empty_listing('market-news').replace(NOT_FOUND, NOT_FOUND+more(MORE)),
])
def test_idx_empty_guardrails(html):
    url = MARKET if 'value="1"' in html else TECH
    with pytest.raises(ValueError):
        idx.listing_page(html, url)


def test_daily_rechecks_transient_empty():
    class Transient:
        def __init__(self): self.calls = []
        def get(self,url):
            self.calls.append(url)
            return empty_listing('market-news') if len(self.calls)==1 else listing('market-news', card(A))

    f=Transient()
    saved=[]
    urls,pages,truncated,reports=daily_collect(f,idx,[{'name':'market-news'}],1,
                                               lambda *x:saved.append(x),START,END)
    assert f.calls==[MARKET,MARKET]
    assert urls==[A] and pages==1 and not truncated
    assert reports[0]['empty_rechecks']==1 and reports[0]['stop_reason']=='no_next'
    assert saved==[([A],'market-news',MARKET,1)]


def test_daily_rechecks_persistent_empty():
    f=Fake({TECH:empty_listing('technology')})
    urls,pages,truncated,reports=daily_collect(f,idx,[{'name':'technology'}],1,
                                               lambda *x:None,START,END)
    assert f.calls==[TECH,TECH]
    assert urls==[] and pages==1 and not truncated
    assert reports[0]['empty_rechecks']==1 and reports[0]['stop_reason']=='empty_day'

# Regression: actual HTTPX Load More HTML uses a DIV, not H2, and
# the next offset is 15 (the fragment has six cards, not nine).
REAL_MORE2 = MORE.replace('/more/9?', '/more/15?')


def test_idx_ajax_div_headline():
    assert idx.listing_page(fragment_card(B)+more(REAL_MORE2), MORE) == ([B], REAL_MORE2)
    assert idx.listing_page(fragment_card(B), MORE) == ([B], None)


def test_idx_ajax_div_keeps_date_and_channel_validation():
    with pytest.raises(ValueError, match='date mismatch'):
        idx.listing_page(fragment_card(B, date(2026,12,10)), MORE)
    with pytest.raises(ValueError, match='channel mismatch'):
        idx.listing_page(fragment_card(C), MORE)


def test_idx_real_offset_chain():
    f = Fake({MARKET:listing('market-news',card(A),more(MORE)),
              MORE:fragment_card(B)+more(REAL_MORE2), REAL_MORE2:b''})
    saved=[]
    urls,pages,truncated,reports=daily_collect(f,idx,[{'name':'market-news'}],10,
                                               lambda *x:saved.append(x),START,END)
    assert f.calls == [MARKET,MORE,REAL_MORE2]
    assert set(urls)=={A,B} and pages==3 and not truncated
    assert saved[1]==([B],'market-news',MORE,2)


def test_idx_debug_capture_on_unexpected_fragment(monkeypatch,tmp_path,capsys):
    monkeypatch.chdir(tmp_path)
    bad = b'<div class="bt-con">Unexpected markup</div>'
    f=Fake({MARKET:listing('market-news',card(A),more(MORE)),MORE:bad})
    saved=[]
    with pytest.raises(ValueError,match='card incomplete'):
        daily_collect(f,idx,[{'name':'market-news'}],10,
                      lambda *x:saved.append(x),START,END)
    path=Path('data/raw/idx_discovery_error_2026-12-11_market-news_page2.html')
    assert path.read_bytes()==bad
    assert '[IDX debug saved]' in capsys.readouterr().err
    assert saved==[([A],'market-news',MARKET,1)]
