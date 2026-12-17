"""Bounded discovery from explicitly configured listing pages."""
import re
from collections import deque
from urllib.parse import urlsplit, urlunsplit, urljoin, parse_qsl, urlencode
from bs4 import BeautifulSoup


def normalize(url):
    p = urlsplit(url)
    query = urlencode([(k,v) for k,v in parse_qsl(p.query, keep_blank_values=True)
                       if not k.lower().startswith('utm_') and k.lower() not in {'fbclid','gclid'}])
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip('/') or '/', query, ''))


def allowed(url, host):
    p = urlsplit(url)
    h = p.hostname or ''
    return p.scheme == 'https' and not p.username and not p.password and p.port in (None,443) and (h == host or h.endswith('.'+host))


def discover(html, seed, adapter):
    soup = BeautifulSoup(html, 'html.parser')
    if hasattr(adapter, 'listing_links'):
        return adapter.listing_links(soup, seed)
    urls = [urljoin(seed,a['href']) for a in soup.select('a[href]')]
    return sorted({normalize(u) for u in urls if allowed(u,adapter.HOST) and re.search(adapter.URL_PATTERN,urlsplit(u).path)})


def collect(fetch, adapter, seeds, max_pages=10, next_selector='a[rel="next"], link[rel="next"]', on_page=None):
    """Follow explicit next links only; no invented archive URL or completeness claim."""
    queue = deque(normalize(s) for s in seeds)
    visited, articles = set(), set()
    while queue and len(visited) < max_pages:
        page = queue.popleft()
        if page in visited: continue
        if not allowed(page, adapter.HOST): raise ValueError('listing outside publisher')
        html = fetch.get(page)
        visited.add(page)
        page_urls = discover(html,page,adapter)
        articles.update(page_urls)
        if on_page: on_page(page_urls)
        for tag in BeautifulSoup(html,'html.parser').select(next_selector):
            if not tag.get('href'): continue
            target = normalize(urljoin(page,tag['href']))
            if allowed(target,adapter.HOST) and target not in visited and not re.search(adapter.URL_PATTERN,urlsplit(target).path):
                queue.append(target)
    return sorted(articles), len(visited), bool(queue)
