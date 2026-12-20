"""Scoped, bounded offset discovery; durable provenance before advancing."""
from pathlib import Path


def offset_collect(fetch, adapter, channels, max_pages, on_page, start_page=1):
    if not 1 <= start_page <= max_pages <= adapter.MAX_OFFSET_PAGES:
        raise ValueError('invalid offset page bounds')
    if not channels:
        raise ValueError('configure at least one offset channel')
    articles = set()
    pages = 0
    truncated = False
    reports = []
    for channel in channels:
        name = channel['name']
        url = adapter.listing_url(name, start_page)
        seen = set()
        unique = set()
        reason = 'page_cap'
        count = 0
        for page in range(start_page, max_pages + 1):
            html = None
            try:
                html = fetch.get(url)
                urls, next_url = adapter.listing_page(html, url)
                signature = tuple(urls)
                if signature in seen:
                    raise ValueError('Media repeated listing page')
                seen.add(signature)
                on_page(urls, name, url, page)
            except Exception:
                if html is not None:
                    path = Path('data/raw') / f'media_discovery_error_{name}_page{page}.html'
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(html if isinstance(html, bytes) else html.encode('utf-8'))
                print(f'[Media discovery interrupted] {name}, page {page}: {url}', flush=True)
                raise
            pages += 1
            count += 1
            unique.update(urls)
            articles.update(urls)
            print(f'[Media discovery] {name}: page {page}/{max_pages}, offset {(page-1)*adapter.OFFSET_STEP}, {len(urls)} URLs, {len(unique)} unique so far', flush=True)
            if not next_url:
                reason = 'no_next'
                break
            if page == max_pages:
                truncated = True
                break
            url = next_url
        reports.append(dict(channel=name, pages=count, unique_urls=len(unique), stop_reason=reason,
                            first_page=start_page, last_page=start_page+count-1,
                            last_offset=(start_page+count-2)*adapter.OFFSET_STEP))
    return sorted(articles), pages, truncated, reports
