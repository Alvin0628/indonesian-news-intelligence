# Publisher profiles — unverified hypotheses

All profiles use JSON-LD NewsArticle/Article first, OpenGraph metadata second, source-specific body selector then article paragraphs. No selector or archive has been live verified. Seeds are intentionally empty; no scraping until permission and source audit.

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
| idxchannel | idxchannel.com | `/[^/]+/[^/]+` | `.detail-content` |
| investor | investor.id | `/[^/]+/\d+/` | `.article-content` |
| katadata | katadata.co.id | `/[^/]+/[^/]+/` | `.article-content` |
| tempo | tempo.co | `/[^/]+/[^/]+` | `.detail-in` |
| media_indonesia | mediaindonesia.com | `/[^/]+/\d+/` | `.article-content` |
| tek_id | tek.id | `/[^/]+/[^/]+` | `.article-content` |
| dailysocial | dailysocial.id | `/post/` | `.post-content` |

For each source: check terms and robots, identify permitted archive/index URLs, inspect actual article HTML and publication timestamp, test multi-page content and paywalls, verify category mapping, save permitted fixtures, revise profile. Do not bypass access controls. Broad patterns for IDX, Katadata, Tempo, Tek.id require particular refinement. DailySocial archive activity must be checked.
