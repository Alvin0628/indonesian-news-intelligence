# ANTARA Bursa — Mapping policy revision

I refine the ANTARA mapping without collecting articles again. I use the existing discovery provenance to change the Bursa channel candidate from Finance to Market News while retaining Finansial as Finance. The canonical taxonomy remains version 0.2.0; the ANTARA-specific policy advances from `antara-channel-v1` to `antara-channel-v2`.

| Channel | Previous candidate | Revised candidate |
| --- | --- | --- |
| bursa | finance | market_news |
| finansial | finance | finance |
| politik | politics | politics |
| bisnis | business | business |
| tekno | technology | technology |
| dunia | international_news | international_news |

I protect human-verified, excluded and already-verified records from automatic changes. A URL observed in both Bursa and Finansial is a label conflict under the new policy, rather than silently receiving one class. The revised policy affects only ANTARA; other publisher policies, articles, R2 objects, date windows, and discovery observations remain intact. I preserve the original acquisition report as historical v1 evidence.

## Apply the code patch (repository root, Windows CMD)

Extract the patch ZIP into the repository root, replacing its listed files. This patch was prepared directly from the supplied latest repository snapshot (a895e4b0c312b34a98b89e0e107c8ebb05e10890) and preserves the existing publisher approvals and unrelated configuration.

```cmd
git diff --stat
uv run pytest -q
```

Expected: 108 tests. I also removed the Media integration test's assumption that the live publisher must be disabled; the test uses its own temporary configuration and the live approval flags are unchanged. The supplied regression test verifies the preview, apply, conflict handling, protected labels, publisher isolation, article/raw preservation, and repeated apply. The code patch does not contact Neon or R2.

## Baseline and preview

In Neon SQL Editor, inspect currently stored labels and distinct channel membership. Export the results if you want a before/after record.

```sql
SELECT
    l.status,
    l.candidate_label,
    l.label_policy_version,
    COUNT(DISTINCT a.url) AS articles
FROM articles a
JOIN article_discoveries d
    ON d.article_url = a.url AND d.source = a.source
LEFT JOIN article_labels l ON l.url = a.url
WHERE a.source = 'antara' AND d.channel = 'bursa'
GROUP BY l.status, l.candidate_label, l.label_policy_version
ORDER BY articles DESC;
```

```cmd
uv run newsintel label --source antara
```

Check `applied: false`, `policy_version: antara-channel-v2`, the proposed `candidate_counts`, and any `label_conflict`, `review_required`, or `protected` counts. The number of moved candidates can differ from 1,573 because of protected labels or multiple observed channels. Do not apply if the preview is surprising; investigate first.

## Apply and verify

Once satisfied with the preview, run:

```cmd
uv run newsintel label --source antara --apply
uv run newsintel audit --source antara
```

This recalculates ANTARA candidate labels and versions using the existing article and discovery tables only. It does not require ingestion, recovery, database migration, or R2 storage calls.

```sql
SELECT
    d.channel,
    l.candidate_label,
    l.status,
    l.label_policy_version,
    COUNT(DISTINCT a.url) AS articles
FROM articles a
JOIN article_discoveries d
    ON d.article_url = a.url AND d.source = a.source
LEFT JOIN article_labels l ON l.url = a.url
WHERE a.source = 'antara'
GROUP BY d.channel, l.candidate_label, l.status, l.label_policy_version
ORDER BY d.channel, l.candidate_label;
```

Review mixed-channel and protected records individually if present. Do not force them to take the new candidate label.

## Review the revised semantic boundary

I generate a new blind sample because the original Bursa agreement tested the previous Finance mapping. I distinguish market trading, securities, exchange indices and market prices from banking, financial services and monetary policy, applying the dominant-focus rule.

```cmd
uv run newsintel label-sample --source antara --per-label 50 --seed 42 --output artifacts/antara_review_v2.csv
```

The existing sampler stratifies by candidate and observed channel; the output contains other ANTARA classes as well. Fill `human_label` independently (all six canonical labels, ambiguous, or excluded); do not inspect the separate key during the review.

```cmd
uv run newsintel label-score --source antara --input artifacts/antara_review_v2.csv
```

I examine the new Market News and Finance sample agreement in particular. The sample does not automatically promote the corpus to human-verified status.

## Final distribution

```sql
SELECT
    l.candidate_label AS label,
    COUNT(*) FILTER (WHERE a.source = 'antara') AS antara,
    COUNT(*) FILTER (WHERE a.source = 'cnn_indonesia') AS cnn,
    COUNT(*) FILTER (WHERE a.source = 'idxchannel') AS idx,
    COUNT(*) FILTER (WHERE a.source = 'media_indonesia') AS media,
    COUNT(*) AS total
FROM articles a
JOIN article_labels l ON l.url = a.url
WHERE l.status = 'mapping_candidate'
GROUP BY l.candidate_label
ORDER BY total DESC;
```

If all 1,573 previously reported Bursa Finance candidates move successfully, the projected Market News count is 11,459 and Finance count is 3,534. I use the actual post-apply audit results rather than treating those projections as measured counts.

## Git

After successful review, update the ANTARA report with the actual v2 counts and agreement. Do not commit local data or review CSVs.

```cmd
git add configs/ingestion.yaml src/newsintel/pipelines/labeling.py tests/unit/test_antara_template.py tests/unit/test_market_news_taxonomy.py tests/unit/test_antara_bursa_remap.py tests/unit/test_media_template.py
git add README.md INGESTION_README.md docs/antara_scrapping.md docs/taxonomy/taxonomy_spec.md docs/ANTARA_BURSA_REMAP.md
git diff --cached --stat
git commit -m "feat: remap ANTARA Bursa to market news"
git push origin feat/data-ingestion
```

I keep the earlier ANTARA tag as historical evidence and do not freeze historical acquisition until the fifth publisher decision and ingestion are complete.
