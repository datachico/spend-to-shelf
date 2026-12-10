# Synthetic world generator: design

Milestone 1. The generator builds one fictional world for Brightline Health and writes every
source file into `raw/`, shaped and as messy as it would really arrive. It also writes the
*answer key* (`truth/`), so we can check that the dashboard recovers what was planted.

**Overall aim.** The world must let the finished project do two things: tie marketing spend
to purchases, and replace siloed reports with one dashboard. So spend has to cause purchases
through a chain we can trace in the data, and each source has to be awkward enough on its own
that you only get the answer by joining them.

## 1. Timeline

| Setting | Value |
| --- | --- |
| Start | Monday 5 January 2026 |
| Length | 104 weeks (two full seasonal cycles), ending Sunday 2 January 2028 (Summit's last monthly file, December 2027, covers through 26 December) |
| Grain | Daily for ads, events and Shopify; weekly for stores |
| Random seed | 42 (fixed, so every run rebuilds the same world) |

Two years gives two allergy springs and two summer travel seasons, so seasonality can't be
mistaken for an ad effect. The end date can be cut shorter with one setting.

## 2. How spend turns into purchases

The heart of the generator is one causal chain. Every arrow is something the data can show.

```
Ad spend (platform × campaign × region [× chain] × day)
  │  impressions = spend ÷ CPM;  clicks = impressions × CTR
  ▼
Where to Buy searches (zip × day)       ← baseline searches + ad-driven searches
  │  some searches → a click to a nearby store (chain, store)
  ▼
Retailer clicks (store × day)           ← tagged with utm_source / utm_campaign when ad-driven
  │
  ▼
Shopper demand at the shelf (store × week)
  = base demand (chain, region, store size)
  × seasonality (product, week)
  × (1 + ad lift, through an adstock with a lag)     ← the planted effect
  × noise (log-normal)
  │
  ▼
Store inventory falls → store reorders when stock < reorder point, in case packs
  ▼
Summit orders (c-stores), ValueMart POS sales, FreshFields division sales
  + Shopify DTC orders (shorter lag, small ad lift)
```

Reorders come out of a simple inventory simulation rather than being drawn at random. So an
ad-driven lift in shelf demand reaches the distributor's order file weeks later, the way it
really does, and the 4–8 week lag happens naturally.

## 3. The planted effect (chosen arbitrarily)

Lift is the rise in shelf demand while a chain-targeted campaign's adstock is at full strength.

| Chain | Region | Lift | Lag to reorders | The story it tells |
| --- | --- | --- | --- | --- |
| QuickStop | Southeast | **+18%** | ~6 weeks | Works well |
| QuickStop | Midwest | **+12%** | ~5 weeks | Works |
| QuickStop | Pacific, Northeast | 0% | — | **Clicks rise, reorders don't**: the proxy metric misleads |
| FuelCo | Southwest | **+13%** | ~7 weeks | Works, but only visible once Granite Retail Group stores are mapped to FuelCo |
| FuelCo | Mountain | 0% | — | No effect |
| Corner Express | Southeast | +5% | ~4 weeks | Small, noisy, borderline |
| ValueMart (big box) | All | +4% | 1–2 weeks (POS sales) | Broad and quick; shows in sales, not reorders |
| TikTok, any chain | All | 0% on shelves | — | Drives Where to Buy searches but few retailer clicks |

Noise is set so that no single weekly series makes the effect obvious: you need the lagged,
region × chain aggregation in the spend-to-shelf mart to see it. The exact values are saved to
`truth/planted_effects.csv`.

**Seasonality is a trap, by design.** Campaigns run in each product's peak season, when
reorders rise anyway. A naive before/during comparison therefore shows a "lift" of 15–50% in
*every* segment, including those with no planted effect. Comparing each targeted chain with
**independent stores in the same region and week** (a control group that no chain campaign
targets) removes the season and recovers the truth. Checked on the generated data:

| Segment | Planted | Recovered lag | Recovered lift (ClearDay / SteadyGo) |
| --- | --- | --- | --- |
| QuickStop Southeast | +18%, 6 wk | 6 wk | +13% / +8% |
| QuickStop Midwest | +12%, 5 wk | 5 wk | +14% / +11% |
| FuelCo Southwest | +13%, 7 wk | 6 wk | +14% / +14% |
| Corner Express Southeast | +5%, 4 wk | 4 wk | +3% / +1% (borderline, as intended) |
| Segments with no effect | none | — | −2% to +5% (the noise floor) |

Recovered lifts scatter around the planted ones: flights rarely run long enough to reach full
strength, and the noise floor is about ±5%. The spend-to-shelf mart will carry this control comparison.

## 4. The world

| Entity | Count | Notes |
| --- | --- | --- |
| Regions | 6 | Pacific, Mountain, Southwest, Midwest, Southeast, Northeast |
| Convenience stores (Summit) | ~7,600 | QuickStop ~2,400 (six business units = regions), FuelCo ~1,100, Corner Express ~600 (Southeast only), independents ~3,500 |
| ValueMart stores | ~1,500 | Store-level weekly POS |
| FreshFields divisions | ~40 | Division totals only |
| Products | 2 | ClearDay (allergy, peaks Mar–May, small Sep bump), SteadyGo (motion sickness, peaks Jun–Aug and holidays) |
| Campaigns | ~200 | Google, Meta, TikTok; brand campaigns by region, chain-targeted campaigns by region × chain; flights of 2–8 weeks |
| Where to Buy events | ~1.5 million | Searches, retailer clicks, directions clicks |
| Shopify orders | ~5,000 | ~80% small consumer orders, ~20% bulk B2B orders from clinics and pharmacies |

Store density and base demand differ by region (e.g., more stores and higher demand in the
Southeast and Midwest), and stores open and close during the two years.

## 5. Source files and their mess

| Source | Files in `raw/` | Shape and quirks |
| --- | --- | --- |
| Google Ads | `google_ads/campaign_geo_YYYY-MM.csv` | Two report-title lines above the header; `Day`, `Campaign`, `Region`, `Cost`, `Impr.`, `Clicks`, `Conversions` |
| Meta Ads | `meta_ads/meta_campaigns_YYYY-MM.csv` | Different names (`Amount spent (USD)`, `Link clicks`, `Results`), `Reporting starts`/`ends` columns; **`Results` reads 0 for six weeks** |
| TikTok Ads | `tiktok_ads/tiktok_export_<download date>.csv` | Downloaded irregularly; **date ranges overlap between files**; `DD/MM/YYYY`; no geo |
| Where to Buy | `where_to_buy/events_YYYY-MM.parquet` | One row per event; **refresh duplicates** (~8%); **malformed zips** (~1%); UTM tags on ad-driven sessions |
| Shopify | `shopify/orders_export.csv` | Shopify's export shape: one row per line item, **order-level fields filled only on an order's first line** |
| Summit Distribution | `summit/Summit_Brightline_Store_Orders_YYYY-MM.xlsx` | Title rows above the header; one column per week; **cumulative** full history; **FuelCo under "Granite Retail Group"** for ~⅓ of stores; **duplicate store IDs** with slightly different addresses; **one month's file missing** |
| ValueMart | `valuemart/ValueMart_Weekly_YYYY-MM-DD.xlsx` | Tabs: Summary, Store Sales, Receipts, Online; **merged headers**, **totals rows** |
| FreshFields | `freshfields/FreshFields_Weekly_YYYY-MM-DD.xlsx` | One small tab, division × product totals |
| Store mapping | `mapping/store_chain_mapping.csv` | The hand-kept sheet: **gaps**, **typos** ("Quick Stop", "QuikStop"), inconsistent case |
| Zip to region | dbt seed `zip3_to_state.csv` | Public reference: 3-digit zip prefix → state → region |

The brief's legacy "averaged instead of summed" query is written as a dbt analysis later, not
by the generator.

## 6. Answer key (`truth/`)

Never loaded into the warehouse; used only to check the result and for the write-up.

- `planted_effects.csv`: chain × region lift and lag
- `planted_issues.csv`: every data quality problem, where it is and how many rows
- `store_truth.csv`: each real store's true chain and region, to score the mapping model

## 7. Code layout

```
generator/
├── __main__.py       CLI: python -m generator --out raw --truth truth --seed 42
├── config.py         every knob in one place (dates, counts, effects, noise, issue rates)
├── world.py          regions, stores, chains, products, campaigns
├── simulate.py       spend → searches → clicks → demand → inventory → orders
├── issues.py         injects the data quality problems, and logs them to truth/
└── writers/          one module per source, writing the file shapes above
```

Target: `make generate` runs in under two minutes, and one small sample of each file is copied
to `samples/` so the mess can be seen on GitHub without running anything.

## 8. How the dashboard will use it

1. **Spend to Shelf** (headline): spend, retailer clicks and reorders by region × chain over
   time, with a lag slider; lift and cost per reorder by segment.
2. **Marketing to purchase funnel**: spend → impressions → clicks → Where to Buy searches →
   retailer clicks → store sales and reorders, plus Shopify orders, all on one page.
3. **Chain health**: reorder rate by chain and business unit; lapsed-store alerts.
4. **Data quality**: test results, quarantined rows, and the planted issues caught.
