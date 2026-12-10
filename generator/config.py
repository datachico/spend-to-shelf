"""Every knob of the synthetic world in one place.

See docs/generator-design.md for what each part means.
"""

from __future__ import annotations

from datetime import date, timedelta

SEED = 42

# ---------------------------------------------------------------- calendar
START = date(2026, 1, 5)  # a Monday
N_WEEKS = 104  # ends Sunday 2 January 2028
N_DAYS = N_WEEKS * 7
END = START + timedelta(days=N_DAYS - 1)

# ---------------------------------------------------------------- products
PRODUCTS = {
    "CD": {
        "name": "ClearDay",
        "description": "ClearDay Non-Drowsy Allergy Relief 30 ct",
        "sku": "BL-CD-30",
        "upc": "850012345612",
        "summit_item": "BLH-CD30",
        "price": 12.99,
        "wholesale": 7.15,
        "base_cstore": 2.6,  # units per store-week at average season
        "base_valuemart": 11.0,
        "base_freshfields": 140.0,  # units per division-week
    },
    "SG": {
        "name": "SteadyGo",
        "description": "SteadyGo Motion Sickness Patch 10 ct",
        "sku": "BL-SG-10",
        "upc": "850012345629",
        "summit_item": "BLH-SG10",
        "price": 9.99,
        "wholesale": 5.40,
        "base_cstore": 1.8,
        "base_valuemart": 8.0,
        "base_freshfields": 95.0,
    },
}
CASE_PACK = 12

# Seasonality: (day of year of peak, width in days, height) bumps on top of a floor.
SEASONALITY = {
    "CD": {"floor": 0.45, "bumps": [(105, 32, 1.35), (258, 18, 0.35)]},  # spring, early autumn
    "SG": {"floor": 0.55, "bumps": [(196, 34, 1.0), (330, 7, 0.35), (356, 9, 0.5)]},  # summer, Thanksgiving, holidays
}

# ---------------------------------------------------------------- stores
REGION_DEMAND = {
    "Pacific": 0.90, "Mountain": 0.95, "Southwest": 1.00,
    "Midwest": 1.08, "Southeast": 1.15, "Northeast": 1.00,
}

# Convenience chains supplied by Summit Distribution: stores per region.
CSTORE_CHAINS = {
    "QuickStop": {"Pacific": 330, "Mountain": 240, "Southwest": 380, "Midwest": 530, "Southeast": 580, "Northeast": 340},
    "FuelCo": {"Pacific": 220, "Mountain": 280, "Southwest": 330, "Midwest": 270},
    "Corner Express": {"Southeast": 600},
    "Independent": {"Pacific": 450, "Mountain": 330, "Southwest": 560, "Midwest": 780, "Southeast": 860, "Northeast": 520},
}
VALUEMART_STORES = {"Pacific": 210, "Mountain": 150, "Southwest": 260, "Midwest": 330, "Southeast": 340, "Northeast": 210}

# Share of stores that open after the start, and that close before the end.
LATE_OPEN_SHARE = 0.12
CLOSE_SHARE = 0.07
# Chance a store skips a reorder it needs that week.
FORGET_PROB = {"QuickStop": 0.12, "FuelCo": 0.15, "Corner Express": 0.15, "Independent": 0.30}

FRESHFIELDS_DIVISIONS = [
    ("Seattle", "WA"), ("Portland", "OR"), ("Sacramento", "CA"), ("Fresno", "CA"), ("Los Angeles", "CA"),
    ("San Diego", "CA"), ("Phoenix", "AZ"), ("Tucson", "AZ"), ("Albuquerque", "NM"), ("Dallas", "TX"),
    ("Houston", "TX"), ("San Antonio", "TX"), ("Oklahoma City", "OK"), ("Denver", "CO"),
    ("Salt Lake City", "UT"), ("Boise", "ID"), ("Las Vegas", "NV"), ("Chicago", "IL"),
    ("Milwaukee", "WI"), ("Minneapolis", "MN"), ("Des Moines", "IA"), ("St. Louis", "MO"),
    ("Kansas City", "KS"), ("Indianapolis", "IN"), ("Columbus", "OH"), ("Detroit", "MI"),
    ("Atlanta", "GA"), ("Charlotte", "NC"), ("Nashville", "TN"), ("Orlando", "FL"), ("Tampa", "FL"),
    ("Miami", "FL"), ("Birmingham", "AL"), ("Richmond", "VA"), ("New Orleans", "LA"),
    ("Boston", "MA"), ("Hartford", "CT"), ("Philadelphia", "PA"), ("Baltimore", "MD"), ("Albany", "NY"),
]

# ---------------------------------------------------------------- the planted effect
# Lift in shelf demand while a chain-targeted campaign runs at full strength, and the
# lag in weeks from spend to reorders (shelf demand moves about two weeks earlier).
INVENTORY_DELAY_WEEKS = 2
PLANTED_EFFECTS = [
    # chain, region, lift, lag to reorders (weeks)
    ("QuickStop", "Southeast", 0.18, 6),
    ("QuickStop", "Midwest", 0.12, 5),
    ("QuickStop", "Pacific", 0.0, 0),
    ("QuickStop", "Northeast", 0.0, 0),
    ("QuickStop", "Southwest", 0.0, 0),
    ("QuickStop", "Mountain", 0.0, 0),
    ("FuelCo", "Southwest", 0.13, 7),
    ("FuelCo", "Mountain", 0.0, 0),
    ("FuelCo", "Pacific", 0.0, 0),
    ("FuelCo", "Midwest", 0.0, 0),
    ("Corner Express", "Southeast", 0.05, 4),
    # ValueMart: POS sales respond within 1-2 weeks, in every region
    *[("ValueMart", r, 0.04, 1) for r in REGION_DEMAND],
]
# Region-wide brand campaigns (Google search, Meta) lift every retailer a little.
BRAND_LIFT = 0.02
BRAND_LAG_WEEKS = 2
# Shopify consumer orders respond to national brand spend.
SHOPIFY_LIFT = 0.15

# ---------------------------------------------------------------- campaigns
PLATFORMS = {
    # cost per click, click-through rate, share of ad clicks that land on Where to Buy
    "google": {"cpc": 1.10, "ctr": 0.042, "wtb_landing": 0.16},
    "meta": {"cpc": 0.82, "ctr": 0.011, "wtb_landing": 0.14},
    "tiktok": {"cpc": 0.70, "ctr": 0.008, "wtb_landing": 0.18},
}
CHAIN_DAILY_BUDGET = (250, 650)
BRAND_DAILY_BUDGET = (120, 380)
TIKTOK_DAILY_BUDGET = (300, 750)
# Flight windows (day of year the flight may start) by product.
FLIGHT_WINDOWS = {"CD": [(35, 110), (225, 245)], "SG": [(130, 190), (310, 325)]}

# ---------------------------------------------------------------- Where to Buy
ORGANIC_SESSIONS_PER_DAY = 420
CLICK_PROB = {"organic": 0.40, "brand": 0.35, "chain": 0.46, "tiktok": 0.06}
TARGET_CHAIN_PREFERENCE = 0.70
SECOND_SEARCH_PROB = 0.20
SECOND_CLICK_PROB = 0.15
DIRECTIONS_SHARE = 0.45

# ---------------------------------------------------------------- Shopify
SHOPIFY_CONSUMER_ORDERS_PER_DAY = 5.4
SHOPIFY_B2B_ORDERS_PER_DAY = 1.35
B2B_DISCOUNT = 0.35

# ---------------------------------------------------------------- data quality issues
ISSUES = {
    "granite_share": 0.33,  # FuelCo stores reported under the parent company name
    "duplicate_store_share": 0.012,  # Summit store IDs appearing twice
    "missing_zip_share": 0.005,
    "malformed_zip_share": 0.008,
    "missing_summit_month": "2026-08",
    "meta_zero_results": (date(2026, 9, 7), date(2026, 10, 18)),  # six weeks
    "wtb_refresh_duplicate_share": 0.08,
    "wtb_malformed_zip_share": 0.01,
    "mapping_missing_share": 0.04,
    "mapping_blank_chain_share": 0.03,
    "mapping_typo_share": 0.03,
}
