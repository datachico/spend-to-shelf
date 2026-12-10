"""Simulate the world day by day and week by week.

The causal chain: ad spend -> clicks -> Where to Buy sessions -> retailer clicks, and
separately ad spend -> (lagged) lift in shelf demand -> store sales -> inventory ->
reorders. Retailer clicks are an observable proxy; the shelf lift is the planted truth.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import config as C
from .geography import REGIONS, STATE_NAMES, state_weights, states_in, zip3_list

PRODUCT_CODES = list(C.PRODUCTS)  # ["CD", "SG"]
DAYS = pd.date_range(C.START, periods=C.N_DAYS, freq="D")
WEEK_OF_DAY = np.arange(C.N_DAYS) // 7
WEEK_STARTS = pd.date_range(C.START, periods=C.N_WEEKS, freq="7D")


# ------------------------------------------------------------------ helpers
def seasonality_daily(product: str) -> np.ndarray:
    spec = C.SEASONALITY[product]
    doy = DAYS.dayofyear.to_numpy()
    s = np.full(C.N_DAYS, spec["floor"], dtype=float)
    for peak, width, height in spec["bumps"]:
        d = np.abs(doy - peak)
        d = np.minimum(d, 365 - d)  # wrap around new year
        s += height * np.exp(-0.5 * (d / width) ** 2)
    return s / s.mean()


def to_weekly(daily: np.ndarray) -> np.ndarray:
    return daily.reshape(C.N_WEEKS, 7).mean(axis=1)


SEASON_D = {p: seasonality_daily(p) for p in PRODUCT_CODES}
SEASON_W = {p: to_weekly(SEASON_D[p]) for p in PRODUCT_CODES}


def lag_kernel(peak: int, width: float = 1.3, length: int = 14) -> np.ndarray:
    k = np.arange(length)
    w = np.exp(-0.5 * ((k - peak) / width) ** 2)
    return w / w.sum()


def apply_lag(x: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    return np.convolve(x, kernel)[: len(x)]


def normalised(x: np.ndarray) -> np.ndarray:
    """Scale spend so a typical flight week reads about 1."""
    nz = x[x > 0]
    if len(nz) == 0:
        return np.zeros_like(x)
    return np.clip(x / np.median(nz), 0, 1.6)


@dataclass
class World:
    cstores: pd.DataFrame
    valuemart: pd.DataFrame
    freshfields: pd.DataFrame
    campaigns: pd.DataFrame
    ad_daily: pd.DataFrame = None
    cstore_orders: np.ndarray = None  # (stores, products, weeks) units ordered
    cstore_sales: np.ndarray = None
    vm_pos: np.ndarray = None
    vm_on_hand: np.ndarray = None
    vm_receipts: np.ndarray = None
    vm_online: np.ndarray = None  # (products, weeks)
    ff_units: np.ndarray = None  # (divisions, products, weeks)
    ff_dollars: np.ndarray = None
    sessions: pd.DataFrame = None
    events: pd.DataFrame = None
    shopify: pd.DataFrame = None
    lift: dict = field(default_factory=dict)


# ------------------------------------------------------------------ ad spend
def simulate_ad_spend(w: World, rng: np.random.Generator) -> None:
    rows = []
    weekday_factor = np.where(DAYS.dayofweek < 5, 1.05, 0.88)
    for c in w.campaigns.itertuples():
        days = (DAYS >= c.start_date) & (DAYS <= c.end_date)
        idx = np.flatnonzero(days)
        spend = c.daily_budget * weekday_factor[idx] * rng.lognormal(0, 0.12, len(idx))
        if isinstance(c.region, str):
            states = states_in(c.region)
            share = rng.dirichlet(np.array(state_weights(states)) * 60, len(idx))
            for j, st in enumerate(states):
                rows.append(pd.DataFrame({"campaign_id": c.campaign_id, "day": idx, "state": st,
                                          "spend": spend * share[:, j]}))
        else:
            rows.append(pd.DataFrame({"campaign_id": c.campaign_id, "day": idx, "state": None, "spend": spend}))
    ad = pd.concat(rows, ignore_index=True)
    ad = ad.merge(w.campaigns[["campaign_id", "platform", "kind", "product", "region", "chain"]], on="campaign_id")

    cpc = ad["platform"].map(lambda p: C.PLATFORMS[p]["cpc"]).to_numpy()
    ctr = ad["platform"].map(lambda p: C.PLATFORMS[p]["ctr"]).to_numpy()
    landing = ad["platform"].map(lambda p: C.PLATFORMS[p]["wtb_landing"]).to_numpy()
    click_p = ad["kind"].map(C.CLICK_PROB).to_numpy()
    ad["spend"] = ad["spend"].round(2)
    ad["clicks"] = rng.poisson(ad["spend"].to_numpy() / cpc * rng.lognormal(0, 0.1, len(ad)))
    ad["impressions"] = np.round(ad["clicks"] / ctr * rng.lognormal(0, 0.15, len(ad))).astype(int)
    # Platforms over-claim Where to Buy conversions (view-through, cross-device).
    ad["conversions"] = rng.binomial(ad["clicks"], np.minimum(1, landing * click_p * 1.35))
    ad["wtb_sessions"] = rng.binomial(ad["clicks"], landing)
    w.ad_daily = ad


# ------------------------------------------------------------------ lift
def build_lift(w: World) -> None:
    """Weekly demand multipliers by (chain, region, product), and Shopify's by day."""
    ad = w.ad_daily.assign(week=WEEK_OF_DAY[w.ad_daily["day"].to_numpy()],
                           chain=w.ad_daily["chain"].fillna(""), region=w.ad_daily["region"].fillna(""))
    weekly = ad.groupby(["kind", "chain", "region", "product", "week"])["spend"].sum()

    def series(kind, chain, region, product):
        out = np.zeros(C.N_WEEKS)
        try:
            s = weekly.loc[(kind, chain, region, product)]
            out[s.index.to_numpy()] = s.to_numpy()
        except KeyError:
            pass
        return out

    effects = {(c, r): (lift, lag) for c, r, lift, lag in C.PLANTED_EFFECTS}
    chains = list(C.CSTORE_CHAINS) + ["ValueMart", "FreshFields"]
    for region in REGIONS:
        for product in PRODUCT_CODES:
            brand = normalised(series("brand", "", region, product))
            brand_lift = C.BRAND_LIFT * apply_lag(brand, lag_kernel(C.BRAND_LAG_WEEKS))
            for chain in chains:
                total = 1.0 + brand_lift
                lift, lag = effects.get((chain, region), (0.0, 0))
                if lift:
                    x = normalised(series("chain", chain, region, product))
                    shelf_lag = max(0, lag - (0 if chain == "ValueMart" else C.INVENTORY_DELAY_WEEKS))
                    total = total + lift * apply_lag(x, lag_kernel(shelf_lag))
                w.lift[(chain, region, product)] = total

    nat = w.ad_daily[w.ad_daily["kind"].isin(["brand", "tiktok"])].groupby("day")["spend"].sum()
    daily = np.zeros(C.N_DAYS)
    daily[nat.index.to_numpy()] = nat.to_numpy()
    w.lift["shopify"] = 1.0 + C.SHOPIFY_LIFT * apply_lag(normalised(daily), lag_kernel(3, 2.0, 14))


def _regional_shocks(rng):
    return {(r, p): rng.lognormal(0, 0.06, C.N_WEEKS) for r in REGIONS for p in PRODUCT_CODES}


# ------------------------------------------------------------------ convenience stores
def simulate_cstores(w: World, rng: np.random.Generator) -> None:
    s = w.cstores
    n, P, T = len(s), len(PRODUCT_CODES), C.N_WEEKS
    shocks = _regional_shocks(rng)
    region_factor = s["region"].map(C.REGION_DEMAND).to_numpy()

    expected = np.zeros((n, P, T))
    multiplier = np.zeros((n, P, T))
    for j, p in enumerate(PRODUCT_CODES):
        expected[:, j, :] = (C.PRODUCTS[p]["base_cstore"] * s["size"].to_numpy() * region_factor)[:, None] * SEASON_W[p][None, :]
        for (chain, region), idx in s.groupby(["chain", "region"]).indices.items():
            multiplier[idx, j, :] = (w.lift[(chain, region, p)] * shocks[(region, p)])[None, :]
    demand = rng.poisson(expected * multiplier * rng.lognormal(0, 0.25, (n, P, T)))

    open_w, close_w = s["open_week"].to_numpy(), s["close_week"].to_numpy()
    forget = s["chain"].map(C.FORGET_PROB).to_numpy()
    stock = np.where(open_w[:, None] == 0, rng.integers(0, 25, (n, P)), 0).astype(float)
    pending = np.zeros((n, P))
    orders = np.zeros((n, P, T), dtype=int)
    sales = np.zeros((n, P, T), dtype=int)
    for t in range(T):
        stock += pending
        pending[:] = 0
        active = ((t >= open_w) & (t < close_w))[:, None]
        opening = (open_w == t) & (t > 0)
        if opening.any():
            initial = C.CASE_PACK * rng.integers(2, 4, (opening.sum(), P))
            orders[opening, :, t] += initial
            stock[opening] += initial
        sold = np.where(active, np.minimum(stock, demand[:, :, t]), 0)
        sales[:, :, t] = sold
        stock -= sold
        nxt = expected[:, :, min(t + 1, T - 1)]
        reorder_point = np.maximum(3, 1.5 * nxt)
        need = active & (stock < reorder_point) & (rng.random((n, P)) > forget[:, None])
        need &= ~opening[:, None]
        qty = np.maximum(1, np.ceil((3 * nxt + reorder_point - stock) / C.CASE_PACK)) * C.CASE_PACK
        orders[:, :, t] += np.where(need, qty, 0).astype(int)
        pending += np.where(need, qty, 0)
    w.cstore_orders, w.cstore_sales = orders, sales


# ------------------------------------------------------------------ ValueMart
def simulate_valuemart(w: World, rng: np.random.Generator) -> None:
    v = w.valuemart
    n, P, T = len(v), len(PRODUCT_CODES), C.N_WEEKS
    shocks = _regional_shocks(rng)
    region_factor = v["region"].map(C.REGION_DEMAND).to_numpy()
    expected = np.zeros((n, P, T))
    mult = np.zeros((n, P, T))
    for j, p in enumerate(PRODUCT_CODES):
        expected[:, j, :] = (C.PRODUCTS[p]["base_valuemart"] * v["size"].to_numpy() * region_factor)[:, None] * SEASON_W[p][None, :]
        for region, idx in v.groupby("region").indices.items():
            mult[idx, j, :] = (w.lift[("ValueMart", region, p)] * shocks[(region, p)])[None, :]
    demand = rng.poisson(expected * mult * rng.lognormal(0, 0.2, (n, P, T)))

    on_hand = np.round(4 * expected[:, :, 0])
    pos = np.zeros((n, P, T), dtype=int)
    oh = np.zeros((n, P, T), dtype=int)
    receipts = np.zeros((n, P, T), dtype=int)
    for t in range(T):
        sold = np.minimum(on_hand, demand[:, :, t])
        on_hand -= sold
        e = expected[:, :, min(t + 1, T - 1)]
        ship = np.where(on_hand < 2 * e, np.ceil((4 * e - on_hand) / 6) * 6, 0)
        on_hand += ship
        pos[:, :, t], oh[:, :, t], receipts[:, :, t] = sold, on_hand, ship
    w.vm_pos, w.vm_on_hand, w.vm_receipts = pos, oh, receipts

    online = np.zeros((P, T), dtype=int)
    for j, p in enumerate(PRODUCT_CODES):
        avg_lift = np.mean([w.lift[("ValueMart", r, p)] for r in REGIONS], axis=0)
        online[j] = rng.poisson(45 * C.PRODUCTS[p]["base_valuemart"] / 10 * SEASON_W[p] * avg_lift)
    w.vm_online = online


# ------------------------------------------------------------------ FreshFields
def simulate_freshfields(w: World, rng: np.random.Generator) -> None:
    f = w.freshfields
    n, P, T = len(f), len(PRODUCT_CODES), C.N_WEEKS
    size = rng.lognormal(0, 0.3, n)
    units = np.zeros((n, P, T), dtype=int)
    dollars = np.zeros((n, P, T))
    for i, row in enumerate(f.itertuples()):
        for j, p in enumerate(PRODUCT_CODES):
            lam = (C.PRODUCTS[p]["base_freshfields"] * size[i] * C.REGION_DEMAND[row.region]
                   * SEASON_W[p] * w.lift[("FreshFields", row.region, p)] * rng.lognormal(0, 0.1, T))
            units[i, j] = rng.poisson(lam)
            dollars[i, j] = np.round(units[i, j] * C.PRODUCTS[p]["price"] * rng.uniform(0.9, 1.0, T), 2)
    w.ff_units, w.ff_dollars = units, dollars


# ------------------------------------------------------------------ Where to Buy
def _random_zips(rng, states: np.ndarray) -> np.ndarray:
    out = np.empty(len(states), dtype=object)
    for st in np.unique(states):
        idx = np.flatnonzero(states == st)
        z3 = np.array(zip3_list(st))[rng.integers(0, len(zip3_list(st)), len(idx))]
        tail = rng.integers(0, 100, len(idx))
        out[idx] = [f"{a}{b:02d}" for a, b in zip(z3, tail)]
    return out


def simulate_where_to_buy(w: World, rng: np.random.Generator) -> None:
    all_states = sorted(STATE_NAMES)
    nat_weights = np.array(state_weights(all_states))

    # Ad-driven sessions, one row per session.
    ad = w.ad_daily[w.ad_daily["wtb_sessions"] > 0]
    rep = np.repeat(np.arange(len(ad)), ad["wtb_sessions"].to_numpy())
    a = ad.iloc[rep]
    ad_sess = pd.DataFrame({
        "day": a["day"].to_numpy(), "state": a["state"].to_numpy(), "kind": a["kind"].to_numpy(),
        "utm_source": a["platform"].to_numpy(), "utm_campaign": a["campaign_id"].to_numpy(),
        "target_chain": a["chain"].to_numpy(),
    })
    missing = ad_sess["state"].isna().to_numpy()
    ad_sess.loc[missing, "state"] = rng.choice(all_states, missing.sum(), p=nat_weights)

    # Organic sessions.
    season = (SEASON_D["CD"] + SEASON_D["SG"]) / 2
    per_day = rng.poisson(C.ORGANIC_SESSIONS_PER_DAY * season)
    org = pd.DataFrame({
        "day": np.repeat(np.arange(C.N_DAYS), per_day), "kind": "organic",
        "utm_source": None, "utm_campaign": None, "target_chain": None,
    })
    org["state"] = rng.choice(all_states, len(org), p=nat_weights)
    sess = pd.concat([ad_sess, org[ad_sess.columns]], ignore_index=True)
    sess = sess.sort_values("day", kind="stable").reset_index(drop=True)
    n = len(sess)
    sess["session_id"] = [f"{x:016x}" for x in rng.integers(0, 2**62, n)]
    hours = rng.choice(24, n, p=_diurnal())
    sess["start_ts"] = (DAYS[sess["day"].to_numpy()] + pd.to_timedelta(hours + 5, unit="h")
                        + pd.to_timedelta(rng.integers(0, 3600, n), unit="s"))
    w.sessions = sess

    # Store locator: c-stores (by Summit number) and ValueMart stores.
    cs = w.cstores
    locator = pd.concat([
        pd.DataFrame({"store_id": cs["summit_store_number"].astype(str), "state": cs["state"],
                      "chain": cs["chain"],
                      "retailer": np.where(cs["chain"] == "Independent", cs["store_name"], cs["chain"])}),
        pd.DataFrame({"store_id": "VM" + w.valuemart["vm_store_number"].map("{:04d}".format),
                      "state": w.valuemart["state"], "chain": "ValueMart", "retailer": "ValueMart"}),
    ], ignore_index=True)
    by_state = locator.groupby("state").indices
    by_state_chain = locator.groupby(["state", "chain"]).indices

    events = []
    # First search for every session, a second one for some.
    for which, mask in (("first", np.ones(n, bool)), ("second", rng.random(n) < C.SECOND_SEARCH_PROB)):
        s = sess[mask]
        events.append(pd.DataFrame({
            "session_id": s["session_id"].to_numpy(),
            "event_ts": s["start_ts"].to_numpy() + pd.to_timedelta(0 if which == "first" else rng.integers(20, 180, len(s)), unit="s"),
            "event_type": "search", "search_zip": _random_zips(rng, s["state"].to_numpy()),
            "store_id": None, "retailer": None, "_state": s["state"].to_numpy(),
            "utm_source": s["utm_source"].to_numpy(), "utm_campaign": s["utm_campaign"].to_numpy(),
        }))
    searches = pd.concat(events, ignore_index=True)

    # Clicks to a store (retailer site or directions).
    p_click = sess["kind"].map(C.CLICK_PROB).to_numpy()
    n_clicks = (rng.random(n) < p_click).astype(int)
    n_clicks += (n_clicks == 1) & (rng.random(n) < C.SECOND_CLICK_PROB)
    rep = np.repeat(np.arange(n), n_clicks)
    c = sess.iloc[rep].reset_index(drop=True)
    store_idx = np.empty(len(c), dtype=int)
    prefer = (c["kind"].to_numpy() == "chain") & (rng.random(len(c)) < C.TARGET_CHAIN_PREFERENCE)
    for i, (st, chain, pref) in enumerate(zip(c["state"], c["target_chain"], prefer)):
        pool = by_state_chain.get((st, chain)) if pref else None
        if pool is None or len(pool) == 0:
            pool = by_state[st]
        store_idx[i] = pool[rng.integers(0, len(pool))]
    loc = locator.iloc[store_idx]
    clicks = pd.DataFrame({
        "session_id": c["session_id"].to_numpy(),
        "event_ts": c["start_ts"].to_numpy() + pd.to_timedelta(rng.integers(30, 400, len(c)), unit="s"),
        "event_type": np.where(rng.random(len(c)) < C.DIRECTIONS_SHARE, "directions_click", "retailer_click"),
        "search_zip": None, "store_id": loc["store_id"].to_numpy(), "retailer": loc["retailer"].to_numpy(),
        "_state": c["state"].to_numpy(),
        "utm_source": c["utm_source"].to_numpy(), "utm_campaign": c["utm_campaign"].to_numpy(),
    })
    w.events = pd.concat([searches, clicks], ignore_index=True)


def _diurnal() -> np.ndarray:
    h = np.arange(24)
    w = 0.15 + np.exp(-0.5 * ((h - 13) / 4.0) ** 2) + 0.6 * np.exp(-0.5 * ((h - 19.5) / 2.0) ** 2)
    w[h < 6] = 0.05
    return w / w.sum()


# ------------------------------------------------------------------ Shopify
CLINIC_WORDS = ["Lakeside", "Riverside", "Main Street", "Valley", "Summit", "Harbor", "Oak Park",
                "Northside", "Pine Ridge", "Cedar", "Bayview", "Hillcrest", "Meadow", "Unity", "Westgate"]
CLINIC_TYPES = ["Family Clinic", "Pharmacy", "Travel Clinic", "Urgent Care", "Health Center", "Apothecary"]


def simulate_shopify(w: World, rng: np.random.Generator) -> None:
    all_states = sorted(STATE_NAMES)
    nat_weights = np.array(state_weights(all_states))
    season = (SEASON_D["CD"] + SEASON_D["SG"]) / 2
    consumer_per_day = rng.poisson(C.SHOPIFY_CONSUMER_ORDERS_PER_DAY * season * w.lift["shopify"])
    weekday = DAYS.dayofweek.to_numpy() < 5
    b2b_per_day = rng.poisson(C.SHOPIFY_B2B_ORDERS_PER_DAY * np.where(weekday, 1.35, 0.15))

    n_customers = 3600
    cust_state = rng.choice(all_states, n_customers, p=nat_weights)
    cust_zip = _random_zips(rng, cust_state)
    clinics = pd.DataFrame({
        "name": [f"{a} {b}" for a, b in zip(rng.choice(CLINIC_WORDS, 140), rng.choice(CLINIC_TYPES, 140))],
        "state": rng.choice(all_states, 140, p=nat_weights),
    }).drop_duplicates("name").reset_index(drop=True)
    clinics["zip"] = _random_zips(rng, clinics["state"].to_numpy())
    clinics["email"] = [f"orders@{n.lower().replace(' ', '')}.example.org" for n in clinics["name"]]

    orders = []
    for kind, counts in (("consumer", consumer_per_day), ("b2b", b2b_per_day)):
        days = np.repeat(np.arange(C.N_DAYS), counts)
        for d in days:
            orders.append((kind, d))
    rng.shuffle(orders)
    orders.sort(key=lambda o: o[1])

    lines = []
    for k, (kind, d) in enumerate(orders):
        ts = DAYS[d] + pd.Timedelta(seconds=int(rng.integers(6 * 3600, 23 * 3600)))
        cd_share = SEASON_D["CD"][d] / (SEASON_D["CD"][d] + SEASON_D["SG"][d])
        if kind == "consumer":
            ci = int(rng.integers(0, n_customers))
            email, state, zip_ = f"customer{ci + 1:05d}@example.com", cust_state[ci], cust_zip[ci]
            products = ["CD", "SG"] if rng.random() < 0.22 else (["CD"] if rng.random() < cd_share else ["SG"])
            qtys = [int(rng.choice([1, 2, 3], p=[0.7, 0.22, 0.08])) for _ in products]
            discount_code = str(rng.choice(["SPRING15", "TRAVEL10", "WELCOME10"])) if rng.random() < 0.1 else ""
            tags, source, disc_rate = "", "web", 0.0
        else:
            cl = clinics.iloc[int(rng.integers(0, len(clinics)))]
            email, state, zip_ = cl["email"], cl["state"], cl["zip"]
            products = ["CD", "SG"] if rng.random() < 0.6 else (["CD"] if rng.random() < cd_share else ["SG"])
            qtys = [int(rng.choice([24, 36, 48, 72, 96, 120, 144, 240])) for _ in products]
            discount_code = ""
            tags = "wholesale, " + ("pharmacy" if "Pharmacy" in cl["name"] or "Apothecary" in cl["name"] else "clinic")
            source, disc_rate = "shopify_draft_order", C.B2B_DISCOUNT
        for p, q in zip(products, qtys):
            price = round(C.PRODUCTS[p]["price"] * (1 - disc_rate), 2)
            lines.append({"order_no": 1001 + k, "kind": kind, "created_at": ts, "email": email,
                          "state": state, "zip": zip_, "product": p, "quantity": q, "price": price,
                          "discount_code": discount_code, "tags": tags, "source": source})
    w.shopify = pd.DataFrame(lines)


# ------------------------------------------------------------------ all
def run(w: World, rng: np.random.Generator) -> World:
    simulate_ad_spend(w, rng)
    build_lift(w)
    simulate_cstores(w, rng)
    simulate_valuemart(w, rng)
    simulate_freshfields(w, rng)
    simulate_where_to_buy(w, rng)
    simulate_shopify(w, rng)
    return w
