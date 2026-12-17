import json, re
from datetime import datetime
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field
class Article(BaseModel):
    title: str = Field(min_length=1)
    main_text: str = Field(min_length=100)
    published_at: datetime
    raw_category: str | None = None
    parser_version: str = '0.1'
    dateline: str | None = None
def parse(html, selector, body_override=None):
    soup=BeautifulSoup(html,'html.parser')
    def meta(key):
        tag=soup.find('meta',attrs={'property':key}) or soup.find('meta',attrs={'name':key})
        return tag.get('content') if tag else None
    def walk(x):
        if isinstance(x,list):
            for v in x: yield from walk(v)
        elif isinstance(x,dict):
            yield x
            if '@graph' in x: yield from walk(x['@graph'])
    nodes=[]
    for tag in soup.select('script[type="application/ld+json"]'):
        try: nodes.extend(walk(json.loads(tag.get_text())))
        except (ValueError,TypeError): pass
    node=next((n for n in nodes if any(t in ('NewsArticle','Article','ReportageNewsArticle') for t in ([n.get('@type')] if isinstance(n.get('@type'),str) else n.get('@type',[])))),{})
    title=node.get('headline') or meta('og:title')
    date=node.get('datePublished') or meta('article:published_time')
    category=node.get('articleSection') or meta('article:section')
    if isinstance(category,list): category=category[-1] if category else None
    body=body_override if body_override is not None else node.get('articleBody')
    if body_override is None and not body:
        root=soup.select_one(selector) or soup.select_one('article')
        if root:
            for bad in root.select('script,style,aside,nav,figure,footer'): bad.decompose()
            body='\n'.join(p.get_text(' ',strip=True) for p in root.select('p'))
    if not date: raise ValueError('missing publication timestamp')
    dt=datetime.fromisoformat(date.replace('Z','+00:00'))
    if dt.tzinfo is None: dt=dt.replace(tzinfo=ZoneInfo('Asia/Jakarta'))
    return Article(title=title,main_text=body,published_at=dt,raw_category=category)
