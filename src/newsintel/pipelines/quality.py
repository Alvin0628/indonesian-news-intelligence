"""Read-only corpus audit and explicit, R2-only parser repair."""
import csv
import hashlib
import random
from collections import Counter, defaultdict
from pathlib import Path
from sqlalchemy import select
from newsintel.storage import models as m
from newsintel.ingestion.sources import antara, cnn_indonesia, idxchannel, media_indonesia
from newsintel.pipelines.labeling import CANONICAL


def content_hash(body):
    return hashlib.sha256(' '.join(body.casefold().split()).encode()).hexdigest()


def audit(engine, source):
    with engine.connect() as c:
        rows=c.execute(select(m.articles).where(m.articles.c.source==source).order_by(m.articles.c.url)).mappings().all()
        states=c.execute(select(m.articles.c.url,m.labels.c.status,m.labels.c.candidate_label).select_from(m.articles.outerjoin(m.labels)).where(m.articles.c.source==source)).all()
        evidence=c.execute(select(m.discoveries.c.article_url,m.discoveries.c.channel).where(m.discoveries.c.source==source).distinct()).all()
    from zoneinfo import ZoneInfo
    lengths=Counter(); months=Counter(); cats=Counter(); flags=Counter({k:0 for k in ('missing_hash','missing_date','missing_title','missing_body','missing_category','provenance_unavailable','copyright','notice','related','byline','editor','dateline_in_body')}); versions=Counter(); hashes=Counter(); samples=[]; channels=defaultdict(set)
    for url,ch in evidence: channels[url].add(ch)
    if source == 'media_indonesia': flags.update({'advertisement':0,'encoding_replacement':0})
    dates=[]; total_length=0; body_lengths=[]
    for r in rows:
        body=r['main_text'] or ''; n=len(body); total_length+=n; body_lengths.append(n)
        lengths[next((name for cap,name in [(300,'very_short'),(1000,'short'),(3000,'medium'),(6000,'long')] if n<cap),'very_long')]+=1
        cats[r['raw_category'] or '(missing)']+=1; versions[r['parser_version'] or '(missing)']+=1
        if r['content_hash']: hashes[r['content_hash']]+=1
        else: flags['missing_hash']+=1
        if r['published_at']:
            dates.append(r['published_at']); months[r['published_at'].astimezone(ZoneInfo('Asia/Jakarta')).strftime('%Y-%m')]+=1
        else: flags['missing_date']+=1
        if not (r['title'] or '').strip(): flags['missing_title']+=1
        if not body.strip(): flags['missing_body']+=1
        if not (r['raw_category'] or '').strip(): flags['missing_category']+=1
        if r['url'] not in channels: flags['provenance_unavailable']+=1
        found=[]
        for key,pattern in [('copyright','copyright © antara'),('notice','dilarang keras mengambil konten'),('related','baca juga:'),('byline','pewarta:'),('editor','editor:')]:
            if pattern in body.casefold(): flags[key]+=1; found.append(key)
        if source == 'cnn_indonesia':
            for key, pattern in [('advertisement','advertisement'),('related','lihat juga :'),('video_placeholder','[gambas:')]:
                if pattern in body.casefold(): flags[key]+=1; found.append(key)
        if source == 'idxchannel':
            for key, pattern in [('advertisement','advertisement'),('dateline_in_body','idxchannel –')]:
                if pattern in body.casefold(): flags[key]+=1; found.append(key)
        if source == 'media_indonesia':
            for key, pattern in [('advertisement','advertisement'),('notice','cek berita dan artikel'),('related','baca juga :'),('editor','editor :'),('encoding_replacement','\ufffd')]:
                if pattern in body.casefold(): flags[key]+=1; found.append(key)
        if source == 'antara' and antara.DATELINE.match(body): flags['dateline_in_body']+=1; found.append('dateline_in_body')
        if found and len(samples)<20: samples.append({'url':r['url'],'flags':found})
    return {'source':source,'total':len(rows),'oldest':min(dates).isoformat() if dates else None,'newest':max(dates).isoformat() if dates else None,'avg_body_length':round(total_length/len(rows),1) if rows else None,'min_body_length':min(body_lengths,default=None),'max_body_length':max(body_lengths,default=None),'length_distribution':dict(lengths),'monthly':dict(sorted(months.items())),'raw_categories':dict(cats),'parser_versions':dict(versions),'exact_duplicate_excess':sum(n-1 for n in hashes.values()),'flags':dict(flags),'label_statuses':dict(Counter(s or 'unlabelled' for _,s,_ in states)),'candidate_labels':dict(Counter(v or '(none)' for _,_,v in states)),'channel_article_counts':dict(Counter(ch for r in rows for ch in channels[r['url']])),'flagged_examples':samples}


def reparse(engine, store, source, apply=False, limit=None):
    adapter = {'antara': antara, 'cnn_indonesia': cnn_indonesia, 'idxchannel': idxchannel, 'media_indonesia': media_indonesia}.get(source)
    if adapter is None: raise ValueError('unsupported reparse source')
    with engine.connect() as c:
        q=select(m.articles,m.raw.c.object_key,m.raw.c.sha256).select_from(m.articles.outerjoin(m.raw,m.articles.c.url==m.raw.c.url)).where(m.articles.c.source==source, m.articles.c.parser_version.is_distinct_from(adapter.PARSER_VERSION)).order_by(m.articles.c.url)
        rows=c.execute(q.limit(limit) if limit else q).mappings().all()
    counts=Counter(); errors=[]
    for r in rows:
        if not r['object_key']:
            counts['raw_unavailable']+=1; continue
        try:
            html=store.read(r['object_key'],r['sha256'])
            a=adapter.parse_article(html,expected_url=r['url']) if source in ('idxchannel','media_indonesia') else adapter.parse_article(html)
            # Reject unexpected identity or timestamp changes; repair body only.
            if a.title!=r['title'] or a.published_at!=r['published_at']:
                raise ValueError('title or publication time mismatch')
            if apply:
                with engine.begin() as c:
                    c.execute(m.articles.update().where(m.articles.c.url==r['url'],m.articles.c.parser_version.is_distinct_from(adapter.PARSER_VERSION)).values(main_text=a.main_text,dateline=a.dateline,parser_version=a.parser_version,content_hash=content_hash(a.main_text)))
            counts['reparsed' if apply else 'would_reparse']+=1
            if a.main_text!=r['main_text']: counts['body_changed']+=1
        except Exception as exc:
            counts['failed']+=1; errors.append({'url':r['url'],'error':type(exc).__name__+': '+str(exc)[:160]})
    return {'source':source,'applied':apply,'selected':len(rows),'counts':dict(counts),'errors':errors[:30]}


def sample_labels(engine, source, path, per_label=30, seed=42):
    """Stratified by candidate and channel combination; blind CSV and separate key."""
    adapter = {'antara': antara, 'cnn_indonesia': cnn_indonesia, 'idxchannel': idxchannel, 'media_indonesia': media_indonesia}.get(source)
    if adapter is None: raise ValueError('unsupported label sampling source')
    with engine.connect() as c:
        rows=c.execute(select(m.articles.c.url,m.articles.c.title,m.articles.c.main_text,m.articles.c.raw_category,m.articles.c.content_hash,m.labels.c.candidate_label).join(m.labels).where(m.articles.c.source==source,m.labels.c.status=='mapping_candidate',m.articles.c.parser_version==adapter.PARSER_VERSION).order_by(m.articles.c.url)).mappings().all()
        evidence=c.execute(select(m.discoveries.c.article_url,m.discoveries.c.channel).where(m.discoveries.c.source==source).distinct()).all()
    channels=defaultdict(set)
    for url,ch in evidence: channels[url].add(ch)
    groups=defaultdict(list)
    for row in rows:
        record=dict(row); record['channels']=' + '.join(sorted(channels[row['url']]))
        groups[(row['candidate_label'],record['channels'])].append(record)
    rng=random.Random(seed); chosen=[]; sizes={}
    for (candidate,channel), records in sorted(groups.items()):
        picked=rng.sample(records,min(per_label,len(records))); chosen.extend(picked)
        sizes[candidate+' | '+channel]={'population':len(records),'sample':len(picked)}
    rng.shuffle(chosen)
    path=Path(path); key=path.with_suffix('.key.csv')
    if path.exists() or key.exists(): raise FileExistsError('review or key file already exists')
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8-sig',newline='') as f, key.open('x',encoding='utf-8-sig',newline='') as k:
        review=csv.DictWriter(f,fieldnames=['review_id','title','main_text','human_label','review_notes']);review.writeheader()
        answer=csv.DictWriter(k,fieldnames=['review_id','url','candidate_label','channels','raw_category','content_hash']);answer.writeheader()
        for i,row in enumerate(chosen,1):
            review.writerow({'review_id':i,'title':row['title'],'main_text':row['main_text']})
            answer.writerow({'review_id':i,**{x:row[x] for x in ('url','candidate_label','channels','raw_category','content_hash')}})
    return {'path':str(path),'key':str(key),'sample_size':len(chosen),'strata':sizes,'seed':seed,'note':'Do not give the key to the human reviewer. Samples per candidate/channel combination.'}


def score_labels(path,key_path):
    with Path(key_path).open(encoding='utf-8-sig',newline='') as f:
        key_rows=list(csv.DictReader(f))
    key={r['review_id']:r for r in key_rows}
    if len(key)!=len(key_rows) or len({r['url'] for r in key_rows})!=len(key_rows): raise ValueError('duplicate key rows')
    groups=defaultdict(Counter); classes=defaultdict(Counter); seen=set()
    for k in key.values():
        if k['candidate_label'] not in CANONICAL: raise ValueError('invalid candidate in key')
        groups[k['candidate_label']+' | '+k['channels']]['sampled']+=1
        classes[k['candidate_label']]['sampled']+=1
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            rid=r['review_id']; human=r['human_label'].strip().lower()
            if rid in seen or rid not in key or (human and human not in CANONICAL|{'excluded','ambiguous'}): raise ValueError('invalid or duplicate review row')
            seen.add(rid); k=key[rid]; candidate=k['candidate_label']
            if human:
                for group in (groups[candidate+' | '+k['channels']],classes[candidate]):
                    group['reviewed']+=1;group['matches']+=int(human==candidate);group['human_'+human]+=1
    def report(data): return {k:{**v,'reviewed':v['reviewed'],'matches':v['matches'],'agreement':v['matches']/v['reviewed'] if v['reviewed'] else None} for k,v in data.items()}
    return {'strata':report(groups),'by_candidate':report(classes),'note':'Sample agreement only; not a population-weighted estimate. Ambiguous/excluded are disagreements. No ground-truth promotion or database writes.'}
