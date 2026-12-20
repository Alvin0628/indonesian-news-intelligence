# Data Ingestion Pipeline

I use a modular ingestion pipeline to collect Indonesian news articles from four publishers: ANTARA, CNN Indonesia, IDX Channel, and Media Indonesia. I separate raw data, structured articles, and research datasets using a Bronze, Silver, and Gold architecture.

I use January 1–December 11, 2026 (inclusive, Asia/Jakarta) as the historical research period. I retain six canonical classes: Politics, International News, Finance, Business, Technology, and Market News.

## Pipeline architecture

```mermaid
flowchart TD
    A[CLI / GitHub Actions] --> B[Acquisition controller]
    B --> C[Publisher-specific discovery]
    C --> D[Neon: URL registry and discovery provenance]
    D -->|Pending or retryable| E{Raw HTML already stored?}
    D -->|Already parsed| S[Skip]
    E -->|No| F[HTTP article fetch]
    F --> G[Bronze: R2 compressed HTML]
    G --> H[Record raw object reference in Neon]
    E -->|Yes| I[Retrieve and verify R2 object]
    H --> J[Publisher-specific article parsing]
    I --> J
    J --> K[Publication date filter and content hash]
    K --> L[Silver: Neon articles and candidate labels]
    L --> M[Separate corpus quality control and export]
    M --> N[Gold: Parquet and manifest in R2]
```

I start the pipeline through `cli.py`, which loads the configuration and invokes `acquisition.run()`. The controller selects the publisher adapter and its discovery strategy, validates article URLs, and persists each discovery observation in PostgreSQL before continuing.

I separate historical discovery from recovery. Discovery registers URLs and records their channel, listing page, and run provenance. Recovery processes pending or retryable URLs, skips already parsed records, and reuses previously stored raw HTML where available. I use `Fetcher.get()` for permitted HTTP requests, with robots.txt checks, request delays, and bounded retries.

## Historical acquisition by publisher

| Publisher       | Discovery strategy             | Configured historical scope                                                 | Candidate label policy |
| --------------- | ------------------------------ | --------------------------------------------------------------------------- | ---------------------- |
| ANTARA          | Numbered category listings     | Up to 100 pages per channel                                                 | `antara-channel-v1`    |
| CNN Indonesia   | Numbered index listings        | Up to 200 pages per channel                                                 | `cnn-channel-v1`       |
| IDX Channel     | Date-based index and Load More | Daily index across the research period; up to 100 requests per date/channel | `idx-channel-v2`       |
| Media Indonesia | Offset pagination              | Base URL through offset 2,000 (101 logical pages per channel)               | `media-channel-v1`     |

### ANTARA

I use numbered category listings, such as `/politik` followed by `/politik/2`, with a maximum of 100 pages per channel. I collect Politik, Dunia, Finansial, Bursa, Bisnis, and Tekno and use their observed listing channels as candidate-label evidence. Finansial and Bursa retain their original Finance mapping pending the global Market News consistency review.

I implemented the `antara-0.2` parser to separate editorial text from publisher boilerplate, related news, bylines, and datelines. The page cap limits discoverable historical coverage, so some channels do not reach the beginning of the research period.

See [ANTARA scraping report](docs/antara_scrapping.md).

### CNN Indonesia

I use category-specific index pages, such as `/politik/indeks/4?page=2`, with a maximum of 200 pages per channel. I collect Politik, Internasional, Keuangan, Bisnis, and Teknologi. I validate the listing structure and active page before registering URLs.

I implemented the `cnn-0.2` parser to extract editorial content. Articles without an editorial body, including unsupported video-only and photo-only content, are retained in the URL audit trail rather than included as valid textual articles. I rely on discovery provenance for candidate labels when raw category metadata is unavailable.

See [CNN Indonesia scraping report](docs/cnn_scrapping.md).

### IDX Channel

I use the public date-based index for Market News (`idkanal=1`) and Technology (`idkanal=89397`). Unlike numbered archives, this strategy visits each date in the research period and follows the actual Load More URLs emitted by the publisher.

I validate the date and channel, recheck empty listings, and persist each valid observation. I implemented the `idx-1.0` parser and introduced Market News (`market_news`) as a separate canonical class under taxonomy version `0.2.0`.

See [IDX Channel scraping report](docs/idx_scrapping.md).

### Media Indonesia

I use the Politics and Law (`politik-dan-hukum`) and International (`internasional`) listings. I follow verified NEXT links in increments of 20, beginning with the base URL and ending at a maximum offset of 2,000. This corresponds to 101 logical pages per channel.

I corrected the pagination validator to accommodate the publisher's PREV link pointing to the channel root while retaining strict forward-offset validation. I implemented the `media-1.0` article parser and map observed channels to Politics and International News.

See [Media Indonesia scraping report](docs/media_scrapping.md).

## Bronze — Raw data

I store original article HTML in the private `newsintel-raw` Cloudflare R2 bucket. `Store.save()` calculates a SHA-256 checksum, compresses the HTML using gzip, and uploads it under `<publisher>/<sha256>.html.gz`. The `raw_documents` table stores the object key and checksum.

On the first attempt, the parser uses the HTML already in memory. If a raw object reference exists during recovery, `Store.read()` retrieves and verifies the stored HTML instead of downloading the article again.

## Silver — Structured data

I use publisher-specific `parse_article()` functions and the shared `parser.parse()` function to extract titles, editorial bodies, publication timestamps, and original categories from JSON-LD, metadata, and HTML selectors.

The acquisition controller filters publication dates, computes a normalized content hash, and stores structured articles in Neon PostgreSQL. I retain the original category separately from the candidate label and use discovery provenance with `pipelines/labeling.py` to assign weak labels.

I review stratified samples to evaluate mapping quality. Sample agreement does not automatically convert the full population to human-verified ground truth. Conflicting or unmapped candidates require further review.

## Gold — Research dataset

I use `corpus_builder.export()` separately from ingestion. The current draft implementation selects eligible human-verified articles within the research period, removes exact duplicates, and creates a preliminary dataset split.

It writes `articles.parquet` and `manifest.json` locally under `data/processed/<version>/` and uploads them to the private `newsintel-datasets` R2 bucket.

I have not frozen the Gold dataset. Global label consistency, near-duplicate grouping, leakage prevention, class distribution assessment, and final evaluation dataset construction remain necessary.

## Main files

| File (under `src/newsintel/`)  | Responsibility                                              |
| ------------------------------ | ----------------------------------------------------------- |
| `cli.py`                       | Command entry point and date window                         |
| `pipelines/acquisition.py`     | Discovery, recovery, parsing, and storage coordination      |
| `ingestion/backfill.py`        | Numbered archive discovery for ANTARA and CNN Indonesia     |
| `ingestion/daily_archive.py`   | IDX date-based discovery and Load More validation           |
| `ingestion/offset_archive.py`  | Media Indonesia offset discovery, provenance, and resume    |
| `ingestion/discovery.py`       | URL filtering, normalization, and generic bounded discovery |
| `ingestion/http_client.py`     | HTTP requests, robots checks, and network retries           |
| `ingestion/sources/*.py`       | Publisher-specific listing and article adapters             |
| `ingestion/parser.py`          | Shared article extraction and validation                    |
| `ingestion/recon.py`           | Offline listing and article sample inspection               |
| `storage/database.py`          | SQLAlchemy engine and upsert operations                     |
| `storage/models.py`            | Database table definitions                                  |
| `storage/object_store.py`      | R2 upload, retrieval, gzip, and checksum                    |
| `config/labels/label_map.yaml` | Canonical taxonomy and source mapping                       |
| `pipelines/labeling.py`        | Provenance-based candidate labelling                        |
| `pipelines/quality.py`         | Data quality audit, reparse, and label review               |
| `pipelines/corpus_builder.py`  | Draft research corpus export                                |

I configure publisher approval, channel mappings, discovery strategies, pagination limits, and request delays in `configs/ingestion.yaml`.

## Publisher validation and operational workflow

Before enabling a publisher, I verify permitted access and research use, inspect actual listing and article HTML, and validate the adapter with offline samples and unit tests. I then run a bounded live discovery, followed by historical discovery, recovery, data quality checks, and label review.

```cmd
uv run newsintel ingest --source antara --mode incremental --limit 5
```

This is an example of a bounded incremental pilot, not a full historical run. The article limit specifies processing attempts rather than accepted article counts. I monitor URL statuses, raw object references, structural integrity, publication coverage, and label distribution throughout acquisition.

## Current status

I have completed historical discovery, recovery, automatic labelling, and preliminary label reviews for all four publishers. I preserve the collected records and current class distribution rather than balancing or deleting articles during acquisition.

I will proceed with global corpus validation and Gold dataset preparation before modelling. Fully automated incremental scheduling and production orchestration remain future work; the current GitHub Actions workflow is manually triggered.
