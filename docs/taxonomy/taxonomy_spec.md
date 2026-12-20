# News Taxonomy Specification

- Project: Indonesian News Intelligence Platform
- Version: `0.2.0`
- Status: Provisional — pilot audit required
- Canonical classes: `finance`, `market_news`, `politics`, `business`, `technology`, `international_news`
- Labeling approach: single-label, dominant-focus classification

## 1. Purpose

This document defines the six canonical news classes used to organize the academic corpus and train/evaluate the supervised news classifier. It establishes class boundaries so that articles are assigned consistently across publishers.

The six classes are the project's selected domains. Market News is a separate semantic class, independent of the publisher name.

## 2. Global labeling principles

1. Assign exactly one canonical class to each eligible article.
2. Label it by its dominant editorial subject, not by every topic or entity mentioned.
3. Use the headline, lead, and full article body together. I am not classify from a keyword or publisher channel alone.
4. Preserve the publisher's original category separately. A publisher category is a mapping clue, not automatically ground truth.

## 3. Canonical class definitions

### 3.1 `finance` — Finance

**Definition:** News whose dominant subject is financial institutions, banking, financial products and services, or monetary policy, rather than trading or market-price developments.

**Include:**

- Banking, lending, credit, insurance, and financial institutions.
- Interest rates, central-bank monetary decisions, inflation when discussed primarily as a financial/monetary issue, monetary and foreign-exchange policy.
- Fintech when the central story concerns a financial service, payment system, lending, investment, or financial product.

**Exclude / route elsewhere:**

- Traded-asset prices, securities trading, IPOs and stock-index or commodity/FX market movements → `market_news`.
- A company's operations, expansion, product launch, or commercial strategy when the financial-market angle is not central → `business`.
- General political competition or legislative process → `politics` or `international_news` depending on geographic scope.
- Technology innovation where the technology itself is the dominant subject → `technology`.

### 3.2 `politics` — Politics (domestic Indonesia)

**Definition:** News whose dominant subject is Indonesia's domestic political institutions, political actors, political processes, or domestic political decision-making.

**Include:**

- Indonesian government and parliament, DPR/DPRD, political parties, elections, campaigns, coalition dynamics, and political appointments.
- Domestic political debate, constitutional affairs, and legislation when the central angle is the political process or institutional decision.
- Political statements and activities by Indonesian political actors when these are the main story.

**Exclude / route elsewhere:**

- Foreign elections, foreign governments, foreign political parties, and international diplomacy → `international_news`.
- Monetary/financial decisions whose dominant subject is a financial or monetary mechanism → `finance`; trading or asset-price moves → `market_news`.
- Company or industry developments → `business`.

### 3.3 `business` — Business

**Definition:** News whose dominant subject is the commercial activity, performance, strategy, or operations of companies, industries, and markets for goods and services.

**Include:**

- Company performance, management, mergers, acquisitions, investment in business operations, and corporate strategy.
- Manufacturing, retail, property, energy businesses, SMEs, entrepreneurship, supply chains, and commercial trade.
- Company expansion, factory openings, product commercialization, and industry conditions.

**Exclude / route elsewhere:**

- Listed-share performance, IPO mechanics, securities, or market movements → `market_news`.
- Technology research/product functionality where the innovation itself is the focus → `technology`.
- Government political process → `politics` or `international_news`.

### 3.4 `technology` — Technology

**Definition:** News whose dominant subject is the development, use, performance, risks, or impact of technology and digital systems.

**Include:**

- Artificial intelligence, machine learning, software, applications, gadgets, electronics, telecommunications, and digital infrastructure.
- Cybersecurity, data breaches when the technical/security issue is central, and privacy/security technologies.
- Technology research, product capabilities, digital platforms, and technical innovation.
- Startups when the central story is their technology or product rather than corporate finance or business operations.

**Exclude / route elsewhere:**

- Startup funding, company earnings, commercial expansion, or corporate strategy when the business angle dominates → `business` or `finance`.
- General foreign affairs where technology is only incidental → `international_news`.

### 3.5 `international_news` — International News

**Definition:** News whose dominant subject is an event, actor, policy, or relationship primarily located outside Indonesia or involving relations across countries, where the story is not more accurately classified by a dedicated subject class above.

**Include:**

- Geopolitics, diplomacy, foreign relations, international organizations, cross-border disputes, and international conflicts.
- Elections and domestic political developments in countries other than Indonesia.
- Foreign policy and cross-border agreements when international relations are the dominant angle.
- Major events abroad that do not primarily concern a dedicated Finance, Market News, Business, or Technology subject.

**Exclude / route elsewhere:**

- Foreign stock-market and traded-asset movements → `market_news`; foreign monetary-policy decisions → `finance`.
- Foreign company operations or corporate strategy → `business`.
- Technology launches or technical developments abroad → `technology`.

### 3.6 `market_news` — Market News

**Definition:** News whose dominant subject is capital markets, securities and exchange trading, market prices, investor-focused developments, or traded financial and commodity assets.

**Include:**

- Stock indices, share prices, bonds, IPOs, listed-security transactions and investor-oriented market reports.
- Commodity prices, FX market movements, market sentiment and trading activity.
- Listed-company events when the primary angle is their impact on investors, securities prices or market trading.

**Exclude / route elsewhere:**

- Banking, lending, insurance, payments and monetary-policy decisions without a dominant traded-market angle → `finance`.
- Corporate operations, management or strategy without a dominant market angle → `business`.
- Political or technology events where market impact is merely incidental → `politics`, `international_news` or `technology` based on dominant focus.

The IDX Market News channel is a weak candidate source, not definitive ground truth. Apply the same definition across all publishers.

## 4. Label values and workflow statuses

Canonical class values are lowercase snake_case:

- `finance`
- `market_news`
- `politics`
- `business`
- `technology`
- `international_news`

Workflow status values:

- `mapping_candidate`: a source-category mapping has proposed a canonical label, but the mapping/article has not yet been approved for the gold evaluation set.
- `human_verified`: a reviewer has checked the article against this specification and confirmed one canonical label.
- `review_required`: the article is ambiguous, incomplete, or requires adjudication.
- `excluded`: the article is out of scope, not a news article, unusable, or otherwise invalid; an exclusion reason must be recorded.

A model prediction must be stored separately from all ground-truth/source-label fields. Never use the model's own prediction as the ground-truth label for evaluating that model.

## IDX Channel source mappings

| Observed channel | Source ID | Candidate class | Review concern |
|---|---|---|---|
| Market News | 1 | `market_news` | Review the dominant angle against `finance`, `business`, and the other classes. |
| Technology | 89397 | `technology` | Distinguish technical developments from business or political coverage. |

The mappings are implemented in `configs/ingestion.yaml` with policy `idx-channel-v2`. Taxonomy 0.2.0 introduces Market News as the sixth canonical class. ANTARA Bursa now proposes Market News under antara-channel-v2, while Finansial remains Finance. I retain CNN mappings and audit finance and business candidates against the market-news boundary during corpus construction. Existing verified labels are protected and may require human re-review under the revised taxonomy. The raw publisher channel is preserved separately. Conflicts or missing evidence require review; sample agreement is not population-wide accuracy.


## Media Indonesia source mappings

| Observed channel | Candidate class |
| --- | --- |
| politik-dan-hukum | politics |
| internasional | international_news |

I apply these weak labels using discovery provenance and policy `media-channel-v1`. Legal news may not always fit the domestic political class, and international stories may be primarily about another domain. I review samples against the same six-class semantic definitions rather than assuming channel membership is ground truth. Taxonomy version 0.2.0 remains unchanged.
