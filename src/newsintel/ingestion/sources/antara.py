"""ANTARA-specific, fail-closed selectors verified on supplied desktop HTML."""
import re
from urllib.parse import urlsplit, urljoin, urlunsplit
from bs4 import BeautifulSoup, NavigableString
from newsintel.ingestion.parser import parse

HOST = 'antaranews.com'
URL_PATTERN = r'^/berita/\d+/[^/]+/?$'
BODY_SELECTOR = 'div.wrap__article-detail-content.post-content'
LISTING_ROOT = 'section .col-md-8 > .wrapper__list__article'
LISTING_SELECTOR = LISTING_ROOT + ' > .card__post-list h2 a[href]'
MAX_NUMBERED_PAGES = 100
PARSER_VERSION = 'antara-0.2'
DATELINE = re.compile(r'^((?:[^\n]{1,100}?\s*)?\(ANTARA\))\s*[-–—]\s*', re.I)
RELATED = re.compile(r'^\s*(?:Baca\s+juga|Baca\s+pula|Simak\s+juga)\s*:', re.I)
BOILERPLATE = re.compile(r'^\s*(?:Pewarta\s*:|Editor\s*:|Copyright\s*©\s*ANTARA|Dilarang keras mengambil konten)', re.I)


def article_url(url):
    p = urlsplit(url)
    if p.scheme == 'https' and p.hostname in (HOST, 'www.' + HOST) and not p.username and not p.password and p.port in (None, 443) and re.fullmatch(URL_PATTERN, p.path):
        return urlunsplit(('https', 'www.' + HOST, p.path.rstrip('/'), '', ''))
    return None


def listing_links(soup, seed):
    roots = soup.select(LISTING_ROOT)
    if not roots or not soup.select(LISTING_SELECTOR):
        raise ValueError('ANTARA listing structure missing; inspect HTML before continuing')
    return sorted({u for a in soup.select(LISTING_SELECTOR) if (u := article_url(urljoin(seed, a['href'])))})


def validate_listing(html, url, page):
    """Catch wrong category, redirects to first page, or changed pagination."""
    soup = BeautifulSoup(html, 'html.parser')
    canonical = soup.select_one('link[rel="canonical"]')
    expected = urlsplit(url).path.rstrip('/')
    if page > 1:
        expected = expected.rsplit('/', 1)[0]
    elif expected.endswith('/1'):
        expected = expected[:-2]
    actual = urlsplit(canonical.get('href', '')).path.rstrip('/') if canonical else ''
    if not canonical or urlsplit(canonical.get('href', '')).hostname not in (HOST, 'www.' + HOST) or actual not in (expected, expected + '/' + str(page)):
        raise ValueError('ANTARA listing canonical channel mismatch')
    active = soup.select_one('.pagination .active')
    if not active or active.get_text(strip=True) != str(page):
        raise ValueError('ANTARA listing page number mismatch or missing pagination')


def clean_body(root):
    for bad in root.select('script,style,ins,aside,nav,figure,footer,.text-muted.small,.alert.alert-info'):
        bad.decompose()
    # Keep editorial text, including genuine quotations; remove standalone related links
    # and related-link segments separated with <br>, not arbitrary keyword matches.
    paragraphs = []
    for p in root.select('p'):
        segments = []
        for br in p.find_all('br'):
            br.replace_with(NavigableString('\n'))
        # get_text with a space preserves inline emphasis boundaries.
        for line in p.get_text(' ', strip=False).splitlines():
            line = ' '.join(line.split())
            if line and not RELATED.match(line) and not BOILERPLATE.match(line):
                segments.append(line)
        if segments:
            paragraphs.append(' '.join(segments))
    body = '\n'.join(paragraphs)
    match = DATELINE.match(body)
    dateline = match.group(1) if match else None
    if match:
        body = body[match.end():]
    return body, dateline


def parse_article(html):
    soup = BeautifulSoup(html, 'html.parser')
    root = soup.select_one(BODY_SELECTOR)
    if root is None:
        raise ValueError('ANTARA body container missing; do not fall back to entire article')
    body, dateline = clean_body(root)
    # Metadata parser is shared; ANTARA always uses audited DOM body, not JSON-LD text.
    return parse(html, BODY_SELECTOR, body_override=body).model_copy(update={'dateline': dateline, 'parser_version': PARSER_VERSION})
