from newsintel.ingestion.discovery import collect,normalize
from newsintel.ingestion.sources import antara
import pytest

def wrap(text): return '<section><div class="col-md-8"><div class="wrapper__list__article"><div class="card__post-list"><h2>'+text+'</h2></div></div></div></section>'

class Fake:
    def get(self,url):
        return {'https://www.antaranews.com/politik': wrap('<a href="/berita/123/test?utm_source=x">a</a>')+'<a rel="next" href="/politik?page=2">next</a>', 'https://www.antaranews.com/politik?page=2':wrap('<a href="/berita/456/test">b</a>')}[url]

def test_pagination():
    urls,pages,truncated=collect(Fake(),antara,['https://www.antaranews.com/politik'])
    assert len(urls)==2 and pages==2 and not truncated

def test_page_bound():
    urls,pages,truncated=collect(Fake(),antara,['https://www.antaranews.com/politik'],1)
    assert len(urls)==1 and pages==1 and truncated

def test_tracking():
    assert normalize('https://www.antaranews.com/berita/123/test?utm_source=x&id=1#foo').endswith('?id=1')

def test_external_seed():
    with pytest.raises(ValueError): collect(Fake(),antara,['https://example.com/'])
