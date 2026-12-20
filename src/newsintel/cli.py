"""NewsIntel operator CLI; run from repository root."""
import argparse
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import yaml
from dotenv import load_dotenv
from newsintel.ingestion.recon import inspect_sample
from newsintel.storage.database import engine
from newsintel.storage.object_store import Store
from newsintel.pipelines.acquisition import run
from newsintel.pipelines.labeling import label
from newsintel.pipelines.quality import audit, reparse, sample_labels, score_labels


def main():
    load_dotenv()
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['ingest','inspect-sample','audit','label','reparse','label-sample','label-score'])
    p.add_argument('--source',required=True)
    p.add_argument('--mode',choices=['incremental','backfill','recovery'],default='incremental')
    p.add_argument('--start-date',type=date.fromisoformat);p.add_argument('--end-date',type=date.fromisoformat)
    p.add_argument('--limit',type=int,help='ingest default: 20; reparse default: all old-parser rows')
    p.add_argument('--listing');p.add_argument('--listing-url');p.add_argument('--article')
    p.add_argument('--channel');p.add_argument('--max-pages',type=int,help='numbered/Media: final logical listing page; IDX: maximum requests per date/channel (including first page)');p.add_argument('--start-page',type=int,help='numbered/Media backfill: first logical page (requires one channel); max-pages is the final page');p.add_argument('--discover-only',action='store_true')
    p.add_argument('--apply',action='store_true',help='commit reparse or label changes; otherwise preview only')
    p.add_argument('--output',help='new CSV path for label-sample');p.add_argument('--input',help='reviewed CSV for label-score');p.add_argument('--key',help='separate sampling key CSV')
    p.add_argument('--per-label',type=int,default=30);p.add_argument('--seed',type=int,default=42)
    a=p.parse_args();cfg=yaml.safe_load(Path('configs/ingestion.yaml').read_text())
    if a.source not in cfg['publishers']: p.error('unknown publisher')
    if a.limit is not None and a.limit<1 or a.per_label<1: p.error('invalid limit/sample size')
    if a.apply and a.command not in ('reparse','label'): p.error('--apply only for reparse or label')
    if a.command=='inspect-sample':
        if not all((a.listing,a.listing_url,a.article)): p.error('listing, listing-url and article required')
        result=inspect_sample(a.source,a.listing,a.listing_url,a.article)
    elif a.command=='audit': result=audit(engine(),a.source)
    elif a.command=='label': result=label(engine(),a.source,a.apply)
    elif a.command=='reparse': result=reparse(engine(),Store(),a.source,a.apply,a.limit)
    elif a.command=='label-sample':
        if not a.output: p.error('--output required')
        result=sample_labels(engine(),a.source,a.output,a.per_label,a.seed)
    elif a.command=='label-score':
        if not a.input: p.error('--input required')
        result=score_labels(a.input,a.key or Path(a.input).with_suffix('.key.csv'))
    else:
        profile=cfg['publishers'][a.source]
        if not profile['approved']: p.error('publisher approval required in configs/ingestion.yaml')
        if a.channel and a.channel not in {x['name'] for x in profile.get('historical_discovery',{}).get('channels',[])}: p.error('unknown channel')
        end=datetime.now(timezone.utc);start=end-timedelta(hours=cfg['lookback_hours'])
        if a.mode!='incremental':
            if not a.start_date or not a.end_date: p.error('dates required')
            tz=ZoneInfo('Asia/Jakarta')
            start=datetime.combine(a.start_date,datetime.min.time(),tzinfo=tz)
            end=datetime.combine(a.end_date+timedelta(days=1),datetime.min.time(),tzinfo=tz)
        elif a.start_date or a.end_date: p.error('dates only for backfill/recovery')
        if a.max_pages is not None and not 1<=a.max_pages<=profile.get('historical_discovery',{}).get('max_pages',100): p.error('invalid max-pages')
        if a.start_page is not None:
            spec=profile.get('historical_discovery',{})
            if a.mode!='backfill' or not a.channel or spec.get('strategy') not in ('numbered_pagination','offset_pagination'): p.error('--start-page requires numbered/offset backfill and --channel')
            if not 1<=a.start_page<=(a.max_pages or spec.get('max_pages',100)): p.error('invalid start-page bounds')
        if a.mode=='recovery' and (a.discover_only or a.max_pages): p.error('recovery does not discover pages')
        if start>=end: p.error('invalid date range')
        result=run(engine(),None if a.discover_only else Store(),a.source,start,end,a.mode,a.limit or 20,channel=a.channel,max_pages=a.max_pages,discover_only=a.discover_only,start_page=a.start_page or 1)
    print(json.dumps(result,ensure_ascii=True,indent=2))
    if result.get('failed') or result.get('counts',{}).get('failed') or result.get('counts',{}).get('raw_unavailable'): raise SystemExit(1)

if __name__=='__main__': main()
