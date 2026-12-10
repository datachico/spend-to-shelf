"""Excel files from the distributor (Summit) and the two brokers (ValueMart, FreshFields)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import xlsxwriter

from .. import config as C
from ..issues import IssueLog
from ..simulate import PRODUCT_CODES, WEEK_STARTS, World

WEEK_ENDS = WEEK_STARTS + timedelta(days=6)  # Sundays


# ------------------------------------------------------------------ Summit Distribution
def summit_store_records(w: World, log: IssueLog, rng: np.random.Generator) -> pd.DataFrame:
    """Store rows as Summit's system holds them: parent names, bad zips, duplicate IDs."""
    s = w.cstores.copy()
    s["banner"] = s["chain"].str.upper()
    s["name"] = s["store_name"].str.upper()

    fuelco = np.flatnonzero(s["chain"] == "FuelCo")
    granite = rng.choice(fuelco, int(len(fuelco) * C.ISSUES["granite_share"]), replace=False)
    s.loc[granite, "banner"] = "GRANITE RETAIL GROUP"
    s.loc[granite, "name"] = "GRANITE RETAIL #" + s.loc[granite, "chain_store_number"].astype(str)
    log.add("parent company name instead of storefront brand", "summit", "Banner, Store Name", len(granite),
            "FuelCo stores listed as GRANITE RETAIL GROUP")

    # Zips: Excel stores them as numbers, so leading zeros vanish; some are missing or malformed.
    zip_out = s["zip"].astype(object).copy()
    numeric = zip_out.astype(int)
    zip_out[:] = numeric
    lost_zero = int((s["zip"].str[0] == "0").sum())
    log.add("leading zero lost on zip codes (stored as numbers)", "summit", "Zip", lost_zero,
            "every 0xxxx zip, mostly the Northeast")
    n = len(s)
    missing = rng.random(n) < C.ISSUES["missing_zip_share"]
    zip_out[missing] = None
    malformed = (~missing) & (rng.random(n) < C.ISSUES["malformed_zip_share"])
    zip_out[malformed] = [
        f"{z}-{rng.integers(1000, 9999)}" if rng.random() < 0.5 else z[:4] for z in s.loc[malformed, "zip"]
    ]
    log.add("missing zip codes", "summit", "Zip", int(missing.sum()))
    log.add("malformed zip codes (ZIP+4 or four digits)", "summit", "Zip", int(malformed.sum()))
    s["zip_out"] = zip_out
    s["address_out"] = s["address"].str.upper()
    s["city_out"] = s["city"].str.upper()
    s["split_week"] = C.N_WEEKS  # history before this week stays on the first record
    s["record"] = 0

    # Duplicate store IDs: a second record with a slightly different address takes over.
    k = int(n * C.ISSUES["duplicate_store_share"])
    dup_idx = rng.choice(n, k, replace=False)
    dups = s.loc[dup_idx].copy()
    dups["address_out"] = (dups["address_out"].str.replace(r" ST$", " STREET", regex=True)
                           .str.replace(r" AVE$", " AVENUE", regex=True)
                           .str.replace(r" RD$", " ROAD", regex=True) + np.where(rng.random(k) < 0.5, " STE B", ""))
    split = rng.integers(10, C.N_WEEKS - 10, k)
    s.loc[dup_idx, "split_week"] = split
    dups["split_week"] = split
    dups["record"] = 1
    log.add("duplicate store IDs with slightly different addresses", "summit", "Store #", k,
            "order history split between the two records")
    return pd.concat([s, dups], ignore_index=True)


def write_summit(w: World, out: Path, log: IssueLog, rng: np.random.Generator) -> None:
    rec = summit_store_records(w, log, rng)
    orders = w.cstore_orders  # (stores, products, weeks)
    months = pd.period_range(C.START, C.END, freq="M")
    skipped = C.ISSUES["missing_summit_month"]
    for month in months:
        if str(month) == skipped:
            continue
        month_end = month.end_time.normalize()
        n_weeks = int((WEEK_ENDS <= month_end).sum())
        if n_weeks == 0:
            continue
        run_date = month_end + timedelta(days=(7 - month_end.dayofweek) % 7 or 7)  # the following Monday
        path = out / "summit" / f"Summit_Brightline_Store_Orders_{month}.xlsx"
        wb = xlsxwriter.Workbook(str(path), {"constant_memory": True})
        ws = wb.add_worksheet("Store Orders")
        bold = wb.add_format({"bold": True})
        ws.write(0, 0, "SUMMIT DISTRIBUTION - BRIGHTLINE HEALTH STORE ORDER HISTORY (UNITS)", bold)
        ws.write(1, 0, f"Report run {run_date:%m/%d/%Y}    Customer: BRIGHTLINE HEALTH  Acct# 40417")
        header = ["Store #", "Store Name", "Banner", "Address", "City", "ST", "Zip", "Item #", "Item Description"]
        header += [f"W/E {d:%m/%d/%y}" for d in WEEK_ENDS[:n_weeks]]
        ws.write_row(3, 0, header, bold)
        row = 4
        for r in rec.itertuples():
            for j, p in enumerate(PRODUCT_CODES):
                hist = orders[r.store_key, j, :n_weeks]
                weeks = np.arange(n_weeks)
                keep = (weeks < r.split_week) if r.record == 0 else (weeks >= r.split_week)
                hist = np.where(keep, hist, 0)
                if not hist.any():
                    continue
                values = [r.summit_store_number, r.name, r.banner, r.address_out, r.city_out, r.state, r.zip_out,
                          C.PRODUCTS[p]["summit_item"], C.PRODUCTS[p]["description"].upper()]
                values += [int(x) if x else None for x in hist]
                ws.write_row(row, 0, values)
                row += 1
        wb.close()
    log.add("one monthly file missing", "summit", f"Summit_Brightline_Store_Orders_{skipped}.xlsx", 1,
            "never arrived by email; later files still hold its weeks because each file is cumulative")
    log.add("title rows above the header", "summit", "every file", 3 * (len(months) - 1))
    log.add("wide layout, one column per week", "summit", "every file", len(months) - 1)


# ------------------------------------------------------------------ ValueMart (via Apex Retail Partners)
def write_valuemart(w: World, out: Path, log: IssueLog) -> None:
    v = w.valuemart
    order = v.sort_values(["state", "vm_store_number"]).index.to_numpy()
    totals_rows = 0
    for t, we in enumerate(WEEK_ENDS):
        path = out / "valuemart" / f"ValueMart_Weekly_{we:%Y-%m-%d}.xlsx"
        wb = xlsxwriter.Workbook(str(path))
        bold = wb.add_format({"bold": True})
        center = wb.add_format({"bold": True, "align": "center", "border": 1})
        money = wb.add_format({"num_format": "$#,##0.00"})
        pct = wb.add_format({"num_format": "0.0%"})

        # Summary
        ws = wb.add_worksheet("Summary")
        ws.merge_range(0, 0, 0, 8, "ValueMart Vendor Scorecard - Brightline Health", center)
        ws.write(1, 0, f"Week Ending {we:%m/%d/%Y}")
        ws.write(2, 0, "Prepared by Apex Retail Partners")
        ws.write_row(4, 0, ["Item", "UPC", "Store Units", "Store $", "Online Units", "Online $",
                            "Total Units", "Total $", "Units vs LW"], bold)
        for j, p in enumerate(PRODUCT_CODES):
            price = C.PRODUCTS[p]["price"]
            su, ou = int(w.vm_pos[:, j, t].sum()), int(w.vm_online[j, t])
            lw = int(w.vm_pos[:, j, t - 1].sum() + w.vm_online[j, t - 1]) if t else 0
            ws.write_row(5 + j, 0, [C.PRODUCTS[p]["description"], C.PRODUCTS[p]["upc"], su, su * price,
                                    ou, ou * price, su + ou, (su + ou) * price])
            if lw:
                ws.write(5 + j, 8, (su + ou) / lw - 1, pct)

        # Store Sales: merged headers, one block per product, state subtotals and a grand total.
        ws = wb.add_worksheet("Store Sales")
        ws.merge_range(0, 0, 0, 9, f"Week Ending {we:%m/%d/%Y}", center)
        ws.merge_range(1, 0, 1, 3, "Store", center)
        for j, p in enumerate(PRODUCT_CODES):
            ws.merge_range(1, 4 + 3 * j, 1, 6 + 3 * j, f"{C.PRODUCTS[p]['name']} ({C.PRODUCTS[p]['upc']})", center)
        ws.write_row(2, 0, ["Store #", "City", "State", "Zip", "Units", "Sales $", "On Hand", "Units", "Sales $", "On Hand"], bold)
        row = 3
        for state, idx in pd.Series(order).groupby(v.loc[order, "state"].to_numpy(), sort=True):
            idx = idx.to_numpy()
            for i in idx:
                vals = [int(v.at[i, "vm_store_number"]), v.at[i, "city"].upper(), state, v.at[i, "zip"]]
                for j, p in enumerate(PRODUCT_CODES):
                    u = int(w.vm_pos[i, j, t])
                    vals += [u, round(u * C.PRODUCTS[p]["price"], 2), int(w.vm_on_hand[i, j, t])]
                ws.write_row(row, 0, vals)
                row += 1
            sub = [f"{state} Total", "", "", ""]
            for j, p in enumerate(PRODUCT_CODES):
                u = int(w.vm_pos[idx, j, t].sum())
                sub += [u, round(u * C.PRODUCTS[p]["price"], 2), int(w.vm_on_hand[idx, j, t].sum())]
            ws.write_row(row, 0, sub, bold)
            row += 1
            totals_rows += 1
        grand = ["Grand Total", "", "", ""]
        for j, p in enumerate(PRODUCT_CODES):
            u = int(w.vm_pos[:, j, t].sum())
            grand += [u, round(u * C.PRODUCTS[p]["price"], 2), int(w.vm_on_hand[:, j, t].sum())]
        ws.write_row(row, 0, grand, bold)
        totals_rows += 1

        # Receipts: units shipped from ValueMart DCs to stores.
        ws = wb.add_worksheet("Receipts")
        ws.write_row(0, 0, ["Store Nbr", "Item Nbr", "UPC", "Units Received"], bold)
        row = 1
        for j, p in enumerate(PRODUCT_CODES):
            for i in np.flatnonzero(w.vm_receipts[:, j, t]):
                ws.write_row(row, 0, [int(v.at[i, "vm_store_number"]), C.PRODUCTS[p]["sku"], C.PRODUCTS[p]["upc"],
                                      int(w.vm_receipts[i, j, t])])
                row += 1

        # Online: valuemart.com, no store.
        ws = wb.add_worksheet("Online")
        ws.write_row(0, 0, ["Item", "UPC", "Units", "Sales $"], bold)
        for j, p in enumerate(PRODUCT_CODES):
            u = int(w.vm_online[j, t])
            ws.write_row(1 + j, 0, [C.PRODUCTS[p]["description"], C.PRODUCTS[p]["upc"], u, u * C.PRODUCTS[p]["price"]])
            ws.set_column(3, 3, None, money)
        wb.close()
    log.add("merged two-row header", "valuemart", "Store Sales tab", len(WEEK_ENDS))
    log.add("state subtotal and grand total rows mixed in with stores", "valuemart", "Store Sales tab", totals_rows)


# ------------------------------------------------------------------ FreshFields (via Greenline Brokerage)
def write_freshfields(w: World, out: Path, log: IssueLog) -> None:
    f = w.freshfields
    for t, we in enumerate(WEEK_ENDS):
        path = out / "freshfields" / f"FreshFields_Weekly_{we:%Y-%m-%d}.xlsx"
        wb = xlsxwriter.Workbook(str(path))
        bold = wb.add_format({"bold": True})
        ws = wb.add_worksheet("Brightline")
        ws.write(0, 0, f"FreshFields Grocery - Division Sales - Week Ending {we.month}/{we.day}/{we.year}", bold)
        ws.write(1, 0, "Source: Greenline Brokerage")
        ws.write_row(3, 0, ["Division", "Item", "Units", "Dollars"], bold)
        row = 4
        for i, d in enumerate(f.itertuples()):
            for j, p in enumerate(PRODUCT_CODES):
                ws.write_row(row, 0, [d.division_name, C.PRODUCTS[p]["name"].upper(),
                                      int(w.ff_units[i, j, t]), float(w.ff_dollars[i, j, t])])
                row += 1
        wb.close()
    log.add("division totals only, no store detail", "freshfields", "every file", len(WEEK_ENDS) * len(f) * 2)
