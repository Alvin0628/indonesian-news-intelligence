# Labeling Guidelines

- Related specification: [`taxonomy_spec.md`](./taxonomy_spec.md)
- Version: `0.1.0`
- Status: Provisional — to be tested during the source/category pilot

## 1. Purpose

Apply the five-class taxonomy consistently to each article in the Indonesian news corpus. These instructions govern eligibility checks, candidate mapping, manual review, and label provenance.

## 2. Labeling procedure

For each eligible article:

1. Read the headline and lead paragraph.
2. Identify the main event, decision, entity, or development.
3. Read further into the body when the headline/lead does not settle the dominant subject.
4. Apply the definitions and overlap rules in `taxonomy_spec.md`.
5. Assign one canonical class only when the dominant subject is sufficiently clear.
6. Preserve the original publisher category in `raw_category`.
7. Record the source of the candidate/final label and the workflow status.
8. If two classes remain equally plausible, mark `review_required` and record both candidates plus a short reason.
9. If the article is out of scope, mark `excluded` and record an exclusion reason.

## 3. Publisher-category mapping

Publisher categories may be used to propose a candidate label, but they must first be inspected and audited.

- The exact publisher category as `raw_category`.
- A source-specific mapping from `label_map.yaml` only after the actual category values have been observed.
- The result as `candidate_label` or an equivalent field, i'am not overwrite `raw_category`.
- A mapping rule is not automatically approved merely because its wording looks similar to a canonical class.
- Audit samples from each mapped publisher category. If a category contains mixed subjects, split the mapping rule where reliable or route records to manual review.
- Keep `human_verified_label` separate from the mapping candidate.

## 4. Required label provenance fields

At minimum, retain the following logical fields in the article record or associated annotation table:

| Field                  | Meaning                                                                 |
| ---------------------- | ----------------------------------------------------------------------- |
| `raw_category`         | Exact category text supplied by the publisher, if present               |
| `candidate_label`      | Canonical class proposed by a mapping rule, if any                      |
| `human_verified_label` | Canonical class confirmed by a reviewer, if reviewed                    |
| `label_status`         | `mapping_candidate`, `human_verified`, `review_required`, or `excluded` |
| `label_source`         | For example, publisher mapping or manual review                         |
| `label_policy_version` | Version of the taxonomy/labeling policy used                            |
| `label_notes`          | Short explanation for borderline/adjudicated cases                      |
| `exclusion_reason`     | Required when status is `excluded`                                      |

Model output belongs in separate fields such as `predicted_category` and `prediction_confidence`.

## 5. Handling ambiguity and disagreement

- Not force a single label when the article has no clear dominant subject.
- Record the competing classes and the reason for ambiguity.
- Re-read the full article before deciding, headlines can emphasize a secondary angle.

## 6. Exclusion reason vocabulary

Use a controlled reason where possible:

- `not_news`: not a news article/report.
- `not_indonesian`: not primarily Indonesian-language content.
- `missing_main_text`: no usable article body.
- `date_out_of_period`: publication date outside the academic window.
- `date_unverifiable`: publication date cannot be verified.
- `duplicate`: exact or near duplicate of a retained record.
- `out_of_taxonomy`: no suitable canonical class.
- `insufficient_context`: content too short or incomplete to label.
- `scrape_error`: extraction is corrupted or unusable.
