"""Where to Buy events (Parquet) and the Shopify orders export (CSV)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .. import config as C
from ..issues import IssueLog
from ..simulate import World


def write_where_to_buy(w: World, out: Path, log: IssueLog, rng: np.random.Generator) -> None:
    ev = w.events.copy()

    # Page refreshes re-send the same event a second or two later.
    is_click = ev["event_type"] != "search"
    share = np.where(is_click, C.ISSUES["wtb_refresh_duplicate_share"], 0.03)
    dup = ev[rng.random(len(ev)) < share].copy()
    dup["event_ts"] = dup["event_ts"] + pd.to_timedelta(rng.integers(1, 5, len(dup)), unit="s")
    log.add("duplicate events from page refreshes", "where_to_buy", "event log", len(dup),
            f"{int((dup['event_type'] != 'search').sum())} clicks, {int((dup['event_type'] == 'search').sum())} searches")
    ev = pd.concat([ev, dup], ignore_index=True)

    # Shoppers type zip codes badly.
    searches = np.flatnonzero(ev["event_type"].to_numpy() == "search")
    bad = rng.choice(searches, int(len(searches) * C.ISSUES["wtb_malformed_zip_share"]), replace=False)
    good = ev.loc[bad, "search_zip"].astype(str).to_numpy()
    kinds = rng.integers(0, 4, len(bad))
    ev.loc[bad, "search_zip"] = [
        z[:4] if k == 0 else z + str(rng.integers(0, 10)) if k == 1 else z[:3] + "O" + z[4:] if k == 2 else ""
        for z, k in zip(good, kinds)
    ]
    log.add("malformed or empty search zips", "where_to_buy", "search_zip", len(bad),
            "truncated, extra digit, letter O for zero, or empty")

    ev = ev.sort_values("event_ts", kind="stable").reset_index(drop=True)
    ev["event_id"] = [f"{x:016x}" for x in rng.integers(0, 2**62, len(ev))]
    medium = ev["utm_source"].map({"google": "cpc", "meta": "paid_social", "tiktok": "paid_social"})
    table = pd.DataFrame({
        "event_id": ev["event_id"], "session_id": ev["session_id"],
        "event_ts": ev["event_ts"].astype("datetime64[ms]"), "event_type": ev["event_type"],
        "page_path": "/where-to-buy", "search_zip": ev["search_zip"], "store_id": ev["store_id"],
        "retailer": ev["retailer"], "utm_source": ev["utm_source"], "utm_medium": medium,
        "utm_campaign": ev["utm_campaign"],
    })
    month = table["event_ts"].dt.to_period("M")
    for m, part in table.groupby(month):
        part.to_parquet(out / "where_to_buy" / f"events_{m}.parquet", index=False)


def write_shopify(w: World, out: Path, log: IssueLog, rng: np.random.Generator) -> None:
    lines = w.shopify.copy()
    lines["line_total"] = lines["quantity"] * lines["price"]
    orders = lines.groupby("order_no").agg(
        subtotal=("line_total", "sum"), kind=("kind", "first"), code=("discount_code", "first"))
    orders["discount"] = np.where(orders["code"] != "", (orders["subtotal"] * 0.12).round(2), 0.0)
    net = orders["subtotal"] - orders["discount"]
    orders["shipping"] = np.where((orders["kind"] == "consumer") & (net < 35), 5.95, 0.0)
    orders["taxes"] = np.where(orders["kind"] == "consumer", (net * 0.07).round(2), 0.0)
    orders["total"] = (net + orders["shipping"] + orders["taxes"]).round(2)
    orders["financial"] = rng.choice(["paid", "refunded", "partially_refunded"], len(orders), p=[0.97, 0.02, 0.01])
    last_day = lines["created_at"].max().normalize()
    lines = lines.merge(orders, left_on="order_no", right_index=True, suffixes=("", "_o"))

    first = ~lines.duplicated("order_no")
    ts = lines["created_at"].dt.strftime("%Y-%m-%d %H:%M:%S -0500")
    paid = (lines["created_at"] + pd.Timedelta(seconds=7)).dt.strftime("%Y-%m-%d %H:%M:%S -0500")
    fulfilled = np.where(lines["created_at"] >= last_day - pd.Timedelta(days=2), "unfulfilled", "fulfilled")

    def order_level(values):
        return np.where(first, values, "")

    export = pd.DataFrame({
        "Name": "#" + lines["order_no"].astype(str),
        "Email": lines["email"],
        "Financial Status": order_level(lines["financial"]),
        "Paid at": order_level(paid),
        "Fulfillment Status": order_level(fulfilled),
        "Currency": order_level("USD"),
        "Subtotal": order_level(lines["subtotal"].round(2).astype(str)),
        "Shipping": order_level(lines["shipping"].round(2).astype(str)),
        "Taxes": order_level(lines["taxes"].round(2).astype(str)),
        "Total": order_level(lines["total"].round(2).astype(str)),
        "Discount Code": order_level(lines["code"]),
        "Discount Amount": order_level(lines["discount"].round(2).astype(str)),
        "Created at": ts,
        "Lineitem quantity": lines["quantity"],
        "Lineitem name": lines["product"].map(lambda p: C.PRODUCTS[p]["description"]),
        "Lineitem price": lines["price"].round(2),
        "Lineitem sku": lines["product"].map(lambda p: C.PRODUCTS[p]["sku"]),
        "Shipping Zip": order_level(lines["zip"]),
        "Shipping Province": order_level(lines["state"]),
        "Shipping Country": order_level("US"),
        "Tags": order_level(lines["tags"]),
        "Source": order_level(lines["source"]),
    })
    export.to_csv(out / "shopify" / "orders_export.csv", index=False)
    log.add("order-level fields filled only on an order's first line", "shopify", "orders_export.csv",
            int((~first).sum()), "Shopify's standard export shape")
