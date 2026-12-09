import argparse
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
from newsintel.storage.database import engine
from newsintel.storage.object_store import Store
from newsintel.pipelines.acquisition import run

def main():
    load_dotenv();p=argparse.ArgumentParser();p.add_argument('command',choices=['ingest']);p.add_argument('--source',required=True);p.add_argument('--mode',choices=['incremental','backfill','recovery'],default='incremental');p.add_argument('--start-date');p.add_argument('--end-date');p.add_argument('--limit',type=int,default=20);a=p.parse_args()
    end=datetime.now(timezone.utc);start=end-timedelta(hours=48)
    if a.mode!='incremental':
        if not a.start_date or not a.end_date: p.error('dates required')
        start=datetime.fromisoformat(a.start_date).replace(tzinfo=ZoneInfo('Asia/Jakarta'));end=datetime.fromisoformat(a.end_date).replace(tzinfo=ZoneInfo('Asia/Jakarta'))+timedelta(days=1)
    if start>=end or a.limit<1: p.error('invalid range or limit')
    result=run(engine(),Store(),a.source,start,end,a.mode,a.limit);print(result)
    if result['failed']: raise SystemExit(1)
if __name__=='__main__': main()
