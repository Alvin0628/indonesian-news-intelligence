# Indonesian News Intelligence

## Project overview

I am developing Indonesian News Intelligence, an end-to-end NLP project that combines data engineering, news classification, topic modelling, and topic-aware summarization. My objective is to build a reproducible research workflow that can later support a production news intelligence platform.

I organize this project into independent technical domains, starting with data engineering as the foundation for subsequent modelling, experimentation, and evaluation.

## 1. Data Engineering

I designed a modular Python ingestion pipeline to collect, process, and store Indonesian news articles. I use an adapted Bronze–Silver–Gold medallion architecture to separate raw data, structured articles, and validated research datasets.

### 1.1 Data sources

I selected four publishers for my historical research corpus, while retaining other adapter stubs for future expansion. I keep six canonical classes: **Finance, Market News, Business, Politics, Technology, and International News**.

| Publisher       | Current target channels                             | Status                                                                |
| --------------- | --------------------------------------------------- | --------------------------------------------------------------------- |
| ANTARA          | Politik, Tekno, Finansial, Bursa, Bisnis, Dunia     | Historical ingestion and label review completed                       |
| CNN Indonesia   | Politik, Internasional, Keuangan, Bisnis, Teknologi | Historical ingestion and label review completed                       |
| IDX Channel     | Market News, Technology                             | Historical acquisition and label audit completed (operator confirmed) |
| Media Indonesia | Politik dan Hukum, Internasional                    | Adapter and offline tests completed; live acquisition pending         |

My historical research period is January 1–December 11, 2026 (Asia/Jakarta), inclusive. I collect as many eligible articles as feasible, with a minimum requirement of 5,000 valid unique records after quality control.

All publishers are subject to access, usage permission, and parser validation before activation.

### 1.2 Pipeline architecture

```mermaid
flowchart TD
    A[Local CLI or GitHub Actions] --> B[Python ingestion controller]
    B --> C[Publisher adapters and URL discovery]
    C --> D[PostgreSQL URL registry]
    D -->|New or retryable URL| E[HTTPX article fetcher]
    D -->|Already processed| K[Skip]
    E --> F[(Bronze: Cloudflare R2 raw HTML)]
    F --> G[Article parsing and schema validation]
    G --> H[Category mapping]
    H --> I[(Silver: PostgreSQL structured articles)]
    I --> J[Quality checks, label review and deduplication]
    J --> L[(Gold: Cloudflare R2 Parquet snapshot)]
```

I use Python as the execution engine connecting publishers, PostgreSQL, and Cloudflare R2. PostgreSQL maintains structured records and ingestion state, while R2 stores files. GitHub Actions provides a cloud execution environment without requiring my local computer to remain online.

### 1.3 Data acquisition

I use a shared ingestion engine with 15 publisher-specific adapters. Each adapter defines its own URL patterns and HTML body selectors, while common fetching and parsing logic remains reusable.

The acquisition process follows these steps:

1. Discover article URLs from configured publisher pages.
2. Check the PostgreSQL URL registry to identify new or unfinished articles.
3. Fetch permitted article pages using HTTPX, with robots checks and request delays.
4. Compress the raw HTML, calculate its SHA-256 checksum, and upload it to R2.
5. Parse the article and store the structured result in PostgreSQL.

I extract article fields using JSON-LD, HTML metadata, and publisher-specific CSS selectors. Validated adapters require their editorial body selector rather than accepting unrelated fallback content. Pydantic validates the extracted fields before persistence.

I designed three ingestion modes:

| Mode                | Purpose                                                           |
| ------------------- | ----------------------------------------------------------------- |
| Historical backfill | Collect articles within a specified historical period.            |
| Incremental         | Discover new articles daily and skip successfully processed URLs. |
| Recovery            | Revisit a specified period or retry unfinished records.           |

My planned incremental schedule is once per day with a provisional 48-hour discovery lookback. If raw HTML already exists in R2, I can reuse it for parsing rather than downloading it again.

### 1.4 Medallion architecture

#### Bronze — Raw data

I store original article HTML in the private Cloudflare R2 bucket `newsintel-raw`, where content storage is permitted. Each document is compressed with gzip and identified by a SHA-256 checksum.

```text
newsintel-raw/
└── antara/
    └── <sha256>.html.gz
```

This layer preserves the original input for debugging, reproducibility, and parser reprocessing. PostgreSQL stores the corresponding object key and checksum.

#### Silver — Structured data

I transform raw HTML into a consistent article schema and store the results in PostgreSQL. This includes the article URL, publisher, title, main text, publication date, scraping timestamp, raw category, and parser version.

I map observed publisher channel membership to my six canonical classes using a YAML configuration and preserve listing provenance. IDX Market News proposes the separate market_news class; IDX Technology proposes technology. Market News focuses on traded assets, securities and market movements, whereas Finance focuses on institutions, services and monetary policy. Media Indonesia’s Politik dan Hukum and Internasional channels propose politics and international_news. ANTARA Bursa now proposes market_news under antara-channel-v2; Finansial remains finance. Other candidate mappings remain unchanged pending the cross-publisher semantic review. I keep the original category, candidate label, and human-verified label separate so that automatic mapping does not become unverified ground truth.

PostgreSQL also maintains the operational state of the ingestion pipeline:

| Table                 | Responsibility                                                |
| --------------------- | ------------------------------------------------------------- |
| `publishers`          | Publisher registry                                            |
| `url_registry`        | URL identity and processing status                            |
| `scrape_runs`         | Ingestion execution history                                   |
| `scrape_run_items`    | Individual URL attempts                                       |
| `raw_documents`       | R2 object references and checksums                            |
| `articles`            | Structured article content                                    |
| `article_labels`      | Candidate and verified labels                                 |
| `ingestion_coverage`  | Recorded discovery scope and status                           |
| `article_discoveries` | Observed channel, listing URL, page number, run and timestamp |

#### Gold — Research dataset

I construct a research dataset from eligible, human-verified Silver records. My intended quality gates include content validation, date filtering, exact and near-duplicate detection, label review, and leakage prevention.

I export the resulting corpus as a versioned Parquet snapshot to the private `newsintel-datasets` bucket.

```text
newsintel-datasets/
└── corpus_v1/
    ├── articles.parquet
    └── manifest.json
```

The manifest records dataset version, article count, checksum, and class and split distributions. I keep this research snapshot separate from the continuously updated operational database to ensure reproducible experiments.

### 1.5 Data engineering stack

| Technology                   | Role                                          |
| ---------------------------- | --------------------------------------------- |
| Python, uv                   | Pipeline execution and dependency management  |
| HTTPX                        | HTTP requests                                 |
| BeautifulSoup                | HTML and metadata extraction                  |
| Pydantic                     | Article schema validation                     |
| PostgreSQL                   | Structured data and persistent pipeline state |
| SQLAlchemy, psycopg, Alembic | Database access and schema migrations         |
| Cloudflare R2, boto3         | S3-compatible object storage                  |
| pandas, PyArrow              | Corpus construction and Parquet export        |
| GitHub Actions               | Cloud execution and planned daily scheduling  |
| pytest                       | Automated testing                             |

### 1.6 Data engineering repository structure

```text
news_intelligence/
├── .github/workflows/       # Ingestion workflow
├── configs/                 # Pipeline and publisher configuration
├── db/migrations/           # PostgreSQL schema migrations
├── src/newsintel/
│   ├── config/              # Settings and label mapping
│   ├── ingestion/           # Discovery, fetching and parsing
│   │   └── sources/         # 15 publisher adapters
│   ├── storage/             # PostgreSQL and R2 clients
│   ├── pipelines/           # Acquisition and corpus construction
│   ├── utils/               # Shared utilities
│   └── cli.py               # Pipeline entry point
├── lab/                     # Research workspace
├── data/                    # Local data workspace
├── experiments/             # Experiment configuration and results
├── tests/                   # Automated tests
└── docs/                    # Supporting documentation
```

### 1.7 Implementation status

I have finalized the ANTARA and CNN Indonesia ingestion workflows and added an IDX Channel adapter for date-based archive discovery. IDX follows the actual Load More links emitted by the publisher, stores each listing observation, and reuses my existing recovery, R2, PostgreSQL, and label review workflows.

- [ANTARA ingestion report](docs/antara_scrapping.md)
- [CNN Indonesia ingestion report](docs/cnn_scrapping.md)
- [IDX Channel ingestion report](docs/idx_scrapping.md)
- [Media Indonesia ingestion report](docs/media_scrapping.md)

I completed IDX historical acquisition and its operator-confirmed audit. I added Media Indonesia as the fourth publisher with offset pagination bounded at /2000 per channel (101 logical listing pages including the base URL), scoped discovery, and editorial body extraction. Its live acquisition and audit, near-duplicate detection, final cross-publisher label and leakage audits, and automated daily scheduling remain pending. The current GitHub Actions workflow supports manual execution only. The Gold dataset remains a draft until the final quality checks are complete.

<!--
Append future project domains here as implementation and evaluation progress.
Suggested top-level sections:
## 2. Data Preprocessing and Exploratory Data Analysis
## 3. News Classification
## 4. Topic Modelling
## 5. Topic-Aware Summarization
## 6. Model Evaluation and Comparative Results
## 7. Production System and Deployment
Keep each domain self-contained, with its methodology, architecture, experiments, results, and limitations as applicable.
-->
