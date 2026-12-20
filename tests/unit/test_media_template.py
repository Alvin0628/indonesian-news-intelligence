"""Offline regression coverage for Media Indonesia's observed HTML structure."""
import csv
from datetime import datetime, timedelta, date
from pathlib import Path
from zoneinfo import ZoneInfo
import pytest
import yaml
from sqlalchemy import create_engine, select
from newsintel.ingestion.sources import media_indonesia as media
from newsintel.ingestion.offset_archive import offset_collect
from newsintel.pipelines import acquisition, labeling, quality
from newsintel.pipelines.corpus_builder import eligible_query
from newsintel.storage import models as m

TZ = ZoneInfo('Asia/Jakarta')
START = datetime(2026, 12, 11, tzinfo=TZ)
END = START + timedelta(days=1)
POL, INT = media.CHANNELS
A = f'{media.BASE}/{POL}/123/example'
B = f'{media.BASE}/{POL}/124/older'
C = f'{media.BASE}/{INT}/125/world'
D = f'{media.BASE}/{INT}/126/media-only'


def card(url):
    return f'<li><div class="pic"><a href="{url}">Image</a></div><div class="text"><h3><a href="{url}">Title</a></h3></div></li>'


def listing(channel, page, urls, next_page=True):
    prev = media.listing_url(channel, max(1, page-1))
    nxt = f'{media.BASE}/{channel}/{page*20}'
    return f'''<link rel="canonical" href="{media.BASE}/{channel}">
    <section class="mid-ct"><div class="column is-8"><section><ul class="list-3">
    <li class="genie-ads">ad</li>{''.join(card(u) for u in urls)}</ul>
    <div class="pagination"><a href="{prev}">PREV</a>{f'<a href="{nxt}">NEXT</a>' if next_page else ''}</div></section></div>
    <aside>{card(C)}</aside></section>'''


def article(url, published=START):
    return f'''<link rel="canonical" href="{url}"><meta property="og:title" content="Synthetic title">
    <meta property="article:published_time" content="{published.isoformat()}">
    <section class="detail"><div class="article"><figure><p>Caption text</p></figure>
    <p>{'Synthetic editorial text. '*10}</p><p class="related-news">Baca juga : noise</p>
    <p>Baca juga: other noise</p><div class="ext-channel"><p>External channel noise</p></div>
    <div class="info-author"><p>Editor : name</p></div><p>Last paragraph.</p></div></section>'''


class Fake:
    def __init__(self, pages): self.pages = pages; self.calls = []
    def get(self, url): self.calls.append(url); return self.pages[url]
    def close(self): pass


def test_offset_bounds_and_scoped_listing():
    assert media.listing_url(POL, 1) == f'{media.BASE}/{POL}'
    assert media.listing_url(POL, 2).endswith('/20')
    assert media.listing_url(INT, 101).endswith('/2000')
    with pytest.raises(ValueError): media.listing_url(POL, 102)
    assert media.listing_page(listing(POL,1,[A+'?utm_source=foo',A]),media.listing_url(POL,1)) == ([A],media.listing_url(POL,2))
    assert media.listing_page(listing(POL,2,[B],False),media.listing_url(POL,2)) == ([B],None)
    assert media.listing_page(listing(INT,101,[C]),media.listing_url(INT,101)) == ([C],f'{media.BASE}/{INT}/2020')


@pytest.mark.parametrize('html,url',[
    (listing(POL,1,[C]), media.listing_url(POL,1)),
    (listing(INT,1,[C]), media.listing_url(POL,1)),
    (listing(POL,1,[A]), media.listing_url(POL,2)),
    (listing(POL,1,[A]).replace('/20">NEXT','/40">NEXT'), media.listing_url(POL,1)),
    (listing(POL,1,[A]).replace('/politik-dan-hukum/20">NEXT','/internasional/20">NEXT'), media.listing_url(POL,1)),
    (listing(POL,1,[]), media.listing_url(POL,1)),
    (listing(POL,1,[A]).replace('<li class="genie-ads">ad</li>','<li>unknown card</li>'), media.listing_url(POL,1)),
    ('<html>unexpected response</html>',media.listing_url(POL,1)),
])
def test_listing_mismatches(html,url):
    with pytest.raises(ValueError): media.listing_page(html,url)


def test_article_parser():
    p = media.parse_article(article(A),expected_url=A)
    assert p.title == 'Synthetic title'
    assert p.raw_category == POL and p.parser_version == media.PARSER_VERSION
    assert p.published_at == START and p.main_text.endswith('Last paragraph.')
    assert not any(x in p.main_text for x in ('Caption text','noise','Editor :'))
    assert media.parse_article(article(C)).raw_category == INT
    with pytest.raises(ValueError,match='canonical identity'): media.parse_article(article(A),expected_url=C)
    with pytest.raises(ValueError,match='body missing'): media.parse_article('<article>unrelated text</article>')
    with pytest.raises(ValueError): media.parse_article(article(A).replace('2026-12-11T00:00:00+07:00',''))


def test_cap_inclusive_and_no_request_2020():
    pages = {media.listing_url(POL,i):listing(POL,i,[f'{media.BASE}/{POL}/{i}/article']) for i in range(1,102)}
    fetch = Fake(pages)
    saved=[]
    urls,n,truncated,reports=offset_collect(fetch,media,[{'name':POL}],101,lambda *a:saved.append(a))
    assert len(urls)==n==len(saved)==101 and truncated
    assert fetch.calls[-1].endswith('/2000') and reports[0]['last_offset']==2000
    assert reports[0]['stop_reason']=='page_cap'
    assert saved[-1][3]==101
    fetch=Fake(pages)
    assert offset_collect(fetch,media,[{'name':POL}],101,lambda *a:None,start_page=100)[1]==2
    assert fetch.calls[0].endswith('/1980')


def test_repeated_page_preserves_previous_and_dumps(monkeypatch,tmp_path):
    monkeypatch.chdir(tmp_path)
    p1,p2=media.listing_url(POL,1),media.listing_url(POL,2)
    fetch=Fake({p1:listing(POL,1,[A]),p2:listing(POL,2,[A])})
    saved=[]
    with pytest.raises(ValueError,match='repeated listing'):
        offset_collect(fetch,media,[{'name':POL}],2,lambda *a:saved.append(a))
    assert saved==[([A],POL,p1,1)]
    assert (tmp_path/'data/raw'/f'media_discovery_error_{POL}_page2.html').is_file()


def test_media_end_to_end(monkeypatch,tmp_path):
    cfg=yaml.safe_load(Path('configs/ingestion.yaml').read_text())
    assert not cfg['publishers']['media_indonesia']['approved']
    assert cfg['publishers']['media_indonesia']['historical_discovery']['max_pages']==101
    cfg['publishers']['media_indonesia']['approved']=True
    label_yaml=Path('src/newsintel/config/labels/label_map.yaml').read_text()
    assert labeling.channel_mapping('media_indonesia')=={POL:'politics',INT:'international_news'}
    assert labeling.resolve([POL,INT],labeling.channel_mapping('media_indonesia'))[:2]==(None,'label_conflict')
    monkeypatch.chdir(tmp_path)
    Path('configs').mkdir()
    Path('configs/ingestion.yaml').write_text(yaml.safe_dump(cfg))
    p=Path('src/newsintel/config/labels');p.mkdir(parents=True);(p/'label_map.yaml').write_text(label_yaml)
    e=create_engine('sqlite://');m.metadata.create_all(e)
    f=Fake({media.listing_url(POL,1):listing(POL,1,[A]),
            media.listing_url(POL,2):listing(POL,2,[B],False),
            media.listing_url(INT,1):listing(INT,1,[C,D],False),
            A:article(A),B:article(B,START-timedelta(days=1)),C:article(C),D:'<html>video only</html>'})
    monkeypatch.setattr(acquisition,'Fetcher',lambda *a:f)
    class Store:
        def __init__(self): self.objects={}
        def save(self,source,html):
            key=str(len(self.objects));self.objects[key]=html;return key,'fake-checksum'
        def read(self,key,digest): return self.objects[key]
    store=Store()
    r=acquisition.run(e,None,'media_indonesia',START,END,'backfill',20,discover_only=True)
    assert r['discovered']==4 and r['listing_pages']==3 and r['status']=='discovery_only'
    assert r['attempted']==0 and r['labeling'] is None
    with e.connect() as c:
        assert len(c.execute(select(m.registry)).all())==4
        assert len(c.execute(select(m.raw)).all())==0
        assert len(c.execute(select(m.discoveries)).all())==4
    r=acquisition.run(e,store,'media_indonesia',START,END,'recovery',20)
    assert (r['parsed'],r['out_of_window'],r['failed'])==(2,1,1)
    with e.connect() as c:
        assert dict(c.execute(select(m.labels.c.url,m.labels.c.candidate_label)).all())=={A:'politics',C:'international_news'}
        assert len(c.execute(select(m.raw)).all())==4
        assert set(c.execute(select(m.labels.c.label_policy_version)).scalars())=={'media-channel-v1'}
        assert set(c.execute(select(m.registry.c.status)).scalars())=={'parsed','out_of_window','failed'}
    before=list(f.calls)
    assert acquisition.run(e,store,'media_indonesia',START,END,'recovery',20)['attempted']==1
    assert f.calls==before  # failed URL uses stored raw, parsed rows never fetched again
    assert quality.audit(e,'media_indonesia')['total']==2
    assert labeling.label(e,'media_indonesia')['policy_version']=='media-channel-v1'
    assert quality.sample_labels(e,'media_indonesia','review.csv',30)['sample_size']==2
    with open('review.csv',encoding='utf-8-sig') as file: rows=list(csv.DictReader(file))
    assert {r['human_label'] for r in rows}=={''}
    with e.begin() as c:
        c.execute(m.labels.update().where(m.labels.c.url==A).values(status='human_verified',verified_label='politics'))
        assert len(c.execute(eligible_query(date(2026,12,11),date(2026,12,11))).all())==1
        c.execute(m.articles.update().where(m.articles.c.url==A).values(parser_version='0.1'))
        assert len(c.execute(eligible_query(date(2026,12,11),date(2026,12,11))).all())==0
    assert labeling.label(e,'media_indonesia',apply=True)['counts']['protected']==1


def test_actual_media_root_prev_variant():
    """Observed /40 response: PREV points to root, NEXT still advances /60."""
    seed = media.listing_url(POL, 3)
    html = listing(POL, 3, [A]).replace(
        media.listing_url(POL, 2) + '">PREV',
        media.listing_url(POL, 1) + '">PREV',
    )
    assert media.listing_page(html, seed) == ([A], media.listing_url(POL, 4))
    with pytest.raises(ValueError, match='offset mismatch'):
        media.listing_page(html.replace('/60">NEXT', '/80">NEXT'), seed)
    with pytest.raises(ValueError, match='channel mismatch'):
        media.listing_page(html.replace('/politik-dan-hukum/60">NEXT', '/internasional/60">NEXT'), seed)
    # NEXT absent plus root-only PREV and root canonical is ambiguous.
    terminal = html.replace(f'<a href="{media.listing_url(POL,4)}">NEXT</a>', '')
    with pytest.raises(ValueError, match='terminal page offset unverified'):
        media.listing_page(terminal, seed)
