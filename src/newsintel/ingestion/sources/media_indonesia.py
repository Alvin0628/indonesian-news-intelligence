"""Media Indonesia: scoped offset index and editorial-only article parsing."""
import re
from urllib.parse import urljoin, urlsplit, urlunsplit
from bs4 import BeautifulSoup
from newsintel.ingestion.parser import parse

HOST = 'mediaindonesia.com'
BASE = 'https://' + HOST
CHANNELS = ('politik-dan-hukum', 'internasional')
URL_PATTERN = r'^/(?:politik-dan-hukum|internasional)/\d+/[^/]+/?$'
LISTING_ROOT = 'section.mid-ct .column.is-8 ul.list-3'
BODY_SELECTOR = 'section.detail div.article'
OFFSET_STEP = 20
MAX_OFFSET = 2000
MAX_OFFSET_PAGES = MAX_OFFSET // OFFSET_STEP + 1
PARSER_VERSION = 'media-1.0'


def _publisher_url(url):
    p = urlsplit(url)
    return (p.scheme == 'https' and p.hostname in (HOST, 'www.' + HOST)
            and not p.username and not p.password and p.port in (None, 443))


def article_url(url):
    p = urlsplit(url)
    if _publisher_url(url) and re.fullmatch(URL_PATTERN, p.path):
        return urlunsplit(('https', HOST, p.path.rstrip('/'), '', ''))
    return None


def listing_url(channel, page):
    if channel not in CHANNELS or not 1 <= page <= MAX_OFFSET_PAGES:
        raise ValueError('Media invalid channel/page')
    offset = (page - 1) * OFFSET_STEP
    return f'{BASE}/{channel}' + (f'/{offset}' if offset else '')


def _index_context(url):
    p = urlsplit(url)
    match = re.fullmatch(r'/(politik-dan-hukum|internasional)(?:/(0|[1-9]\d*))?/?', p.path)
    if not _publisher_url(url) or not match or p.query or p.fragment:
        raise ValueError('Media index URL invalid')
    offset = int(match.group(2) or 0)
    if offset % OFFSET_STEP:
        raise ValueError('Media invalid listing offset')
    return match.group(1), offset


def _listing(soup, seed):
    channel, offset = _index_context(seed)
    if offset > MAX_OFFSET:
        raise ValueError('Media offset exceeds cap')
    canonical = soup.select_one('link[rel="canonical"]')
    if not canonical:
        raise ValueError('Media index canonical missing')
    canon_channel, canon_offset = _index_context(urljoin(seed, canonical.get('href', '')))
    # Some paginated pages may canonicalize to the channel root. In that
    # case the scoped PREV/NEXT offsets must supply pagination evidence.
    if canon_channel != channel or canon_offset not in (0, offset):
        raise ValueError('Media index canonical mismatch')
    roots = soup.select(LISTING_ROOT)
    if len(roots) != 1:
        raise ValueError('Media index listing missing or ambiguous')
    root = roots[0]
    cards = root.select(':scope > li')
    urls = set()
    for card in cards:
        if 'genie-ads' in card.get('class', []):
            continue
        a = card.select_one('h3 a[href]')
        if not a:
            raise ValueError('Media editorial listing card incomplete')
        u = article_url(urljoin(seed, a['href']))
        if not u or urlsplit(u).path.split('/')[1] != channel:
            raise ValueError('Media unexpected editorial URL/channel')
        urls.add(u)
    if not urls:
        raise ValueError('Media index empty (unverified empty state)')
    pagination = root.parent.select_one('.pagination')
    if pagination is None:
        raise ValueError('Media pagination controls missing')
    prevs, nexts = [], []
    for a in pagination.select('a[href]'):
        label = a.get_text(' ', strip=True).upper()
        if label not in ('PREV', 'NEXT'):
            continue
        target = urljoin(seed, a['href'])
        other_channel, other_offset = _index_context(target)
        if other_channel != channel:
            raise ValueError('Media pagination channel mismatch')
        # Actual Media HTML at /40 has PREV -> channel root and NEXT -> /60.
        # PREV is never followed: it may point one step back or to the root.
        # NEXT must still be precisely one step forward on the same channel.
        expected = max(0, offset - OFFSET_STEP) if label == 'PREV' else offset + OFFSET_STEP
        allowed_offsets = (0, expected) if label == 'PREV' else (expected,)
        if other_offset not in allowed_offsets:
            raise ValueError('Media pagination offset mismatch')
        (prevs if label == 'PREV' else nexts).append(other_offset if label == 'PREV' else target)
    if len(prevs) > 1 or len(nexts) > 1 or (offset > 0 and not prevs and not nexts):
        raise ValueError('Media pagination evidence ambiguous')
    # Root-only PREV cannot prove a later terminal page's identity when
    # canonical also points to the root. Preserve the diagnostic instead.
    if offset > OFFSET_STEP and canon_offset == 0 and prevs == [0] and not nexts:
        raise ValueError('Media terminal page offset unverified')
    return sorted(urls), nexts[0] if nexts else None


def listing_page(html, seed):
    return _listing(BeautifulSoup(html, 'html.parser'), seed)


def listing_links(soup, seed):
    return _listing(soup, seed)[0]


def parse_article(html, expected_url=None):
    soup = BeautifulSoup(html, 'html.parser')
    root = soup.select_one(BODY_SELECTOR)
    if root is None:
        raise ValueError('Media editorial body missing')
    canonical = soup.select_one('link[rel="canonical"]')
    url = article_url(canonical.get('href', '')) if canonical else None
    if not url:
        raise ValueError('Media article canonical missing or unsupported')
    if expected_url is not None and article_url(expected_url) != url:
        raise ValueError('Media article canonical identity mismatch')
    for bad in root.select('script,style,aside,nav,figure,footer,iframe,ins,.related-news,.ext-channel,.info-author,.genie-ads,._ap_apex_ad,.gliaplayer-container,[hidden],[style*="display: none"]'):
        bad.decompose()
    paragraphs = []
    for p in root.select('p'):
        value = ' '.join(p.get_text(' ', strip=True).split())
        if not value or re.match(r'^(?:Baca\s+Juga\s*:|Lihat\s+Juga\s*:|Editor\s*:|Copyright\b|ADVERTISEMENT\b|Cek berita dan artikel)', value, re.I):
            continue
        paragraphs.append(value)
    result = parse(html, BODY_SELECTOR, body_override='\n'.join(paragraphs))
    return result.model_copy(update={
        'raw_category': urlsplit(url).path.split('/')[1],
        'parser_version': PARSER_VERSION,
    })
