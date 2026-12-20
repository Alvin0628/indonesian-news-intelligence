import importlib, uuid
import httpx
from datetime import datetime,timezone
from pathlib import Path
import yaml
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from newsintel.ingestion.backfill import archive_seeds, numbered_collect
from newsintel.storage import models as m
from newsintel.storage.database import upsert
from newsintel.ingestion.discovery import collect
from newsintel.ingestion.http_client import Fetcher
from newsintel.pipelines.labeling import label, CHANNEL_POLICIES
from newsintel.ingestion.daily_archive import daily_collect
from newsintel.ingestion.offset_archive import offset_collect
from newsintel.pipelines.quality import content_hash

def run(engine,store,source,start,end,mode,limit,channel=None,max_pages=None,discover_only=False,start_page=1):
    cfg=yaml.safe_load(Path('configs/ingestion.yaml').read_text()); profile=cfg['publishers'][source]
    if channel and channel not in {x['name'] for x in profile.get('historical_discovery',{}).get('channels',[])}: raise ValueError('unknown channel')
    if not profile['approved']: raise ValueError('publisher approval required')
    adapter=importlib.import_module('newsintel.ingestion.sources.'+source)
    numbered=mode in ('backfill','incremental') and profile.get('historical_discovery',{}).get('strategy')=='numbered_pagination'
    daily=mode in ('backfill','incremental') and profile.get('historical_discovery',{}).get('strategy')=='daily_load_more'
    offset=mode in ('backfill','incremental') and profile.get('historical_discovery',{}).get('strategy')=='offset_pagination'
    scoped=numbered or daily or offset
    if start_page != 1 and (not (numbered or offset) or mode!='backfill' or not channel): raise ValueError('start_page requires numbered/offset backfill and one channel')
    if not 1<=start_page<= (max_pages if max_pages is not None else profile.get('historical_discovery',{}).get('max_pages',100)): raise ValueError('invalid page bounds')
    seeds=archive_seeds(profile,adapter,start,end) if mode=='backfill' and not scoped else profile['seeds'] if mode=='incremental' else []
    if (channel is not None or discover_only) and not (scoped or (mode=='recovery' and channel and not discover_only and source in CHANNEL_POLICIES)): raise ValueError('channel/discover-only require scoped discovery')
    if mode=='incremental' and not scoped and not seeds: raise ValueError('verified seeds required')
    mapping=yaml.safe_load(Path('src/newsintel/config/labels/label_map.yaml').read_text())['source_category_mappings'][source]
    run_id=uuid.uuid4().hex; now=lambda:datetime.now(timezone.utc)
    with engine.begin() as c:
        upsert(c,m.publishers,{'id':source},['id']);c.execute(m.runs.insert().values(id=run_id,mode=mode,status='running',started_at=now()))
    fetch=Fetcher(adapter.HOST,cfg['request_delay_seconds']); urls=set(); failed=0; attempted=0; status='partial'; pages=0; truncated=False; reports=[]; parsed=0; outside=0
    try:
        # Persist each discovered page before fetching any article. A failed
        # listing request therefore cannot erase previously discovered URLs.
        def persist(page_urls, observed_channel=None, listing_url=None, page_number=None):
            if page_urls:
                with engine.begin() as c:
                    c.execute(insert(m.registry).values([
                        dict(url=u,source=source,status='pending') for u in page_urls
                    ]).on_conflict_do_nothing(index_elements=['url']))
                    if observed_channel is not None:
                        c.execute(insert(m.discoveries).values([dict(article_url=u,run_id=run_id,source=source,channel=observed_channel,listing_url=listing_url,page_number=page_number,discovered_at=now()) for u in page_urls]).on_conflict_do_nothing(index_elements=['article_url','run_id','channel','listing_url','page_number']))
                urls.update(page_urls)
        if numbered:
            spec=profile['historical_discovery']; channels=[x for x in spec['channels'] if channel is None or x['name']==channel]
            cap=(1 if mode=='incremental' else spec['max_pages']) if max_pages is None else min(max_pages,spec['max_pages'])
            found,pages,truncated,reports=numbered_collect(fetch,adapter,channels,cap,persist,start_page=start_page)
        elif offset:
            spec=profile['historical_discovery']
            channels=[x for x in spec['channels'] if channel is None or x['name']==channel]
            cap=(1 if mode=='incremental' else spec['max_pages']) if max_pages is None else min(max_pages,spec['max_pages'])
            found,pages,truncated,reports=offset_collect(fetch,adapter,channels,cap,persist,start_page=start_page)
        elif daily:
            spec=profile['historical_discovery']
            channels=[x for x in spec['channels'] if channel is None or x['name']==channel]
            cap=spec['max_pages'] if max_pages is None else min(max_pages,spec['max_pages'])
            found,pages,truncated,reports=daily_collect(fetch,adapter,channels,cap,persist,start,end)
        else:
            found, pages, truncated = collect(fetch, adapter, seeds, max_pages or profile.get('max_pages', 10), profile.get('next_selector', 'a[rel="next"], link[rel="next"]'), on_page=persist)
        urls.update(found)
        # Restrict historical retries to URLs discovered for this window.
        # Recovery explicitly retries pending/failed URLs without rediscovery.
        with engine.connect() as c:
            query=select(m.registry.c.url).where(m.registry.c.source==source,m.registry.c.status.in_(['pending','failed','out_of_window'] if mode=='backfill' else ['pending','failed']))
            if mode in ('backfill','incremental') and scoped: query=query.where(m.registry.c.url.in_(select(m.discoveries.c.article_url).where(m.discoveries.c.run_id==run_id)))
            elif mode=='backfill': query=query.where(m.registry.c.url.in_(found))
            if mode=='recovery' and channel:
                query=query.where(m.registry.c.url.in_(select(m.discoveries.c.article_url).where(m.discoveries.c.source==source,m.discoveries.c.channel==channel)))
            candidates=list(c.execute(query.order_by((m.registry.c.status!='pending'),m.registry.c.url)).scalars())
        for url in ([] if discover_only else candidates):
            with engine.begin() as c:
                old=c.execute(select(m.registry).where(m.registry.c.url==url)).mappings().first()
                if old and (old['status'] in ('parsed','excluded') or (mode=='incremental' and old['status']=='out_of_window')): continue
                if attempted>=limit: break
                attempted+=1
                upsert(c,m.registry,dict(url=url,source=source,status='pending'),['url'])
                raw=c.execute(select(m.raw).where(m.raw.c.url==url)).mappings().first()
            try:
                if raw: html=store.read(raw['object_key'],raw['sha256'])
                else:
                    html=fetch.get(url);key,digest=store.save(source,html)
                    with engine.begin() as c: upsert(c,m.raw,dict(url=url,object_key=key,sha256=digest),['url'])
                article=adapter.parse_article(html,expected_url=url) if source in ('idxchannel','media_indonesia') else adapter.parse_article(html)
                if not start<=article.published_at<end:
                    state='out_of_window'; outside+=1 # retained for explicit historical runs
                else:
                    data=article.model_dump();digest=content_hash(article.main_text)
                    candidate=next((x['candidate_label'] for x in mapping if x['raw_category'].casefold()==(article.raw_category or '').casefold()),None)
                    with engine.begin() as c:
                        upsert(c,m.articles,dict(url=url,source=source,scraped_at=now(),content_hash=digest,**data),['url'])
                        if source not in CHANNEL_POLICIES and not c.execute(select(m.labels.c.url).where(m.labels.c.url==url)).first(): c.execute(m.labels.insert().values(url=url,candidate_label=candidate,status='mapping_candidate' if candidate else 'review_required'))
                    state='parsed'; parsed+=1
                error=None; stop=False
            except Exception as e:
                state = 'failed'
                error = f'{type(e).__name__}: {str(e)}'
                failed += 1
                stop=isinstance(e,PermissionError) or (isinstance(e,httpx.HTTPStatusError) and e.response.status_code in (401,403,429,503))
            with engine.begin() as c:
                upsert(c,m.registry,dict(url=url,source=source,status=state,error=error),['url']);upsert(c,m.items,dict(run_id=run_id,url=url,status=state,error=error),['run_id','url'])
            if stop: break
        label_result=label(engine,source,apply=True) if source in CHANNEL_POLICIES and not ((daily or offset) and discover_only) else None
        status='partial' if daily and discover_only and truncated else 'discovery_only' if discover_only else 'partial' if failed or len(candidates)>attempted or truncated else 'discovery_complete'
    finally:
        fetch.close()
        with engine.begin() as c:
            c.execute(m.runs.update().where(m.runs.c.id==run_id).values(status=status));c.execute(m.coverage.insert().values(run_id=run_id,source=source,start_at=start,end_at=end,discovered=len(urls),status=status))
    return dict(run_id=run_id,status=status,attempted=attempted,failed=failed,discovered=len(urls),listing_pages=pages,discovery_truncated=truncated,channels=reports,parsed=parsed,out_of_window=outside,labeling=label_result)
