"""Explicit, operator-verified archive seeds; no guessed publisher endpoints."""
from datetime import timedelta
from urllib.parse import urlsplit
from .discovery import allowed


def archive_seeds(profile, adapter, start, end):
    """Expand a verified daily archive template or use explicit historical seeds."""
    template = profile.get('archive_template')
    if template:
        if '{date}' not in template:
            raise ValueError('archive_template must contain {date}')
        day = start.date()
        seeds = []
        while day < end.date():
            seeds.append(template.replace('{date}', day.isoformat()))
            day += timedelta(days=1)
    else:
        seeds = profile.get('historical_seeds', [])
    if not seeds or any(not allowed(u, adapter.HOST) for u in seeds):
        raise ValueError('verified historical seeds or archive template required')
    return seeds


def numbered_collect(fetch, adapter, channels, max_pages, on_page, start_page=1):
    """Bound per channel; stop on empty or repeated article sets, never bypass errors."""
    from .discovery import discover
    if not 1 <= start_page <= max_pages <= getattr(adapter, 'MAX_NUMBERED_PAGES', 100):
        raise ValueError('invalid page bounds')
    if not channels: raise ValueError('configure at least one verified channel')
    articles=set(); pages=0; reports=[]
    for channel in channels:
        template=channel['url_template']
        if template.count('{page}') != 1: raise ValueError('expected one {page}')
        seen=set(); reason='page_cap'; count=0; unique=set()
        for page in range(start_page,max_pages+1):
            url=channel.get('first_url', template.replace('{page}',str(page))) if page == 1 else template.replace('{page}',str(page))
            if not allowed(url,adapter.HOST): raise ValueError('listing outside publisher')
            html=fetch.get(url); pages+=1; count+=1
            if channel.get('first_url') and hasattr(adapter, 'validate_listing'):
                adapter.validate_listing(html, url, page)
            urls=discover(html,url,adapter)
            signature=tuple(urls)
            if not urls:
                # Verified listing can contain only multimedia; continue to the next page.
                if channel.get('first_url') and hasattr(adapter,'validate_listing'): continue
                reason='empty_page'; break
            if signature in seen: reason='repeated_page'; break
            seen.add(signature); on_page(urls, channel['name'], url, page); unique.update(urls); articles.update(urls)
        reports.append(dict(channel=channel['name'],pages=count,unique_urls=len(unique),stop_reason=reason))
    return sorted(articles),pages,True,reports
