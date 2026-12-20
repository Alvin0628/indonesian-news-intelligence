# Media Indonesia Scraping Report

## 1. Overview

I used Media Indonesia as the fourth and final publisher for the initial historical corpus of my News Intelligence project. I focused on Politics and International News to expand the representation of these two classes.

I adapted my existing ingestion pipeline to support offset-based pagination while retaining Cloudflare R2 for raw HTML and Neon PostgreSQL for structured articles, URL status, and discovery provenance.

## 2. Acquisition Result

I maintained the research period of January 1–December 11, 2026, inclusive (Asia/Jakarta). I followed the publisher's NEXT links from the base listing through a maximum offset of 2,000, using increments of 20.

| Media Indonesia Channel | Maximum listing pages | Nominal article positions | Pilot-discovered URLs |
| ----------------------- | --------------------: | ------------------------: | --------------------: |
| Politik dan Hukum       |                   101 |                     2,020 |                    40 |
| Internasional           |                   101 |                     2,020 |                    40 |
| **Total**               |               **202** |                 **4,040** |                **80** |

My initial discovery test returned 80 unique URLs across four listing pages without errors. I subsequently completed the historical discovery and recovery workflow for both channels.

The nominal article positions represent the configured acquisition cap, not the final number of valid unique articles. I retained URL status records for auditability and applied the research date window during article recovery.

## 3. Label Distribution

I assigned candidate labels using the observed discovery channel under the `media-channel-v1` policy.

| Canonical label                           | Media Indonesia channel |
| ----------------------------------------- | ----------------------- |
| Politics (`politics`)                     | Politik dan Hukum       |
| International News (`international_news`) | Internasional           |

I completed the human label sample review and confirmed agreement across the reviewed samples. I retain these automatic labels as weak labels rather than treating the entire population as human-verified ground truth. I did not introduce a new canonical class or change the existing publisher mappings.

I keep the current class distribution intact for now and defer balancing until the global corpus assessment.

## 4. Data Quality and Challenges

- **Discovery:** I restricted URL extraction to editorial headline links in the selected channel's listing and excluded advertisement cards and unrelated sidebar links.
- **Pagination:** During full discovery, I encountered an offset validation error on page 3 (`/40`). The publisher's PREV button pointed to the channel root rather than `/20`, while NEXT correctly pointed to `/60`. I updated the validation to accept the observed PREV behaviour while retaining strict NEXT and channel validation.
- **Article parser:** I implemented `media-1.0` to extract title, publication date, original category, and editorial text, excluding related-news blocks, advertisements, image captions, and editor metadata. Both original article samples were parsed successfully offline.
- **Reliability:** I resumed interrupted discovery from the affected logical page. The persistent URL registry and discovery provenance prevented duplicate URL registration and allowed recovery without repeating previously processed articles.
- **Validation:** I tested the corrected adapter against the actual failed HTML response and added a regression test. The offline test suite passed 105 tests after the pagination correction.
