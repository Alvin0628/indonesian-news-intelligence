"""Regression tests for the sixth class and correction of stored IDX v1 weak labels."""
from datetime import datetime, timezone, date
from pathlib import Path
import csv
import yaml
from sqlalchemy import create_engine, select
from newsintel.pipelines import labeling, quality
from newsintel.pipelines.corpus_builder import eligible_query
from newsintel.storage import models as m


def test_taxonomy_and_source_mappings():
    data = yaml.safe_load(Path('src/newsintel/config/labels/label_map.yaml').read_text())
    manifest = yaml.safe_load(Path('lab/data_snapshot/manifest.yaml').read_text())
    assert {c['id'] for c in data['canonical_classes']} == labeling.CANONICAL
    assert len(labeling.CANONICAL) == 6
    assert data['taxonomy_version'] == labeling.TAXONOMY_VERSION == manifest['dataset']['taxonomy']['version']
    assert set(manifest['dataset']['volume']['valid_records_by_class']) == labeling.CANONICAL
    assert labeling.channel_mapping('idxchannel') == {'market-news':'market_news','technology':'technology'}
    assert labeling.channel_mapping('antara')['bursa']=='market_news'
    assert labeling.channel_mapping('cnn_indonesia')['keuangan']=='finance'
    assert {x['raw_category']:x['candidate_label'] for x in data['source_category_mappings']['idxchannel']} == labeling.channel_mapping('idxchannel')
    assert labeling.resolve(['market-news','technology'],labeling.channel_mapping('idxchannel'))[:2] == (None,'label_conflict')


def test_v1_relabel_preview_apply_protection_and_gold_eligibility(tmp_path):
    e=create_engine('sqlite://'); m.metadata.create_all(e)
    now=datetime(2026,12,11,8,tzinfo=timezone.utc)
    rows=[
        ('market','idxchannel','market-news','finance','mapping_candidate',None),
        ('tech','idxchannel','technology','technology','mapping_candidate',None),
        ('verified','idxchannel','market-news','finance','human_verified','finance'),
        ('excluded','idxchannel','market-news','finance','excluded',None),
        ('other','antara','bursa','finance','mapping_candidate',None),
        ('gold_market','idxchannel','market-news','market_news','human_verified','market_news'),
    ]
    with e.begin() as c:
        c.execute(m.publishers.insert(),[{'id':'idxchannel'},{'id':'antara'}])
        c.execute(m.runs.insert().values(id='sample',mode='backfill',status='completed',started_at=now))
        for i,(url,source,channel,candidate,status,verified) in enumerate(rows):
            c.execute(m.registry.insert().values(url=url,source=source,status='parsed'))
            c.execute(m.articles.insert().values(url=url,source=source,title='Synthetic input',main_text='Body text',published_at=now,raw_category=channel,parser_version='idx-1.0' if source=='idxchannel' else 'antara-0.2',content_hash=str(i)*64))
            c.execute(m.raw.insert().values(url=url,object_key=f'raw/{url}',sha256='x'))
            c.execute(m.discoveries.insert().values(article_url=url,run_id='sample',channel=channel,source=source,listing_url='https://example.com/index',page_number=1,discovered_at=now))
            c.execute(m.labels.insert().values(url=url,candidate_label=candidate,verified_label=verified,status=status,label_policy_version='idx-channel-v1' if source=='idxchannel' else 'antara-channel-v1'))
    preview=labeling.label(e,'idxchannel')
    assert preview['candidate_counts']=={'market_news':1,'technology':1}
    assert preview['counts']=={'mapping_candidate':2,'protected':3}
    with e.connect() as c:
        assert c.execute(select(m.labels.c.candidate_label).where(m.labels.c.url=='market')).scalar_one()=='finance'
    result=labeling.label(e,'idxchannel',True)
    assert result['policy_version']=='idx-channel-v2'
    with e.connect() as c:
        data={r.url:r for r in c.execute(select(m.labels))}
        assert (data['market'].candidate_label,data['market'].status,data['market'].label_policy_version)==('market_news','mapping_candidate','idx-channel-v2')
        assert data['tech'].candidate_label=='technology'
        assert data['verified'].verified_label=='finance' and data['verified'].label_policy_version=='idx-channel-v1'
        assert data['excluded'].status=='excluded'
        assert data['other'].candidate_label=='finance' and data['other'].label_policy_version=='antara-channel-v1'
        assert len(c.execute(select(m.articles)).all())==len(rows)
        assert len(c.execute(select(m.raw)).all())==len(rows)
        assert 'gold_market' in {r.url for r in c.execute(eligible_query(date(2026,1,1),date(2026,12,11)))}
    sample=quality.sample_labels(e,'idxchannel',tmp_path/'review_v2.csv',100)
    with Path(sample['path']).open(encoding='utf-8-sig',newline='') as f:
        review=list(csv.DictReader(f))
    with Path(sample['key']).open(encoding='utf-8-sig',newline='') as f:
        keys={r['review_id']:r['candidate_label'] for r in csv.DictReader(f)}
    for row in review:
        row['human_label']=keys[row['review_id']]
    with Path(sample['path']).open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=review[0].keys());writer.writeheader();writer.writerows(review)
    assert quality.score_labels(sample['path'],sample['key'])['by_candidate']['market_news']['agreement']==1.0
