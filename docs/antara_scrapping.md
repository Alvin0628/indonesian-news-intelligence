# ANTARA Scraping Report

## 1. Overview

At this stage, I used ANTARA as the first publisher for the News Intelligence project. The goal was not only to collect news articles, but also to build a reusable pipeline for subsequent publishers.

I started with 1,218 articles, then developed scoped discovery, an article parser, discovery provenance, recovery, and automatic labelling. Raw HTML is stored in Cloudflare R2, while parsed articles and metadata are stored in Neon PostgreSQL.

## 2. Acquisition Result

The target article period was January 1–December 11, 2026, with an initial discovery limit of 100 pages per channel. The final results are as follows:

| URL Status                |     Total |
| ------------------------- | --------: |
| Parsed                    |     9,504 |
| Out of window             |       405 |
| Failed (validation error) |         4 |
| Pending                   |         0 |
| **Total URL registry**    | **9,913** |

I did not force the four failed URLs to be reprocessed. All 405 URLs outside the research period came from the Bursa channel. Every record remains useful as an audit trail.

## 3. Label Distribution

I used the article's source channel as evidence to determine the candidate label, rather than relying solely on the category found in the article metadata.

| Canonical Label              | ANTARA Channel                    |  Articles |
| ---------------------------- | --------------------------------- | --------: |
| Politics                     | Politik                           |     1,247 |
| Technology                   | Tekno                             |     1,463 |
| Finance                      | Bursa (1,573) + Finansial (1,849) |     3,422 |
| Business                     | Bisnis                            |     1,890 |
| International News           | Dunia                             |     1,398 |
| **Total mapping candidates** |                                   | **9,420** |
| Review required              |                                   |        84 |
| **Total articles**           |                                   | **9,504** |

Automatic labelling covered 99.12% of the articles, with no reported label conflicts. To check its quality, I conducted a blind review of 180 samples (30 per channel-and-label combination, seed 42). All 180 samples matched their candidate labels, including the 60 Finance samples.

The sample agreement rate was 100%. This does not mean all 9,420 labels are guaranteed to be correct or have `human_verified` status. I still treat the automatic labels as weak labels audited through sampling.

## 4. Data Quality and Challenges

- **Parser:** I improved body extraction so that boilerplate elements—such as related news, copyright notices, reporters (_pewarta_), and editors—are not included in the main text. Older articles were reprocessed from raw HTML in R2.
- **Duplicates:** There are 9,504 unique URLs and 9,503 unique content hashes, with no missing hashes. The single excess exact duplicate record shares the same label. I did not delete it from Neon; deduplication will be handled when building the Gold dataset.
- **Temporal coverage:** Daily article volume varies across channels. Bursa spans January–December, Finansial and Tekno start in August, while Politik, Dunia, and Bisnis start in November. Therefore, 100 pages do not guarantee an equal one-year coverage. I will define the temporal split once the corpus from all publishers is available.
- **Reliability:** During discovery, I encountered HTTP 500 errors and 302 redirects, as well as DNS disruptions to Neon during recovery. Limited retries and manual resume helped continue the workflow without restarting the entire discovery. Database retries, automatic checkpointing, early date filtering, and progress indicators remain next improvements.

## Mapping revision — ANTARA channel v2

The acquisition and review figures above record the original channel mapping. I subsequently revised the Bursa channel candidate from Finance to Market News, keeping Finansial mapped to Finance under `antara-channel-v2`. I reuse stored discovery provenance without fetching any article again. The earlier Finance sample agreement cannot validate this new semantic boundary; I review samples under taxonomy 0.2.0 again. I preserve protected human-verified/excluded records and route conflicting multi-channel evidence to review. I will record measured v2 counts after applying the revised policy.
