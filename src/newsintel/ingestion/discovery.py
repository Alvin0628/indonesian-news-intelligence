import re
from urllib.parse import urlsplit, urlunsplit, urljoin
from bs4 import BeautifulSoup

def normalize(url):
    p=urlsplit(url)
    return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path.rstrip('/') or '/',p.query,''))
def allowed(url,host):
    p=urlsplit(url); h=p.hostname or ''
    return p.scheme=='https' and not p.username and not p.password and (h==host or h.endswith('.'+host))
def discover(html,seed,adapter):
    soup=BeautifulSoup(html,'html.parser')
    urls=[urljoin(seed,a['href']) for a in soup.select('a[href]')]
    return sorted({normalize(u) for u in urls if allowed(u,adapter.HOST) and re.search(adapter.URL_PATTERN,urlsplit(u).path)})
