# Final Project Dataset Period and Snapshot Boundary

- Status: Accepted as the initial final project-corpus boundary
- Decision date: `2026-12-08`
- Scope: Phase I final project dataset only

## Context

Final project requires at least 5,000 Indonesian news records collected from publicly accessible online sources. The existing project plan specifies a 2026-only corpus and proposes ANTARA News, Detik.com, CNN Indonesia, and CNBC Indonesia as sources.

## Decision

The initial final project corpus will use the following article-publication window:

- Start: 2026-01-01 (inclusive)
- End: 2026-12-08 (inclusive)

## Sources and volume target

Planned sources, subject to access and extraction feasibility:

- ANTARA News
- Detik.com
- CNN Indonesia
- CNBC Indonesia

The official minimum is **5,000 valid, relevant records**. The project collection target remains **5,500–6,000 raw candidate articles** to provide a buffer for duplicates, invalid extraction, out-of-period articles, and exclusions. The final valid unique record count must be at least 5,000; raw scraped count is not sufficient evidence.

The five proposed canonical classes are defined in `docs/taxonomy/taxonomy_spec.md`. Distribution targets are provisional until the source pilot establishes what is feasible.

## Separation from production ingestion

Daily incremental ingestion for the future web application is a separate production dataset/workflow. Articles published after `2026-12-08` must not be appended to this frozen final project snapshot. Production ingestion can use a separate table, schema, or dataset version and may apply a later publication window.
