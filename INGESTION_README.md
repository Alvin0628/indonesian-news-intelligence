# Data Ingestion Pipeline

I use a modular ingestion pipeline to collect Indonesian news articles from multiple publishers. I separate raw data, structured articles, and research datasets using a Bronze, Silver, and Gold architecture.

## How the pipeline works

```mermaid
flowchart TD
    A[CLI / GitHub Actions] --> B[Acquisition controller]
    B --> C[Publisher listing discovery]
    C --> D[PostgreSQL URL registry]
    D --> E[HTTP article fetch]
    E --> F[Bronze: R2 compressed HTML]
    F --> G[Record object reference in PostgreSQL]
    G --> H[Parse HTML held in memory]
    H --> I[Date filter and category mapping]
    I --> J[Silver: PostgreSQL articles and labels]
    J --> K[Separate corpus export and quality checks]
    K --> L[Gold: Parquet and manifest in R2]
```

I start the pipeline through `cli.py`, which loads the configuration and calls `acquisition.run()`. The controller loads the selected publisher adapter and selects the configured discovery strategy: generic `discovery.collect()`, `backfill.numbered_collect()` for ANTARA/CNN, or `daily_archive.daily_collect()` for IDX Channel. Discovery follows explicit next-page links, filters URLs by publisher domain and article pattern, and removes repeated URLs.

Before downloading an article, I check the URL registry in PostgreSQL. Already parsed articles are skipped. New or failed articles are processed using `Fetcher.get()`, which checks robots.txt and applies request delays and bounded network retries.

## Bronze — Raw data

I store original article HTML in the private `newsintel-raw` R2 bucket. `Store.save()` calculates a SHA-256 checksum, compresses the HTML using gzip, and uploads it under `<publisher>/<sha256>.html.gz`. The `raw_documents` table stores the object key and checksum. On the first run, parsing uses the HTML already in memory. If a raw object reference exists during a retry, `Store.read()` retrieves and verifies the stored HTML instead of fetching the article again.

## Silver — Structured data

I use the publisher adapter's `parse_article()` function to call the shared `parser.parse()` function. The parser extracts the title, article body, publication date and original category using JSON-LD, metadata and HTML selectors. The acquisition controller filters publication dates, calculates a normalized content hash and delegates provenance-based candidate labeling to `pipelines/labeling.py` for ANTARA, CNN Indonesia and IDX Channel. It then writes the structured article and label record to Neon PostgreSQL. Unmapped categories require review.

## Gold — Research dataset

I use `corpus_builder.export()` separately from ingestion to select human-verified articles within the research period, remove exact duplicates and create a draft dataset split. It writes `articles.parquet` and `manifest.json` locally under `data/processed/<version>/`, then uploads them to `newsintel-datasets`. The current export is a draft: near-duplicate grouping and final leakage checks are still required.

## Main files

| File (under `src/newsintel/`) | Responsibility |
|---|---|
| `cli.py` | Command entry point and date window |
| `pipelines/acquisition.py` | Coordinates discovery, fetching, parsing and storage |
| `ingestion/daily_archive.py` | Date-by-date IDX discovery and verified Load More pagination |
| `ingestion/discovery.py` | URL filtering, normalization and bounded pagination |
| `ingestion/http_client.py` | HTTP requests, robots checks and network retries |
| `ingestion/sources/*.py` | Publisher-specific URL patterns and body selectors |
| `ingestion/parser.py` | Shared article extraction and validation |
| `ingestion/recon.py` | Offline listing and article sample inspection |
| `storage/database.py` | SQLAlchemy engine and upsert operations |
| `storage/models.py` | Database table definitions |
| `storage/object_store.py` | R2 upload, retrieval, gzip and checksum |
| `pipelines/corpus_builder.py` | Draft research corpus export |

## First live pilot

I first verify publisher permissions, including storage and research use, and inspect actual listing and article HTML. I keep publishers disabled until these checks pass. I run `inspect-sample` using permitted local HTML samples, compare extracted fields with the original article, and configure verified seeds in `configs/ingestion.yaml`. Only then do I run a small ingestion pilot:

```cmd
uv run newsintel ingest --source antara --mode incremental --limit 5
```

The limit is article processing attempts, not guaranteed accepted articles. I check R2 objects, PostgreSQL records, publication dates and extracted content, then repeat the run to check duplicate handling. I do not treat the current bounded listing discovery as complete historical coverage. Daily automation, publisher-specific archive validation, near-duplicate detection and final dataset quality checks remain pending.

## IDX Channel historical discovery

I use the public daily index for Market News (idkanal 1) and Technology (idkanal 89397). I follow the next link provided by each response, check the date and channel, and persist each valid observation before downloading articles. The canonical mappings are market_news and technology respectively (taxonomy 0.2.0, IDX mapping policy idx-channel-v2); they remain mapping candidates until human review. See [IDX Channel runbook](docs/IDX_INGESTION.md).
