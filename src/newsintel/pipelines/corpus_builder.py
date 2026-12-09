"""Export verified records only; exact duplicates removed before split."""
import hashlib, json, os
from pathlib import Path
import pandas as pd
from sqlalchemy import text
from newsintel.storage.object_store import Store


def export(engine, version, minimum=5000):
    if not version.isidentifier(): raise ValueError('invalid version')
    with engine.connect() as c:
        df=pd.read_sql(text("SELECT a.*, l.verified_label FROM articles a JOIN article_labels l USING(url) WHERE l.status='human_verified' AND l.verified_label IS NOT NULL AND a.published_at >= '2026-01-01T00:00:00+07:00' AND a.published_at < '2026-12-09T00:00:00+07:00' ORDER BY a.url"),c)
    df=df.drop_duplicates('content_hash').copy()
    if len(df)<minimum: raise ValueError(f'Only {len(df)} verified unique records')
    # Stable hash assignment; near-duplicate grouping must be completed before academic freeze.
    df['split']=df.content_hash.map(lambda h: 'train' if int(h[:8],16)%100<80 else ('validation' if int(h[:8],16)%100<90 else 'test'))
    path=Path('data/processed')/version;path.mkdir(parents=True,exist_ok=False)
    file=path/'articles.parquet';df.to_parquet(file,index=False)
    manifest={'version':version,'status':'draft_requires_near_duplicate_audit','count':len(df),'sha256':hashlib.sha256(file.read_bytes()).hexdigest(),'classes':df.verified_label.value_counts().to_dict(),'splits':df.split.value_counts().to_dict()}
    (path/'manifest.json').write_text(json.dumps(manifest,indent=2))
    store=Store();bucket=os.environ.get('DATASET_BUCKET','newsintel-datasets')
    for f in (file,path/'manifest.json'):
        store.client.put_object(Bucket=bucket,Key=f'{version}/{f.name}',Body=f.read_bytes(),IfNoneMatch='*')
    return manifest
