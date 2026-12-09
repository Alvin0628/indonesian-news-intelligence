import hashlib, importlib, uuid
from datetime import datetime,timezone
from pathlib import Path
import yaml
from sqlalchemy import select
from newsintel.storage import models as m
from newsintel.storage.database import upsert
from newsintel.ingestion.discovery import discover
from newsintel.ingestion.http_client import Fetcher

def run(engine,store,source,start,end,mode,limit):
    cfg=yaml.safe_load(Path('configs/ingestion.yaml').read_text()); profile=cfg['publishers'][source]
    if not profile['approved'] or not profile['seeds']: raise ValueError('publisher approval and verified seeds required')
    adapter=importlib.import_module('newsintel.ingestion.sources.'+source)
    mapping=yaml.safe_load(Path('src/newsintel/config/labels/label_map.yaml').read_text())['source_category_mappings'][source]
    run_id=uuid.uuid4().hex; now=lambda:datetime.now(timezone.utc)
    with engine.begin() as c:
        upsert(c,m.publishers,{'id':source},['id']);c.execute(m.runs.insert().values(id=run_id,mode=mode,status='running',started_at=now()))
    fetch=Fetcher(adapter.HOST,cfg['request_delay_seconds']); urls=set(); failed=0; attempted=0; status='partial'
    try:
        for seed in profile['seeds']: urls.update(discover(fetch.get(seed),seed,adapter))
        with engine.connect() as c:
            urls.update(c.execute(select(m.registry.c.url).where(m.registry.c.source==source,m.registry.c.status.in_(['pending','failed']))).scalars())
        for url in sorted(urls):
            with engine.begin() as c:
                old=c.execute(select(m.registry).where(m.registry.c.url==url)).mappings().first()
                if old and old['status'] in ('parsed','excluded'): continue
                if attempted>=limit: break
                attempted+=1
                upsert(c,m.registry,dict(url=url,source=source,status='pending'),['url'])
                raw=c.execute(select(m.raw).where(m.raw.c.url==url)).mappings().first()
            try:
                if raw: html=store.read(raw['object_key'],raw['sha256'])
                else:
                    html=fetch.get(url);key,digest=store.save(source,html)
                    with engine.begin() as c: upsert(c,m.raw,dict(url=url,object_key=key,sha256=digest),['url'])
                article=adapter.parse_article(html)
                if not start<=article.published_at<end:
                    state='pending' # may belong to a different collection window
                else:
                    data=article.model_dump();digest=hashlib.sha256(' '.join(article.main_text.casefold().split()).encode()).hexdigest()
                    candidate=next((x['candidate_label'] for x in mapping if x['raw_category'].casefold()==(article.raw_category or '').casefold()),None)
                    with engine.begin() as c:
                        upsert(c,m.articles,dict(url=url,source=source,scraped_at=now(),content_hash=digest,**data),['url'])
                        if not c.execute(select(m.labels.c.url).where(m.labels.c.url==url)).first(): c.execute(m.labels.insert().values(url=url,candidate_label=candidate,status='mapping_candidate' if candidate else 'review_required'))
                    state='parsed'
                error=None
            except Exception as e:
                state='failed';error=type(e).__name__;failed+=1
            with engine.begin() as c:
                upsert(c,m.registry,dict(url=url,source=source,status=state,error=error),['url']);upsert(c,m.items,dict(run_id=run_id,url=url,status=state,error=error),['run_id','url'])
        status='partial' if failed or attempted>=limit else 'discovery_complete'
    finally:
        fetch.close()
        with engine.begin() as c:
            c.execute(m.runs.update().where(m.runs.c.id==run_id).values(status=status));c.execute(m.coverage.insert().values(run_id=run_id,source=source,start_at=start,end_at=end,discovered=len(urls),status=status))
    return dict(run_id=run_id,status=status,attempted=attempted,failed=failed)
