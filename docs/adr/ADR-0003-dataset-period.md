## Decision

The initial final project corpus will use the following article-publication window:

- Start: 2026-01-01 (inclusive)
- End: 2026-12-11 (inclusive)

## Sources and volume target

Planned sources, subject to access and extraction feasibility:

- ANTARA News
- CNN Indonesia
- IDX Channel (Market News and Technology)
- Media Indonesia (planned: politics and international news)

The six proposed canonical classes are defined in `docs/taxonomy/taxonomy_spec.md`. Distribution targets are provisional until the source pilot establishes what is feasible.

## Separation from production ingestion

Daily incremental ingestion for the future web application is a separate production dataset/workflow. Articles published after `2026-12-11` must not be appended to this frozen final project snapshot. Production ingestion can use a separate table, schema, or dataset version and may apply a later publication window.
