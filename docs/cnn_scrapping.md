# CNN Indonesia Scraping Report

## 1. Overview

I used CNN Indonesia as the second publisher for the News Intelligence project, building upon the reusable ingestion pipeline developed during the ANTARA acquisition.

I adapted the publisher-specific discovery, pagination, article parser, and channel-based labelling while maintaining the existing infrastructure. Raw HTML is stored in Cloudflare R2, while parsed articles, metadata, and discovery provenance are stored in Neon PostgreSQL.

## 2. Acquisition Result

I maintained the research period of January 1–December 11, 2026, with a discovery limit of 200 pages per channel across five channels.

| URL Status                      |      Total |
| ------------------------------- | ---------: |
| Parsed                          |      8,325 |
| Out of window                   |        637 |
| Failed (editorial body missing) |      1,038 |
| Pending                         |          0 |
| **Total URL registry**          | **10,000** |

The acquisition yield was 83.25%, with no remaining pending URLs. I excluded articles outside the research period and retained all URL records for auditability.

Based on my inspection of failed article samples, I found video-only and photo-only content without editorial text. I decided not to force their recovery because such content does not meet the textual requirements of the project.

## 3. Label Distribution

I used discovery provenance to assign candidate labels rather than relying on the original article category metadata.

| Canonical Label              | CNN Channel   |  Articles |
| ---------------------------- | ------------- | --------: |
| Politics                     | Politik       |     1,821 |
| Technology                   | Teknologi     |     1,665 |
| Finance                      | Keuangan      |     1,685 |
| Business                     | Bisnis        |     1,817 |
| International News           | Internasional |     1,337 |
| **Total mapping candidates** |               | **8,325** |
| Review required              |               |         0 |
| **Total articles**           |               | **8,325** |

Automatic labelling achieved 100% coverage with no reported label conflicts. I conducted a stratified review of 150 samples (30 per class, seed 42), and all samples matched their candidate labels.

The sample agreement rate was 100%. However, I continue to treat these automatic labels as weak labels validated through sampling, rather than fully verified ground-truth labels.

## 4. Data Quality and Challenges

- **Parser:** I implemented the CNN-specific parser (`cnn-0.2`). The automated audit detected no missing titles, publication dates, article bodies, or targeted boilerplate elements. The average article body length was 2,661 characters.
- **Unsupported content:** A total of 1,038 URLs failed due to missing editorial bodies. Sample inspection identified video-only and photo-only content, although not every failed URL was individually verified.
- **Category metadata:** 7,536 articles (90.52%) had missing raw categories. I retained the original metadata without forcing category values, as discovery provenance provided sufficient evidence for candidate labelling.
- **Duplicates:** No excess exact duplicate records or missing content hashes were detected within the CNN corpus.
- **Temporal coverage:** Articles span January–December 2026, but approximately 88.52% were published between July and December. The pagination limit and varying publication frequencies contributed to uneven temporal coverage.
- **Reliability:** I encountered a temporary DNS connection failure to Neon during recovery. The persistent URL registry allowed me to resume the process without restarting discovery.

## 5. Next Steps

I have completed CNN Indonesia's acquisition, automatic labelling, structural quality audit, exact duplicate audit, and preliminary label quality validation.

Together with ANTARA, I have collected 17,829 article records across two publishers. I will preserve the existing data and use the reusable pipeline for subsequent publishers, starting with Detik.

Once all publishers are collected, I will perform global exact and near-duplicate detection, label consistency checks, leakage prevention, temporal splitting, and Gold dataset construction. For now, I am not performing manual class balancing or article deletion.
