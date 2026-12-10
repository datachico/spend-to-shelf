# Sample source files

One small example of each source, exactly as the generator writes it (`make samples`), so the
mess the pipeline starts from can be seen without running anything. The full set (~320 files)
is generated into `raw/` and never committed.

| Folder | Example | What to notice |
| --- | --- | --- |
| [google_ads](google_ads/) | first 40 lines of a monthly export | report title lines above the header, state-level geo, `1,234.56` number formatting, a totals row at the bottom of the full file |
| [meta_ads](meta_ads/) | first 40 lines of a monthly export | different column names for the same metrics; the full set has `Results` stuck at 0 for six weeks in Sep–Oct 2026 |
| [tiktok_ads](tiktok_ads/) | first 40 lines of a hand download | day-first dates, no geography; consecutive downloads overlap |
| [where_to_buy](where_to_buy/) | 300 events (CSV and Parquet) | duplicate events from page refreshes, malformed search zips, UTM tags on ad-driven sessions |
| [shopify](shopify/) | first 40 lines of the orders export | order-level fields only on an order's first line item |
| [summit](summit/) | February 2026 monthly file | title rows, one column per week, zips stored as numbers, FuelCo stores under "GRANITE RETAIL GROUP", duplicate store IDs |
| [valuemart](valuemart/) | first weekly file | four tabs, merged two-row header, state subtotal and grand total rows among the stores |
| [freshfields](freshfields/) | first weekly file | division totals only, no store detail |
| [mapping](mapping/) | the hand-kept store sheet | typos, blank chains, abbreviated business units, missing stores |
