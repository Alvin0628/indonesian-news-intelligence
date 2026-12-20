import importlib
import pytest
from newsintel.ingestion.discovery import allowed,discover
from newsintel.ingestion.parser import parse
@pytest.mark.parametrize('source', ['antara', 'detik', 'cnn_indonesia', 'kompas', 'liputan6', 'cnbc_indonesia', 'kontan', 'bisnis', 'idxchannel', 'investor', 'katadata', 'tempo', 'media_indonesia', 'tek_id', 'dailysocial'])
def test_adapter(source):
    adapter=importlib.import_module('newsintel.ingestion.sources.'+source)
    html='<meta property="og:title" content="Test"><meta property="article:published_time" content="2026-12-01T10:00:00+07:00"><article><p>'+('synthetic article content '*10)+'</p></article>'
    if source=='antara': html=html.replace('<article>','<div class="wrap__article-detail-content post-content">').replace('</article>','</div>')
    if source=="cnn_indonesia": html=html.replace("<article>",'<div id="article-content-body" class="detail__body-text">').replace("</article>","</div>")
    if source=='idxchannel':
        html=html.replace('<article>','<link rel="canonical" href="https://www.idxchannel.com/market-news/test"><div class="detail--article"><div class="article--content"><div id="detail"><div class="content"><div class="text-body--">').replace('</article>','</div></div></div></div></div>')
    if source=='media_indonesia':
        html=html.replace('<article>','<link rel="canonical" href="https://mediaindonesia.com/internasional/123/test"><section class="detail"><div class="article">').replace('</article>','</div></section>')
    assert adapter.parse_article(html).title=='Test' 
def test_host():
    assert allowed('https://www.detik.com/a','detik.com')
    assert not allowed('https://detik.com.evil.test/a','detik.com')
def test_missing_date():
    with pytest.raises(ValueError): parse('<article>test</article>','article')
