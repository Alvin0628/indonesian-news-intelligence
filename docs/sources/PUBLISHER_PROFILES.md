# Publisher profiles

All profiles use JSON-LD NewsArticle/Article first, OpenGraph metadata second, source-specific body selector then article paragraphs. ANTARA and CNN have executed historical collection. IDX historical acquisition and audit are operator-confirmed. Media Indonesia has an offline-validated offset adapter; live acquisition and audit are pending. Other adapters remain unverified stubs; no scraping until permission and source audit.

| Publisher | Host | Candidate URL regex | Candidate body selector |
|---|---|---|---|
| antara | antaranews.com | `/berita/\d+/` | `.post-content, .article-content` |
| detik | detik.com | `/d-\d+` | `.detail__body-text` |
| cnn_indonesia | cnnindonesia.com | `/\d{14}-\d+-\d+/` | `.detail-text` |
| kompas | kompas.com | `/read/\d{4}/` | `.read__content` |
| liputan6 | liputan6.com | `/read/\d+` | `.article-content-body` |
| cnbc_indonesia | cnbcindonesia.com | `/\d{14}-\d+-\d+/` | `.detail-text` |
| kontan | kontan.co.id | `/news/` | `.tmpt-desk-kon` |
| bisnis | bisnis.com | `/read/\d{8}/` | `.detailsContent` |
| idxchannel | idxchannel.com | `^/(market-news|technology)/<slug>$` | `.detail--article .article--content #detail .content .text-body--` |
| investor | investor.id | `/[^/]+/\d+/` | `.article-content` |
| katadata | katadata.co.id | `/[^/]+/[^/]+/` | `.article-content` |
| tempo | tempo.co | `/[^/]+/[^/]+` | `.detail-in` |
| media_indonesia | mediaindonesia.com | `^/(politik-dan-hukum|internasional)/<id>/<slug>$` | `section.detail div.article` |
| tek_id | tek.id | `/[^/]+/[^/]+` | `.article-content` |
| dailysocial | dailysocial.id | `/post/` | `.post-content` |

For each source: check terms and robots, identify permitted archive/index URLs, inspect actual article HTML and publication timestamp, test multi-page content and paywalls, verify category mapping, save permitted fixtures, revise profile. Do not bypass access controls. Broad patterns for Katadata, Tempo, Tek.id require particular refinement. IDX uses daily index date filters and explicitly linked Load More requests; see [report](../idx_scrapping.md). Media Indonesia follows offset NEXT links from 0 to 2000 inclusive; see [guide](../MEDIA_INGESTION.md). DailySocial archive activity must be checked.
