import pytest
from newsintel.ingestion.backfill import numbered_collect
from newsintel.ingestion.sources import antara

class Fake:
    def __init__(self, pages): self.pages=pages; self.calls=[]
    def get(self,url): self.calls.append(url); return self.pages[url]

def channel(name): return dict(name=name,url_template=f'https://www.antaranews.com/{name}/{{page}}')
def page(name,n): return f'https://www.antaranews.com/{name}/{n}'
def html(n): return f'<section><div class="col-md-8"><div class="wrapper__list__article"><div class="card__post-list"><h2><a href="/berita/{n}/test">article</a></h2></div></div></div></section>'

def test_per_channel_cap_and_persistence():
    f=Fake({page(c,n):html(n) for c in ['politik','tekno'] for n in [1,2]}); saved=[]
    urls,pages,truncated,reports=numbered_collect(f,antara,[channel('politik'),channel('tekno')],2,lambda *args:saved.append(args))
    assert pages==4 and len(urls)==2 and len(saved)==4 and truncated
    assert all(r['stop_reason']=='page_cap' for r in reports)

def test_repeated_page():
    f=Fake({page('politik',1):html(1),page('politik',2):html(1)}); saved=[]
    _,pages,_,reports=numbered_collect(f,antara,[channel('politik')],100,lambda *args:saved.append(args))
    assert pages==2 and len(saved)==1 and reports[0]['stop_reason']=='repeated_page'

def test_empty_page():
    f=Fake({page('politik',1):''}); saved=[]
    with pytest.raises(ValueError,match='structure missing'): numbered_collect(f,antara,[channel('politik')],100,lambda *args:saved.append(args))
    assert not saved

def test_limit():
    with pytest.raises(ValueError): numbered_collect(Fake({}),antara,[channel('politik')],101,lambda x:None)

def test_interruption_keeps_previous_page():
    f=Fake({page('politik',1):html(1)}); saved=[]
    with pytest.raises(KeyError): numbered_collect(f,antara,[channel('politik')],2,lambda *args:saved.append(args))
    assert len(saved)==1
