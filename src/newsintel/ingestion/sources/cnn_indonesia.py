"""CNN desktop index and editorial body adapter; fail closed on layout drift."""
import re
from urllib.parse import urlsplit, urljoin, urlunsplit
from bs4 import BeautifulSoup
from newsintel.ingestion.parser import parse
HOST = 'cnnindonesia.com'
URL_PATTERN = r'^/(?:nasional|internasional|ekonomi|teknologi)/\d{14}-\d+-\d+/[^/]+/?$'
BODY_SELECTOR = '#article-content-body.detail__body-text'
LISTING_ROOT = '.w-leftcontent .flex.flex-col.gap-5'
MAX_NUMBERED_PAGES = 200
PARSER_VERSION = 'cnn-0.2'
DATELINE = re.compile(r'^.{1,100},\s*CNN Indonesia$', re.I)

def article_url(url):
    p = urlsplit(url)
    if p.scheme == 'https' and p.hostname in (HOST, 'www.'+HOST) and not p.username and not p.password and p.port in (None,443) and re.fullmatch(URL_PATTERN,p.path):
        return urlunsplit(('https','www.'+HOST,p.path.rstrip('/'),'',''))
    return None

def listing_links(soup, seed):
    roots = soup.select(LISTING_ROOT)
    if not roots: raise ValueError('CNN index listing missing')
    return sorted({u for root in roots for a in root.select('article a[href], article > a[href]') if (u:=article_url(urljoin(seed,a['href'])))})

def validate_listing(html,url,page):
    soup=BeautifulSoup(html,'html.parser')
    canonical=soup.select_one('link[rel="canonical"]')
    actual=urlsplit(canonical.get('href','')) if canonical else None
    expected=urlsplit(url)
    if not actual or actual.hostname not in (HOST,'www.'+HOST) or actual.path.rstrip('/')!=expected.path.rstrip('/'):
        raise ValueError('CNN index canonical mismatch')
    active=soup.select('a.bg-cnn_red[dtr-evt="halaman"]')
    if len(active)!=1 or active[0].get_text(strip=True)!=str(page):
        raise ValueError('CNN active page mismatch')

def parse_article(html):
    soup=BeautifulSoup(html,'html.parser')
    root=soup.select_one(BODY_SELECTOR)
    if root is None: raise ValueError('CNN editorial body missing')
    if soup.select_one('meta[name="articletype"]') and soup.select_one('meta[name="articletype"]').get('content')!='singlepage':
        raise ValueError('CNN unsupported article type')
    dateline=None
    first=root.find('strong',recursive=False)
    if first and DATELINE.fullmatch(first.get_text(' ',strip=True)): dateline=first.get_text(' ',strip=True)
    for bad in root.select('script,style,aside,nav,figure,footer,table.linksisip,.paradetail,.detail_ads,iframe,ins'):
        bad.decompose()
    paragraphs=[]
    for p in root.select('p'):
        text=' '.join(p.get_text(' ',strip=True).split())
        if text and not re.match(r'^(?:\[Gambas:|ADVERTISEMENT\b|SCROLL TO CONTINUE|Lihat Juga\s*:|Baca Juga\s*:)',text,re.I): paragraphs.append(text)
    category=soup.select_one('meta[name="subkanal"]')
    parsed=parse(html,BODY_SELECTOR,body_override='\n'.join(paragraphs))
    return parsed.model_copy(update={'raw_category':category.get('content') if category and category.get('content') else parsed.raw_category,'dateline':dateline,'parser_version':PARSER_VERSION})
