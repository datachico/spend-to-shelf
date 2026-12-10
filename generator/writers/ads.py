"""Google Ads, Meta Ads and TikTok Ads exports, each in its own shape."""

from __future__ import annotations

import csv
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from .. import config as C
from ..geography import STATE_NAMES
from ..issues import IssueLog
from ..simulate import DAYS, World


def _with_names(w: World, platform: str) -> pd.DataFrame:
    ad = w.ad_daily[w.ad_daily["platform"] == platform]
    ad = ad.merge(w.campaigns[["campaign_id", "campaign_name"]], on="campaign_id")
    ad = ad.assign(date=DAYS[ad["day"].to_numpy()])
    return ad.sort_values(["date", "campaign_name", "state"]).reset_index(drop=True)


def _months():
    return pd.period_range(C.START, C.END, freq="M")


def write_google(w: World, out: Path, log: IssueLog) -> None:
    folder = out / "google_ads"
    ad = _with_names(w, "google")
    for month in _months():
        m = ad[ad["date"].dt.to_period("M") == month]
        first, last = month.start_time, month.end_time
        path = folder / f"campaign_geo_{month}.csv"
        with open(path, "w", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(["Campaign report"])
            wr.writerow([f"{first:%B} {first.day}, {first.year} - {last:%B} {last.day}, {last.year}"])
            wr.writerow(["Day", "Campaign", "Campaign ID", "Region", "Currency code", "Cost", "Impr.", "Clicks", "Conversions"])
            for r in m.itertuples():
                wr.writerow([f"{r.date:%Y-%m-%d}", r.campaign_name, r.campaign_id, STATE_NAMES[r.state], "USD",
                             f"{r.spend:,.2f}", f"{r.impressions:,}", f"{r.clicks:,}", f"{r.conversions:.2f}"])
            wr.writerow(["Total: Account", "", "", "", "USD", f"{m['spend'].sum():,.2f}",
                         f"{m['impressions'].sum():,}", f"{m['clicks'].sum():,}", f"{m['conversions'].sum():.2f}"])
    log.add("report title lines above the header", "google_ads", "every file", 2 * len(_months()))
    log.add("totals row at the bottom of each file", "google_ads", "every file", len(_months()))
    log.add("numbers formatted with thousands separators", "google_ads", "Cost, Impr., Clicks", len(ad))


def write_meta(w: World, out: Path, log: IssueLog) -> None:
    folder = out / "meta_ads"
    ad = _with_names(w, "meta").copy()
    z0, z1 = (pd.Timestamp(d) for d in C.ISSUES["meta_zero_results"])
    zero = (ad["date"] >= z0) & (ad["date"] <= z1)
    ad.loc[zero, "conversions"] = 0
    log.add("conversion column reads zero for six weeks", "meta_ads", f"Results, {z0:%Y-%m-%d} to {z1:%Y-%m-%d}",
            int(zero.sum()), "pixel event renamed on the website; Meta stopped counting")
    for month in _months():
        m = ad[ad["date"].dt.to_period("M") == month]
        rows = pd.DataFrame({
            "Reporting starts": m["date"].dt.strftime("%Y-%m-%d"),
            "Reporting ends": m["date"].dt.strftime("%Y-%m-%d"),
            "Campaign name": m["campaign_name"],
            "Campaign ID": m["campaign_id"],
            "Region": m["state"].map(STATE_NAMES),
            "Amount spent (USD)": m["spend"].round(2),
            "Impressions": m["impressions"],
            "Link clicks": m["clicks"],
            "Results": m["conversions"],
            "Result indicator": "offsite_conversion.fb_pixel_custom.where_to_buy_click",
            "Cost per result": np.where(m["conversions"] > 0, (m["spend"] / m["conversions"].clip(lower=1)).round(2), np.nan),
        })
        rows.to_csv(folder / f"meta_campaigns_{month}.csv", index=False)


def write_tiktok(w: World, out: Path, log: IssueLog, rng: np.random.Generator) -> None:
    folder = out / "tiktok_ads"
    ad = _with_names(w, "tiktok")
    # Downloaded by hand now and then; each download overlaps the previous one.
    downloads, d = [], pd.Timestamp(C.START) + timedelta(days=int(rng.integers(30, 50)))
    while d <= pd.Timestamp(C.END) + timedelta(days=1):
        downloads.append(d)
        d += timedelta(days=int(rng.integers(21, 57)))
    downloads.append(pd.Timestamp(C.END) + timedelta(days=3))
    prev_end = pd.Timestamp(C.START)
    overlap_rows = 0
    for dl in downloads:
        start = max(pd.Timestamp(C.START), prev_end - timedelta(days=int(rng.integers(3, 11))))
        end = min(dl - timedelta(days=1), pd.Timestamp(C.END))
        m = ad[(ad["date"] >= start) & (ad["date"] <= end)].copy()
        overlap = m["date"] < prev_end
        overlap_rows += int(overlap.sum())
        # Later downloads restate some recent conversions.
        restate = overlap & (rng.random(len(m)) < 0.15)
        m.loc[restate, "conversions"] += rng.integers(1, 3, int(restate.sum()))
        prev_end = end + timedelta(days=1)
        if m.empty:
            continue
        pd.DataFrame({
            "Campaign name": m["campaign_name"], "Campaign ID": m["campaign_id"],
            "Date": m["date"].dt.strftime("%d/%m/%Y"), "Cost": m["spend"].round(2),
            "Impressions": m["impressions"], "Clicks": m["clicks"], "Conversions": m["conversions"],
        }).to_csv(folder / f"tiktok_export_{dl:%Y-%m-%d}.csv", index=False)
    log.add("downloads overlap, so the same campaign-days appear in two files", "tiktok_ads",
            "consecutive export files", overlap_rows, "later file restates some conversions; it should win")
    log.add("day-first dates (DD/MM/YYYY)", "tiktok_ads", "Date", len(ad))
    log.add("no geography", "tiktok_ads", "all files", len(ad), "spend can only be allocated nationally")
