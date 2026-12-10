# Spend to Shelf: a modern data stack for an OTC health brand

A portfolio project showing how a consumer health brand can bring scattered marketing and retail data into one dbt layer and one dashboard, and use it to answer a question it couldn't before: **does our advertising actually lead to products selling in stores?**

Built entirely on open source tools, runnable on a laptop for free, to show that a proper data stack doesn't need an enterprise budget.

> **Everything here is fictional.** The company, products, retailers, distributor and brokers are invented, and all data is synthetic, generated for this project. The setup reflects a pattern common to OTC health brands that sell mainly through retail.

**Build in two versions.** Version 1 is the complete story, small enough to finish and publish. Version 2 adds realistic source simulation, orchestration and hosting later.

---

## 1. The company

**Brightline Health** is a small over-the-counter health brand selling two products:

| Product | What it is | Seasonality |
| --- | --- | --- |
| **ClearDay** | Non-drowsy allergy relief tablets | Peaks in spring (March–May), smaller bump in early autumn |
| **SteadyGo** | Motion sickness patches | Peaks in summer travel season (June–August) and around holidays |

Most revenue comes through physical retail. The brand also sells direct online, mostly bulk B2B orders to clinics and pharmacies plus a small number of consumer orders.

Marketing runs paid search and social campaigns, including **chain-targeted campaigns** aimed at shoppers near specific retail chains. The website has a **Where to Buy** page where shoppers enter a zip code to see nearby stores that stock the product, and click through to a retailer or to directions.

---

## 2. Data sources

| # | Source | Type | Arrives | Grain | Today |
| --- | --- | --- | --- | --- | --- |
| 1 | **Google Ads** | Ad spend | Daily | Campaign × day × geo | Live connector into the marketing dashboard |
| 2 | **Meta Ads** | Ad spend | Daily | Campaign × day × geo | Third-party connector into the marketing dashboard |
| 3 | **TikTok Ads** | Ad spend | Irregular | Campaign × day | Downloaded by hand now and then, not in any dashboard |
| 4 | **Where to Buy events** | Website events | Real time | Event (search, retailer click, directions click) × zip × timestamp | Logged to the website's database, no agreed definition |
| 5 | **Shopify** | DTC and B2B orders | Real time | Order line | Live connector |
| 6 | **Summit Distribution** | Convenience store orders | Monthly | Store × week | Excel by email, full history each month, rebuilt by hand in spreadsheets |
| 7 | **ValueMart** (via Apex Retail Partners, broker) | Big-box store sales | Weekly | Store × week | Multi-tab Excel by email, partly copied into the dashboard by hand |
| 8 | **FreshFields Grocery** (via Greenline Brokerage) | Grocery sales | Weekly | Division × week (no store level) | Small Excel summary by email, not in any dashboard |
| 9 | **Store and chain mapping** | Reference | Ad hoc | Store | Spreadsheet maintained by hand |
| 10 | **Zip to region** | Reference | Static | Zip | Public reference data |

### Convenience store chains (via Summit Distribution)

| Chain | Stores | Notes |
| --- | --- | --- |
| **QuickStop** | ~2,400 | Six regional business units: Pacific, Mountain, Southwest, Midwest, Southeast, Northeast |
| **FuelCo** | ~1,100 | Comes through under its parent company name, "Granite Retail Group", for about a third of stores |
| **Corner Express** | ~600 | Regional chain, Southeast only |
| Independents | ~3,500 | One or two stores each |

Summit's file is cumulative: every store that has ever ordered, with weekly order quantities going back two years, one column per week. Stores join and drop off every month.

---

## 3. The problem: data silos

1. **Each source reaches reporting its own way.** The marketing dashboard pulls straight from live connectors, and every chart carries its own filters and metric definitions.
2. **The same KPI means different things in different places.** Where to Buy clicks are counted one way by the ad platforms, another by web analytics, and another in the raw event log.
3. **Retail data never meets marketing data.** Reorders and store sales sit in spreadsheets and email attachments. Nobody can see spend and sales side by side.
4. **Key business logic lives in one person's spreadsheets.** For example, "a store is active if it ordered in the last 52 weeks", the reorder rate, and the fix that maps parent company names to the name on the storefront. It's rebuilt by hand every month.
5. **Nothing is tested.** A feed can break, or a number can read zero for months, and nobody notices.
6. **Chain-targeted campaigns are never checked against the chain's own reorders.** Marketing measures them by Where to Buy clicks, a proxy. Whether those clicks turn into stores reordering is unknown.

---

## 4. The goal

**One dbt layer, one BI tool, one definition per metric**, answering:

> For each region, chain and month: what did we spend, how many shoppers looked for a store, and did stores in that area reorder?

---

## 5. Version 1: build this first

### Sources

The generator writes every source as a file into `raw/`, in the shape it would really arrive in. No APIs or servers. The messiness of the files is kept, because cleaning it up is part of what the project shows.

| Source | File |
| --- | --- |
| Google, Meta, TikTok ad spend | CSV exports, each platform with its own column names and date formats |
| Where to Buy events | Parquet file, including duplicate clicks from page refreshes |
| Shopify orders | CSV |
| Summit Distribution | Monthly Excel: one wide sheet, weeks as columns, a title row above the header |
| ValueMart | Weekly multi-tab Excel: summary, store sales, receipts, online; merged headers and totals rows |
| FreshFields | Weekly single-tab Excel, division totals only |
| Store and chain mapping | CSV with the gaps and typos of a hand-kept sheet |
| Zip to region | Public reference data, as a dbt seed |

### Stack

| Layer | Tool | Cost |
| --- | --- | --- |
| Data generation | Python | Free |
| Warehouse | **DuckDB**, reading CSV and Parquet directly; Excel via a small Python script or DuckDB's Excel extension | Free |
| Transformation | **dbt Core** with `dbt-duckdb` | Free |
| Dashboard | **Evidence**, dashboards written in SQL and markdown, kept in the repo | Free |
| Runner | A Makefile: `make generate`, `make load`, `make build`, `make dashboard` | Free |

### Architecture

```
Synthetic world generator (Python)
        │
        ▼
raw/  CSV, Parquet and messy Excel files
        │
        ▼
DuckDB  (load step reads the files as received)
        │
        ▼
dbt
├── staging       one model per source, renamed and typed
├── intermediate  cleaning, store/chain mapping, active-store logic
└── marts         facts, dimensions, spend-to-shelf
        │
tests, docs, lineage
        │
        ▼
Evidence dashboard
```

### Milestones

1. Synthetic world generator, with the planted effect and data quality issues
2. Load step into DuckDB
3. dbt staging models and source tests
4. Store unification and active-store / reorder logic
5. Marts, including the spend-to-shelf mart
6. Evidence dashboard
7. README, screenshots, short write-up

Aim: two to three weeks part-time.

---

## 6. Metric definitions (defined once, in dbt)

| Metric | Definition |
| --- | --- |
| **Active store** | Placed an order in the trailing 52 weeks |
| **Reorder** | Any order after a store's first (initial stocking) order |
| **Monthly reorder rate** | Active stores that ordered this month ÷ active stores |
| **Lapsed store** | Active store with no order in the last 13 weeks |
| **Where to Buy search** | One zip-code search, deduplicated per session |
| **Retailer click** | Click through to a retailer or to directions for a specific store, deduplicated per session per store |
| **Cost per retailer click** | Ad spend ÷ ad-attributed retailer clicks |
| **Spend to reorder** | Ad spend in a region ÷ reorders from stores in that region, same month and with a lag |

---

## 7. Synthetic data spec

**Date range:** 24 months of history.

**Volume (roughly):**
- ~7,600 convenience stores, ~1,500 ValueMart stores, ~40 FreshFields divisions
- 150–250 ad campaigns across Google, Meta and TikTok
- ~1–2 million Where to Buy events
- ~5,000 Shopify orders

**Realism to build in:**
- Seasonality per product (allergy in spring, motion sickness in summer)
- Regional differences in store density and baseline demand
- **A real, findable effect:** chain-targeted campaigns raise reorders in some regions with a 4–8 week lag, and do nothing in others. The dashboard should be able to surface this.
- Noise, so the effect isn't obvious from eyeballing raw data

**Data quality problems to plant, so the tests have something to catch:**

| Problem | Where | Caught by |
| --- | --- | --- |
| Parent company name instead of storefront brand | Summit file (FuelCo / Granite Retail Group) | Mapping model + `relationships` test |
| Duplicate store IDs with slightly different addresses | Summit file | `unique` test, dedupe logic |
| Missing or malformed zip codes | Store list, events | `not_null` / pattern test, quarantine model |
| One monthly file missing | Summit | Test on expected months |
| A conversion column reads zero for six weeks | One ad platform export | Custom anomaly test |
| Counts averaged instead of summed | Seeded into a naive "legacy" query for comparison | Test asserting whole numbers |
| Clicks double-counted on page refresh | Where to Buy events | Session dedupe in staging |
| Gaps and typos in the mapping sheet | Store and chain mapping | `relationships` and `accepted_values` tests |

---

## 8. dbt project layout

```
models/
├── staging/
│   ├── google_ads/          stg_google_ads__campaign_daily
│   ├── meta_ads/            stg_meta_ads__campaign_daily
│   ├── tiktok_ads/          stg_tiktok_ads__campaign_daily
│   ├── where_to_buy/        stg_where_to_buy__events
│   ├── shopify/             stg_shopify__orders, stg_shopify__order_lines
│   ├── summit/              stg_summit__store_orders
│   ├── valuemart/           stg_valuemart__store_sales
│   ├── freshfields/         stg_freshfields__division_sales
│   └── mapping/             stg_mapping__store_chain
├── intermediate/
│   ├── int_stores__unified          one row per real store, chain mapped
│   ├── int_store_orders__classified initial vs reorder, active flag
│   └── int_ad_spend__by_region      spend allocated to region × chain
└── marts/
    ├── core/        dim_date, dim_store, dim_chain, dim_region, dim_product
    ├── marketing/   fct_ad_spend_daily, fct_where_to_buy_daily
    ├── retail/      fct_store_reorders_monthly, fct_retail_sales_weekly
    └── spend_to_shelf/  mart_spend_to_shelf (region × chain × product × month)
```

Plus generic and custom tests, `dbt docs` with lineage, and an exposure pointing at the dashboard.

---

## 9. Dashboard (version 1)

1. **Spend to Shelf:** spend, retailer clicks and reorders by region and chain over time, with lag. The headline page.
2. **Chain health:** reorder rate by chain and business unit, lapsed store alerts
3. **Data quality:** test results and rows quarantined

---

## 10. Version 2: later

- **Realistic sources.** A fake ads API shaped like Google's reporting API, a Postgres table standing in for the website database, a real Google Sheet for the mapping, a Shopify development store. Loaded with **dlt**.
- **Data arriving over time.** The generator releases data day by day instead of all at once, so loads run on a schedule and file arrivals trigger runs.
- **Orchestration** with Dagster: schedules for daily feeds, sensors for files landing, partitions by date. (Possibly better shown in a separate project with real, continuously updated data.)
- **CI** on GitHub Actions.
- **Hosting:** MotherDuck free tier for the warehouse, the dashboard on Netlify or Vercel. Moving from a local DuckDB file to the cloud is a configuration change, not a rewrite.
- **More dashboard pages:** overview, Where to Buy funnel.

---

## 11. What I want to learn

- Modelling messy, real-world-shaped files into a clean dbt layer
- dbt beyond the basics: incremental models, custom tests, exposures
- A local warehouse end to end with DuckDB
- Building a dashboard in code with Evidence, and deploying it
- Later: ingestion with dlt and orchestration with Dagster

---

## 12. Deliverables (version 1)

- Public GitHub repo with a README covering the problem, architecture, how to run it, and screenshots
- One command to run the whole thing locally
- dbt docs with lineage
- The Evidence dashboard
- A short write-up or two-minute video walking through the before (silos) and after (one layer), for my site and LinkedIn
