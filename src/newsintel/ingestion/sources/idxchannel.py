"""IDX daily index and editorial article adapter, based on desktop HTML samples."""
import re
from datetime import datetime
from urllib.parse import parse_qs, urljoin, urlsplit, urlunsplit, urlencode
from bs4 import BeautifulSoup
from newsintel.ingestion.parser import parse

HOST = 'idxchannel.com'
BASE = 'https://www.idxchannel.com'
CHANNEL_IDS = {'market-news': '1', 'technology': '89397'}
URL_PATTERN = r'^/(?:market-news|technology)/[a-zA-Z0-9][a-zA-Z0-9_-]*/?$'
BODY_SELECTOR = '.detail--article .article--content #detail .content .text-body--'
PARSER_VERSION = 'idx-1.0'
MAX_DAILY_PAGES = 100
NEXT_PATTERN = re.compile(r"""^\s*myFunction\(\s*(['"])(.*?)\1\s*\)\s*;?\s*(?:return false;?)?\s*$""")
EMPTY = re.compile(r'(?:tidak ada|belum ada)\s+(?:data|berita|artikel)|(?:data|berita|artikel)\s+tidak ditemukan', re.I)


def article_url(url):
    p = urlsplit(url)
    if (p.scheme == 'https' and p.hostname in (HOST, 'www.'+HOST)
            and not p.username and not p.password and p.port in (None, 443)
            and re.fullmatch(URL_PATTERN, p.path)):
        return urlunsplit(('https', 'www.'+HOST, p.path.rstrip('/'), '', ''))
    return None


def daily_url(day, channel):
    return BASE + '/indeks?' + urlencode({'date': day.isoformat(), 'idkanal': CHANNEL_IDS[channel]})


def _index_context(url):
    p = urlsplit(url)
    q = parse_qs(p.query)
    first = p.path == '/indeks'
    if (p.scheme != 'https' or p.hostname not in (HOST, 'www.'+HOST)
            or p.username or p.password or p.port not in (None, 443) or p.fragment
            or (not first and not re.fullmatch(r'/indeks/more/\d+', p.path))
            or set(q) != {'date', 'idkanal'} or any(len(v) != 1 for v in q.values())):
        raise ValueError('IDX invalid index URL')
    channel = next((name for name, id_ in CHANNEL_IDS.items() if id_ == q['idkanal'][0]), None)
    if channel is None:
        raise ValueError('IDX unknown index channel')
    day = datetime.strptime(q['date'][0], '%Y-%m-%d' if first else '%d-%m-%Y').date()
    return day, channel, first


def _not_found(area):
    """The publisher's actual empty-index marker (observed in HTTPX HTML)."""
    return any(' '.join(h.get_text(' ', strip=True).split()).casefold() == 'not found'
               for h in area.select('.index-content--notfound h5'))


def listing_page(html, url):
    """Read initial full page or AJAX fragment; follow only the emitted next URL."""
    day, channel, first = _index_context(url)
    soup = BeautifulSoup(html, 'html.parser')
    if first:
        date_input = soup.select_one('#filter input[name="date"]')
        selected = soup.select_one('#filter select[name="idkanal"] option[selected]')
        if (not date_input or date_input.get('value') != day.isoformat()
                or not selected or selected.get('value') != CHANNEL_IDS[channel]):
            raise ValueError('IDX index date/channel mismatch')
        area = soup.select_one('.indeks-berita #left')
        if area is None:
            raise ValueError('IDX index layout missing')
        roots = area.select('.container-news')
        if not roots and not _not_found(area) and not EMPTY.search(area.get_text(' ', strip=True)):
            raise ValueError('IDX index listing missing (unverified empty state)')
        cards = [card for root in roots for card in root.select('.bt-con')]
    else:
        # AJAX callback appends a fragment to #AddRow. A full document is
        # unexpected (e.g. blocked page or fallback to another date).
        if soup.find('html') or soup.select_one('#filter'):
            raise ValueError('IDX expected load-more fragment')
        area = soup
        cards = area.select('.bt-con')
        recognized_empty = (bool(area.select_one('.container-news, #AddRow')) and not area.get_text(' ', strip=True)) or not str(soup).strip()
        if (not cards and not EMPTY.search(area.get_text(' ', strip=True))
                and not _not_found(area) and not recognized_empty and html.strip() not in ('', b'')):
            raise ValueError('IDX load-more shape unverified')
    urls = set()
    for card in cards:
        # IDX renders the same headline class in an h2 on full indexes
        # and in a div in actual Load More fragments.
        anchor = card.select_one('h2.list-berita-baru a[href], div.list-berita-baru a[href]')
        clock = card.select_one('.mh-clock')
        if not anchor or not clock:
            raise ValueError('IDX editorial listing card incomplete')
        timestamp = re.search(r'\b\d{2}/\d{2}/\d{4}\b', clock.get_text(' ', strip=True))
        if not timestamp or datetime.strptime(timestamp.group(), '%d/%m/%Y').date() != day:
            raise ValueError('IDX listing card date mismatch')
        target = article_url(urljoin(url, anchor['href']))
        if target and urlsplit(target).path.split('/')[1] == channel:
            urls.add(target)
        elif target:
            raise ValueError('IDX listing card channel mismatch')
        # Non-editorial URLs (video/photo) are not article candidates.
    next_tag = area.select_one('#NextRow, #nextrow')
    if _not_found(area) and (cards or next_tag):
        raise ValueError('IDX contradictory empty index marker')
    next_url = None
    if next_tag:
        match = NEXT_PATTERN.fullmatch(next_tag.get('onclick', ''))
        if not match:
            raise ValueError('IDX unrecognized Load More control')
        next_url = urljoin(url, match.group(2))
        next_day, next_channel, next_first = _index_context(next_url)
        if next_first or next_day != day or next_channel != channel:
            raise ValueError('IDX Load More changed date/channel')
    return sorted(urls), next_url


def listing_links(soup, seed):
    return listing_page(str(soup), seed)[0]


def parse_article(html, expected_url=None):
    soup = BeautifulSoup(html, 'html.parser')
    root = soup.select_one(BODY_SELECTOR)
    if root is None:
        raise ValueError('IDX editorial body missing')
    canonical = soup.select_one('link[rel="canonical"]')
    url = article_url(canonical.get('href', '')) if canonical else None
    if not url:
        raise ValueError('IDX unsupported article canonical')
    if expected_url is not None and url != article_url(expected_url):
        raise ValueError('IDX article canonical identity mismatch')
    category = urlsplit(url).path.split('/')[1]
    breadcrumb = soup.select_one('.detail--breadcrumb a:last-child')
    if breadcrumb:
        crumb = urlsplit(urljoin(BASE, breadcrumb.get('href', ''))).path.strip('/')
        if crumb != category:
            raise ValueError('IDX article channel mismatch')
    for bad in root.select('script,style,aside,nav,figure,footer,iframe,ins,.baca-juga-new,.content-ads,.bg-ads,.paging,.next-but,[hidden],[style*="display: none"]'):
        bad.decompose()
    paragraphs = []
    dateline = None
    for p in root.select('p'):
        value = ' '.join(p.get_text(' ', strip=True).split())
        if not value or re.match(r'^(?:Baca\s+juga\s*:|Lihat\s+juga\s*:|ADVERTISEMENT\b|Editor\s*:|Copyright\b)', value, re.I):
            continue
        if not paragraphs:
            match = re.match(r'^IDX\s*Channel\s*[-–—:]\s*', value, re.I)
            if match:
                dateline = match.group().rstrip(' -–—:')
                value = value[match.end():]
        if value:
            paragraphs.append(value)
    result = parse(html, BODY_SELECTOR, body_override='\n'.join(paragraphs))
    return result.model_copy(update={'raw_category': category, 'dateline': dateline, 'parser_version': PARSER_VERSION})
