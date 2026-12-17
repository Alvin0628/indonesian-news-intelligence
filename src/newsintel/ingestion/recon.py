"""Offline publisher validation using user-provided, permitted HTML samples."""
import importlib
from pathlib import Path
from .discovery import discover, allowed


def inspect_sample(source, listing, listing_url, article):
    adapter=importlib.import_module('newsintel.ingestion.sources.'+source)
    if not allowed(listing_url,adapter.HOST): raise ValueError('listing URL outside publisher')
    urls=discover(Path(listing).read_bytes(),listing_url,adapter)
    parsed=adapter.parse_article(Path(article).read_bytes())
    return {'source':source,'discovered_count':len(urls),'sample_urls':urls[:10],
            'title':parsed.title,'published_at':parsed.published_at.isoformat(),
            'raw_category':parsed.raw_category,'body_length':len(parsed.main_text),
            'body_preview':parsed.main_text[:300]}
