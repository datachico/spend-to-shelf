---
title: Spend to Shelf
---

**Does Brightline Health's advertising lead to products selling in stores?**

This dashboard brings ad spend, Where to Buy searches and retail reorders into one place,
answering one question for each region, chain and month:
*what did we spend, how many shoppers looked for a store, and did stores in that area reorder?*

> Brightline Health and all its data are fictional. Every number here is synthetic.

<Alert status="info">
The project is in its first milestone. The pipeline runs end to end, but only reference data
is loaded so far. The spend-to-shelf analysis appears here as each milestone lands.
</Alert>

## Sales regions

```sql regions
select * from warehouse.dim_region
```

<DataTable data={regions}>
  <Column id=region_name title="Region" />
  <Column id=state_count title="States" />
  <Column id=states title="State codes" />
</DataTable>

## Explore further

- [dbt docs and lineage](https://datachico.github.io/spend-to-shelf/dbt-docs/)
- [Source code on GitHub](https://github.com/datachico/spend-to-shelf)
