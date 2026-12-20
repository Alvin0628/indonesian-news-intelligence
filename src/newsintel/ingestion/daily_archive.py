"""Date-scoped, explicitly linked archive pagination; one checkpoint per page."""
from datetime import timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import sys


def _parse_listing(adapter, html, url, day, name, page):
    """Retain a local diagnostic copy on validation failure; never mask it."""
    try:
        return adapter.listing_page(html, url)
    except ValueError:
        try:
            path = Path('data/raw') / f'idx_discovery_error_{day}_{name}_page{page}.html'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(html.encode('utf-8') if isinstance(html, str) else html)
            print(f'[IDX debug saved] {path}', file=sys.stderr, flush=True)
        except OSError as error:
            print(f'[IDX debug save failed] {error}', file=sys.stderr, flush=True)
        raise


def daily_collect(fetch, adapter, channels, max_pages, on_page, start, end):
    if not 1 <= max_pages <= adapter.MAX_DAILY_PAGES:
        raise ValueError('invalid per-day page cap')
    if not channels or start >= end:
        raise ValueError('invalid daily archive window or channels')
    tz = ZoneInfo('Asia/Jakarta')
    first = start.astimezone(tz).date()
    last = (end.astimezone(tz) - timedelta(microseconds=1)).date()
    articles = set()
    pages = 0
    truncated = False
    reports = []
    day = first
    while day <= last:
        for channel in channels:
            name = channel['name']
            url = adapter.daily_url(day, name)
            visited = set()
            day_urls = set()
            count = 0
            empty_rechecks = 0
            reason = 'no_next'
            while url:
                if url in visited:
                    reason = 'repeated_next'
                    truncated = True
                    break
                if count >= max_pages:
                    reason = 'page_cap'
                    truncated = True
                    break
                try:
                    html = fetch.get(url)
                    page_urls, next_url = _parse_listing(adapter, html, url, day, name, count+1)
                    # An initial empty listing can be transient. Recheck once,
                    # through the same robots-aware, rate-limited Fetcher.
                    # Count the repeated request separately from logical pages.
                    if count == 0 and not page_urls and not next_url:
                        empty_rechecks += 1
                        print(f'[IDX empty recheck] {day} {name}: {url}',
                              file=sys.stderr, flush=True)
                        html = fetch.get(url)
                        page_urls, next_url = _parse_listing(adapter, html, url, day, name, count+1)
                except Exception:
                    print(f'[IDX discovery interrupted] {day} {name}, request {count+1}: {url}', file=sys.stderr, flush=True)
                    raise
                count += 1
                pages += 1
                visited.add(url)
                # Save valid observations before determining whether to stop.
                on_page(page_urls, name, url, count)
                fresh = set(page_urls) - day_urls
                day_urls.update(page_urls)
                articles.update(page_urls)
                if page_urls and not fresh:
                    reason = 'repeated_articles'
                    truncated = True
                    break
                url = next_url
                if not url and not day_urls:
                    reason = 'empty_day'
            report = dict(channel=name, date=day.isoformat(), pages=count,
                          unique_urls=len(day_urls), stop_reason=reason,
                          empty_rechecks=empty_rechecks)
            reports.append(report)
            print(f"[IDX discovery] {day} {name}: {count} pages, {len(day_urls)} URLs ({reason})",
                  file=sys.stderr, flush=True)
        day += timedelta(days=1)
    return sorted(articles), pages, truncated, reports
