"""The fixed parts of the world: stores, FreshFields divisions and ad campaigns."""

from __future__ import annotations

from datetime import timedelta

import numpy as np
import pandas as pd

from . import config as C
from .geography import REGION_OF_STATE, REGIONS, state_weights, states_in, zip3_list

STREETS = [
    "Main", "Oak", "Maple", "Cedar", "Pine", "Elm", "Washington", "Lake", "Hill", "Park",
    "Church", "Market", "Highland", "Center", "Mill", "River", "Franklin", "Jefferson",
    "Lincoln", "Madison", "Jackson", "Spring", "Union", "Broad", "Walnut", "Chestnut",
    "Airport", "College", "Industrial", "Railroad",
]
STREET_TYPES = ["St", "Ave", "Rd", "Blvd", "Dr", "Hwy", "Pkwy", "Ln"]
TOWNS = [
    "Springfield", "Franklin", "Greenville", "Clinton", "Fairview", "Salem", "Madison",
    "Georgetown", "Arlington", "Ashland", "Marion", "Oxford", "Jackson", "Burlington",
    "Manchester", "Milton", "Newport", "Riverside", "Centerville", "Lebanon", "Bristol",
    "Dayton", "Auburn", "Hudson", "Kingston", "Dover", "Mount Vernon", "Oakland", "Winchester",
    "Lexington", "Columbia", "Glendale", "Hamilton", "Chester", "Monroe", "Plymouth",
]
INDEPENDENT_NAMES = [
    "{town} Market", "{street} Street Mart", "{town} Food Store", "Quick Mart", "Corner Market",
    "{town} Gas & Go", "Sunrise Market", "{street} Express", "Family Food Mart", "Village Market",
    "{town} Mini Mart", "Hometown Market", "{street} Fuel Stop", "Star Market", "Lucky Mart",
]


def _addresses(rng: np.random.Generator, n: int) -> list[str]:
    nums = rng.integers(10, 9900, n)
    streets = rng.choice(STREETS, n)
    types = rng.choice(STREET_TYPES, n)
    return [f"{a} {b} {c}" for a, b, c in zip(nums, streets, types)]


def _place(rng: np.random.Generator, region: str, n: int) -> tuple[list[str], list[str]]:
    """States and 5-digit zips for n locations in a region."""
    states = states_in(region)
    picked = rng.choice(states, n, p=state_weights(states))
    zips = []
    for s in picked:
        z3 = rng.choice(zip3_list(s))
        zips.append(f"{z3}{rng.integers(0, 100):02d}")
    return list(picked), zips


def _lifetimes(rng: np.random.Generator, n: int) -> tuple[np.ndarray, np.ndarray]:
    open_week = np.zeros(n, dtype=int)
    late = rng.random(n) < C.LATE_OPEN_SHARE
    open_week[late] = rng.integers(4, C.N_WEEKS - 12, late.sum())
    close_week = np.full(n, C.N_WEEKS, dtype=int)
    closes = rng.random(n) < C.CLOSE_SHARE
    close_week[closes] = np.minimum(
        C.N_WEEKS, open_week[closes] + rng.integers(16, C.N_WEEKS, closes.sum())
    )
    return open_week, close_week


def build_cstores(rng: np.random.Generator) -> pd.DataFrame:
    frames = []
    for chain, by_region in C.CSTORE_CHAINS.items():
        for region, n in by_region.items():
            states, zips = _place(rng, region, n)
            frames.append(pd.DataFrame({"chain": chain, "region": region, "state": states, "zip": zips}))
    df = pd.concat(frames, ignore_index=True)
    n = len(df)
    df = df.sample(frac=1.0, random_state=int(rng.integers(1 << 31))).reset_index(drop=True)

    df["summit_store_number"] = rng.choice(np.arange(100000, 999999), n, replace=False)
    df["address"] = _addresses(rng, n)
    df["city"] = rng.choice(TOWNS, n)
    df["size"] = rng.lognormal(0.0, 0.35, n)
    df["open_week"], df["close_week"] = _lifetimes(rng, n)

    chain_numbers = rng.choice(np.arange(1000, 9999), n, replace=False)
    names = []
    for chain, num, city, addr in zip(df["chain"], chain_numbers, df["city"], df["address"]):
        if chain == "Independent":
            street = addr.split(" ")[1]
            names.append(str(rng.choice(INDEPENDENT_NAMES)).format(town=city, street=street))
        else:
            names.append(f"{chain} #{num}")
    df["store_name"] = names
    df["chain_store_number"] = chain_numbers
    df["store_key"] = np.arange(n)
    return df


def build_valuemart(rng: np.random.Generator) -> pd.DataFrame:
    frames = []
    for region, n in C.VALUEMART_STORES.items():
        states, zips = _place(rng, region, n)
        frames.append(pd.DataFrame({"region": region, "state": states, "zip": zips}))
    df = pd.concat(frames, ignore_index=True)
    n = len(df)
    df["vm_store_number"] = rng.choice(np.arange(100, 9999), n, replace=False)
    df["city"] = rng.choice(TOWNS, n)
    df["size"] = rng.lognormal(0.0, 0.25, n)
    df["chain"] = "ValueMart"
    return df.sort_values("vm_store_number").reset_index(drop=True)


def build_freshfields() -> pd.DataFrame:
    rows = [
        {"division_code": f"D{i + 11:02d}", "division_name": f"{city} Division", "state": st,
         "region": REGION_OF_STATE[st]}
        for i, (city, st) in enumerate(C.FRESHFIELDS_DIVISIONS)
    ]
    return pd.DataFrame(rows)


def _flight(rng: np.random.Generator, year: int, window: tuple[int, int], weeks: tuple[int, int]):
    start_doy = int(rng.integers(window[0], window[1]))
    start = pd.Timestamp(year, 1, 1) + timedelta(days=start_doy - 1)
    length = int(rng.integers(weeks[0], weeks[1] + 1)) * 7
    end = start + timedelta(days=length - 1)
    return start, end


def build_campaigns(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    start, end = pd.Timestamp(C.START), pd.Timestamp(C.END)
    years = [2026, 2027]

    def add(platform, kind, product, region, chain, fstart, fend, budget):
        fstart, fend = max(fstart, start), min(fend, end)
        if fend <= fstart:
            return
        season = "Q" + str((fstart.month - 1) // 3 + 1)
        plat = {"google": "GG", "meta": "META", "tiktok": "TT"}[platform]
        target = chain.replace(" ", "") if chain else "Brand"
        geo = region or "National"
        rows.append({
            "platform": platform, "kind": kind, "product": product, "region": region, "chain": chain,
            "start_date": fstart.normalize(), "end_date": fend.normalize(), "daily_budget": round(budget, 2),
            "campaign_name": f"BL_{plat}_{C.PRODUCTS[product]['name']}_{target}_{geo}_{fstart.year}{season}",
        })

    # Chain-targeted campaigns: one or two flights per (chain, region, product, season, year).
    segments = [(c, r) for c, by in C.CSTORE_CHAINS.items() if c != "Independent" for r in by]
    segments += [("ValueMart", r) for r in REGIONS]
    for chain, region in segments:
        for year in years:
            for product, windows in C.FLIGHT_WINDOWS.items():
                for i, window in enumerate(windows):
                    if i > 0 and rng.random() < 0.6:
                        continue  # the secondary season gets a flight less often
                    for _ in range(1 if rng.random() < 0.7 else 2):
                        fstart, fend = _flight(rng, year, window, (3, 7))
                        platforms = ["google", "meta"] if rng.random() < 0.3 else [str(rng.choice(["google", "meta"]))]
                        for p in platforms:
                            add(p, "chain", product, region, chain, fstart, fend, rng.uniform(*C.CHAIN_DAILY_BUDGET))

    # Brand campaigns by region: Google search and Meta, through each product's main season.
    for region in REGIONS:
        for year in years:
            for product, windows in C.FLIGHT_WINDOWS.items():
                for p in ["google", "meta"]:
                    if p == "meta" and rng.random() < 0.35:
                        continue
                    fstart, fend = _flight(rng, year, (windows[0][0] - 20, windows[0][0]), (8, 14))
                    add(p, "brand", product, region, None, fstart, fend, rng.uniform(*C.BRAND_DAILY_BUDGET))

    # TikTok: national, irregular.
    for year in years:
        for product, windows in C.FLIGHT_WINDOWS.items():
            for _ in range(2):
                fstart, fend = _flight(rng, year, windows[0], (2, 5))
                add("tiktok", "tiktok", product, None, None, fstart, fend, rng.uniform(*C.TIKTOK_DAILY_BUDGET))

    df = pd.DataFrame(rows).sort_values(["start_date", "campaign_name"]).reset_index(drop=True)
    # Platform-style IDs.
    ids = {
        "google": lambda: str(int(rng.integers(10**9, 10**10))),
        "meta": lambda: "1202" + str(int(rng.integers(10**13, 10**14))),
        "tiktok": lambda: "17" + str(int(rng.integers(10**16, 10**17))),
    }
    df["campaign_id"] = [ids[p]() for p in df["platform"]]
    # Disambiguate repeated names (two flights in one quarter).
    dup = df.groupby("campaign_name").cumcount()
    df.loc[dup > 0, "campaign_name"] += "_" + (dup[dup > 0] + 1).astype(str)
    return df
