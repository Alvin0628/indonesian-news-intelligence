import time
from urllib.robotparser import RobotFileParser
from urllib.parse import urlsplit
import httpx
from .discovery import allowed
class Fetcher:
    def __init__(self,host,delay=2):
        self.host=host; self.delay=delay; self.rules={}
        self.client=httpx.Client(timeout=30,follow_redirects=False,headers={'User-Agent':'NewsIntelResearch/0.1'})
    def get(self,url):
        if not allowed(url,self.host): raise ValueError('outside approved host')
        p=urlsplit(url); origin=f'{p.scheme}://{p.netloc}'
        if origin not in self.rules:
            r=self.client.get(origin+'/robots.txt'); r.raise_for_status()
            rp=RobotFileParser();rp.parse(r.text.splitlines());self.rules[origin]=rp
        rp=self.rules[origin]
        if not rp.can_fetch('NewsIntelResearch',url): raise PermissionError('robots denied')
        time.sleep(max(self.delay,rp.crawl_delay('NewsIntelResearch') or 0))
        r=self.client.get(url);r.raise_for_status()
        if len(r.content)>5_000_000: raise ValueError('response too large')
        return r.content
    def close(self): self.client.close()
