"""Gold export: only human-verified records, date gate and exact deduplication."""
import hashlib, json, os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import pandas as pd
from sqlalchemy import select, or_, func
from newsintel.storage import models as m
from newsintel.storage.object_store import Store
from newsintel.ingestion.sources import antara, cnn_indonesia, idxchannel, media_indonesia
from newsintel.pipelines.labeling import CANONICAL, TAXONOMY_VERSION


def eligible_query(start_date, end_date):
    if start_date>end_date: raise ValueError('invalid corpus date window')
    tz=ZoneInfo('Asia/Jakarta')
    start=datetime.combine(start_date,datetime.min.time(),tzinfo=tz)
    end=datetime.combine(end_date+timedelta(days=1),datetime.min.time(),tzinfo=tz)
    return select(m.articles,m.labels.c.verified_label).join(m.labels).where(
        m.labels.c.status=='human_verified',m.labels.c.verified_label.in_(sorted(CANONICAL)),
        m.articles.c.published_at>=start,m.articles.c.published_at<end,
        func.length(func.trim(m.articles.c.title))>0,func.length(func.trim(m.articles.c.main_text))>0,
        func.length(m.articles.c.content_hash)==64,
        or_(m.articles.c.source!='antara',m.articles.c.parser_version==antara.PARSER_VERSION),
        or_(m.articles.c.source!='cnn_indonesia',m.articles.c.parser_version==cnn_indonesia.PARSER_VERSION),
        or_(m.articles.c.source!='idxchannel',m.articles.c.parser_version==idxchannel.PARSER_VERSION),
        or_(m.articles.c.source!='media_indonesia',m.articles.c.parser_version==media_indonesia.PARSER_VERSION)
    ).order_by(m.articles.c.url)


def export(engine, version, minimum=5000, start_date=date(2026,1,1),end_date=date(2026,12,11)):
    if not version.isidentifier() or minimum<1: raise ValueError('invalid version or minimum')
    with engine.connect() as c:
        df=pd.read_sql(eligible_query(start_date,end_date),c)
    # Exclude conflicting verified labels for the same normalized text rather than silently choosing one.
    contradictory=df.groupby('content_hash').verified_label.nunique()
    conflicts=set(contradictory[contradictory>1].index)
    df=df[~df.content_hash.isin(conflicts)].drop_duplicates('content_hash').copy()
    if len(df)<minimum: raise ValueError(f'Only {len(df)} verified unique records')
    df['split']=df.content_hash.map(lambda h: 'train' if int(h[:8],16)%100<80 else ('validation' if int(h[:8],16)%100<90 else 'test'))
    path=Path('data/processed')/version;path.mkdir(parents=True,exist_ok=False)
    file=path/'articles.parquet';df.to_parquet(file,index=False)
    manifest={'version':version,'taxonomy_version':TAXONOMY_VERSION,'status':'draft_requires_near_duplicate_audit','count':len(df),'sha256':hashlib.sha256(file.read_bytes()).hexdigest(),'classes':df.verified_label.value_counts().to_dict(),'splits':df.split.value_counts().to_dict(),'start_date':str(start_date),'end_date_inclusive':str(end_date),'timezone':'Asia/Jakarta','excluded_conflicting_hashes':len(conflicts)}
    (path/'manifest.json').write_text(json.dumps(manifest,indent=2))
    store=Store();bucket=os.environ.get('DATASET_BUCKET','newsintel-datasets')
    for f in (file,path/'manifest.json'):
        store.client.put_object(Bucket=bucket,Key=f'{version}/{f.name}',Body=f.read_bytes(),IfNoneMatch='*')
    return manifest
