"""Weak labels from observed channel membership, never implicit ground truth."""
from collections import Counter, defaultdict
from pathlib import Path
import yaml
from sqlalchemy import select, or_
from sqlalchemy.dialects.postgresql import insert
from newsintel.storage import models as m

POLICY_VERSION = 'antara-channel-v2'
CHANNEL_POLICIES = {'antara': POLICY_VERSION, 'cnn_indonesia': 'cnn-channel-v1', 'idxchannel': 'idx-channel-v2', 'media_indonesia': 'media-channel-v1'}
TAXONOMY_VERSION = '0.2.0'
CANONICAL = {'politics','technology','finance','business','international_news','market_news'}


def channel_mapping(source):
    profile = yaml.safe_load(Path('configs/ingestion.yaml').read_text())['publishers'][source]
    result = {c['name']:c['candidate_label'] for c in profile.get('historical_discovery',{}).get('channels',[]) if c.get('candidate_label')}
    if not set(result.values()) <= CANONICAL:
        raise ValueError('unknown canonical label in channel configuration')
    return result


def resolve(channels, mapping):
    channels = sorted(set(channels))
    candidates = {mapping[c] for c in channels if c in mapping}
    notes = 'observed channels: ' + ', '.join(channels) if channels else 'provenance unavailable'
    if len(candidates)>1:
        return None, 'label_conflict', notes + '; candidates: ' + ', '.join(sorted(candidates))
    if not candidates or any(c not in mapping for c in channels):
        return None, 'review_required', notes
    return next(iter(candidates)), 'mapping_candidate', notes


def label(engine, source, apply=False):
    if source not in CHANNEL_POLICIES:
        raise ValueError('unsupported channel labeling source')
    mapping = channel_mapping(source)
    policy_version = CHANNEL_POLICIES[source]
    with engine.begin() as c:
        evidence=defaultdict(set)
        for url, channel in c.execute(select(m.discoveries.c.article_url,m.discoveries.c.channel).where(m.discoveries.c.source==source).distinct()):
            evidence[url].add(channel)
        rows=c.execute(select(m.articles.c.url,m.labels.c.status,m.labels.c.verified_label).select_from(m.articles.outerjoin(m.labels)).where(m.articles.c.source==source)).all()
        counts=Counter(); candidate_counts=Counter(); changed=[]
        for url, status, verified in rows:
            if status in ('human_verified','excluded') or verified is not None:
                counts['protected']+=1; continue
            candidate, state, notes=resolve(evidence[url],mapping); counts[state]+=1
            if candidate is not None: candidate_counts[candidate]+=1
            changed.append(dict(url=url,candidate_label=candidate,status=state,label_policy_version=policy_version,label_notes=notes))
        if apply:
            for i in range(0,len(changed),500):
                stmt=insert(m.labels).values(changed[i:i+500]); c.execute(stmt.on_conflict_do_update(index_elements=['url'],set_={k:getattr(stmt.excluded,k) for k in ('candidate_label','status','label_policy_version','label_notes')},where=or_(m.labels.c.status.is_(None),~m.labels.c.status.in_(['human_verified','excluded'])) & m.labels.c.verified_label.is_(None)))
    return {'source':source,'applied':apply,'total':len(rows),'counts':dict(counts),'candidate_counts':dict(candidate_counts),'policy_version':policy_version}
