# IDX Channel Scraping Report

## 1. Overview

I used IDX Channel as the third publisher for the News Intelligence project, extending the ingestion pipeline previously developed for ANTARA and CNN Indonesia.

Unlike the previous publishers, I used a date-based archive rather than a fixed number of listing pages. I adapted the discovery mechanism, Load More pagination, article parser, and channel-based labelling while retaining Cloudflare R2 for raw HTML and Neon PostgreSQL for parsed articles, metadata, and discovery provenance.

## 2. Acquisition Result

I maintained the research period of January 1–December 11, 2026, and performed daily discovery across two channels.

| IDX Channel | Channel ID | Dates checked | Listing pages | Discovered URLs |
| ----------- | ---------: | ------------: | ------------: | --------------: |
| Market News |          1 |           345 |         1,924 |           9,891 |
| Technology  |      89397 |           345 |           543 |             768 |
| **Total**   |            |       **690** |     **2,467** |      **10,659** |

The figures represent the sum of unique URLs reported for each channel and date, not the globally deduplicated registry or final parsed article count. All 690 channel-date combinations reached a reported stopping condition: 540 completed pagination and 150 were marked as empty after rechecking.

I completed the recovery stage after discovery. The final counts of parsed, failed, out-of-window, and pending URLs still need to be recorded from the database audit.

## 3. Label Distribution

I introduced Market News as the sixth canonical label instead of combining it with Finance. I used the discovery channel as evidence for automatic labelling under the updated `idx-channel-v2` policy.

| Canonical label             | IDX Channel |
| --------------------------- | ----------- |
| Market News (`market_news`) | Market News |
| Technology (`technology`)   | Technology  |

I distinguish Market News (capital markets, stocks, and trading) from Finance (banking, financial services, and monetary policy) and Business (company operations and commercial activities).

I generated a stratified review sample targeting 100 articles per label using seed 42. Until the review results are recorded, I continue to treat the automatic labels as weak labels rather than verified ground truth.

## 4. Data Quality and Challenges

- **Discovery:** I followed the actual Load More URLs emitted by IDX Channel rather than assuming fixed pagination offsets. I validated the date and channel before registering URLs.
- **Pagination:** I corrected the listing parser to support different headline structures in the initial page and AJAX responses. Empty listings are rechecked once, while unexpected HTML triggers a validation error.
- **Article parser:** I implemented `idx-1.0` to extract editorial text, title, publication date, and category while removing related news, advertisements, and publisher boilerplate. I retained the raw HTML for reprocessing and auditability.
- **Reliability:** I separated discovery from article recovery and retained URL status and provenance in Neon, allowing interrupted ingestion to resume without starting over. Character-decoding warnings observed during discovery require inspection during the final quality audit.
- **Class imbalance:** Market News accounted for approximately 92.8% of the discovered URLs. I retained the collected data rather than balancing classes during acquisition.
