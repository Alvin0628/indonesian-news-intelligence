"""Conservative HTTP access: fail closed on robots errors and access restrictions."""
import time
import logging
from urllib.robotparser import RobotFileParser
from urllib.parse import urlsplit
import httpx
from .discovery import allowed

class Fetcher:
    def __init__(self,host,delay=2,retries=2):
        self.host=host; self.delay=delay; self.rules={}; self.retries=retries
        self.client=httpx.Client(timeout=30,follow_redirects=False,headers={'User-Agent':'NewsIntelResearch/0.1'})

    def _request(self,url,delay):
        for attempt in range(self.retries+1):
            time.sleep(delay)
            try:
                with self.client.stream('GET',url) as r:
                    if r.status_code in (429,503):
                        # Stop rather than bypass publisher throttling.
                        r.raise_for_status()
                    r.raise_for_status()
                    chunks=[]; size=0
                    for chunk in r.iter_bytes():
                        size+=len(chunk)
                        if size>5_000_000: raise ValueError('response too large')
                        chunks.append(chunk)
                    return b''.join(chunks)
            except httpx.HTTPStatusError as exc:
                # Retry only a bounded set of transient server errors. Never
                # follow redirects or retry access restrictions/throttling.
                response=exc.response
                if (response.status_code not in (500,502,504) or
                        response.headers.get('Retry-After') is not None or
                        attempt==self.retries):
                    raise
                backoff=4 * 2**attempt
                logging.warning('HTTP %s for %s; retry %s/%s after at least %ss',
                                response.status_code,url,attempt+1,self.retries,backoff)
                time.sleep(backoff)
            except (httpx.TimeoutException,httpx.NetworkError):
                if attempt==self.retries: raise
                time.sleep(2**attempt)

    def get(self,url):
        if not allowed(url,self.host): raise ValueError('outside approved host')
        p=urlsplit(url); origin=f'{p.scheme}://{p.netloc}'
        if origin not in self.rules:
            body=self._request(origin+'/robots.txt',self.delay)
            rp=RobotFileParser();rp.parse(body.decode('utf-8',errors='replace').splitlines());self.rules[origin]=rp
        rp=self.rules[origin]
        if not rp.can_fetch('NewsIntelResearch',url): raise PermissionError('robots denied')
        rate=rp.request_rate('NewsIntelResearch') or rp.request_rate('*')
        delay=max(self.delay,rp.crawl_delay('NewsIntelResearch') or 0,rate.seconds/rate.requests if rate and rate.requests else 0)
        return self._request(url,delay)

    def close(self): self.client.close()
