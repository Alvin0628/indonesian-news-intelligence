# News Taxonomy Specification

- Project: Indonesian News Intelligence Platform
- Version: `0.1.0`
- Status: Provisional — pilot audit required
- Canonical classes: `finance`, `politics`, `business`, `technology`, `international_news`
- Labeling approach: single-label, dominant-focus classification

## 1. Purpose

This document defines the five canonical news classes used to organize the academic corpus and train/evaluate the supervised news classifier. It establishes class boundaries so that articles are assigned consistently across publishers.

The five classes are the project's proposed domain choices, I selects five classes defined here.

## 2. Global labeling principles

1. Assign exactly one canonical class to each eligible article.
2. Label it by its dominant editorial subject, not by every topic or entity mentioned.
3. Use the headline, lead, and full article body together. I am not classify from a keyword or publisher channel alone.
4. Preserve the publisher's original category separately. A publisher category is a mapping clue, not automatically ground truth.

## 3. Canonical class definitions

### 3.1 `finance` — Finance

**Definition:** News whose dominant subject is financial markets, financial institutions, monetary conditions, or financial products and services.

**Include:**

- Stock markets, bonds, securities, IPOs, and market movements.
- Banking, lending, credit, insurance, and financial institutions.
- Interest rates, central-bank monetary decisions, inflation when discussed primarily as a financial/monetary issue, currency and foreign-exchange markets.
- Fintech when the central story concerns a financial service, payment system, lending, investment, or financial product.

**Exclude / route elsewhere:**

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
- Monetary/financial decisions whose dominant subject is a financial mechanism or market → `finance`.
- Company or industry developments → `business`.

### 3.3 `business` — Business

**Definition:** News whose dominant subject is the commercial activity, performance, strategy, or operations of companies, industries, and markets for goods and services.

**Include:**

- Company performance, management, mergers, acquisitions, investment in business operations, and corporate strategy.
- Manufacturing, retail, property, energy businesses, SMEs, entrepreneurship, supply chains, and commercial trade.
- Company expansion, factory openings, product commercialization, and industry conditions.

**Exclude / route elsewhere:**

- Listed-share performance, IPO mechanics, securities, or market movements → `finance`.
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
- Major events abroad that do not primarily concern a dedicated Finance, Business, or Technology subject.

**Exclude / route elsewhere:**

- Foreign stock-market or monetary-policy coverage whose dominant subject is financial markets/instruments → `finance`.
- Foreign company operations or corporate strategy → `business`.
- Technology launches or technical developments abroad → `technology`.

## 4. Label values and workflow statuses

Canonical class values are lowercase snake_case:

- `finance`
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
