# Borderline Labeling Examples

- Related specification: [`taxonomy_spec.md`](./taxonomy_spec.md)
- Version: `0.1.0`
- Status: Illustrative examples — not actual collected articles

These examples clarify how to apply the dominant-subject rule. They are not a substitute for reading the full article.

| Illustrative headline / story | Proposed class | Reasoning |
|---|---|---|
| Bank Indonesia keeps the policy rate unchanged; article focuses on inflation, liquidity, and rate implications | `finance` | The main subject is monetary policy and its financial/economic mechanism. |
| Indonesian parliament debates a bill and the article focuses on coalition votes and the legislative process | `politics` | The central subject is domestic political decision-making. |
| A listed bank reports quarterly earnings and the article focuses on its profit, asset quality, and business performance | `business` or `finance` — review dominant angle | Use `business` when the company performance/operations dominate; use `finance` when the central angle is banking/financial-system performance. Record the rationale. |
| A company announces a new factory and production capacity | `business` | The story concerns commercial operations and industrial expansion. |
| A company announces an IPO and the story explains share offering, valuation, and exchange listing | `finance` | The dominant subject is a capital-market transaction. |
| A startup launches an AI model and the story examines model capabilities and technical features | `technology` | The technology itself is the main subject. |
| A startup raises a funding round and the story focuses on investors, valuation, and financing | `finance` | The main subject is fundraising/investment financing. If the article instead focuses on company strategy and operations, use `business`. |
| A foreign country holds a national election and the story focuses on candidates, parties, and vote results | `international_news` | `politics` is reserved for Indonesian domestic political processes in this taxonomy. |
| Two countries negotiate a trade agreement and the story focuses on diplomacy and bilateral relations | `international_news` | The international relationship is the dominant subject. |
| A foreign central bank changes its rate and the story focuses on its effects on currency and global markets | `finance` | The financial/monetary mechanism dominates, although the institution is foreign. |
| A foreign technology company releases a new smartphone and the story focuses on device features | `technology` | A dedicated subject class takes precedence over the foreign location. |
| A foreign company closes a plant and the story focuses on operations, jobs, and restructuring | `business` | The central subject is corporate/industrial operations. |
| An international conflict is discussed mainly through diplomatic negotiations and foreign relations | `international_news` | The main subject is geopolitics/diplomacy. |
| An Indonesian tax measure is discussed mainly as a political dispute in parliament | `politics` | The political process is dominant. |
| An Indonesian tax measure is discussed mainly for its effects on corporate tax liabilities and financial planning | `finance` or `business` — review dominant angle | Use `finance` for tax/financial mechanisms; use `business` for company operations/strategy. Record the dominant editorial angle. |

## Adjudication rule

When two classes remain plausible, do not select one based on intuition alone. Read the full article, identify the central question answered by the story, apply the taxonomy precedence rules, and record a short rationale. If the dominant subject is still unclear, use `review_required` until adjudicated.
