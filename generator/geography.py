"""US geography for the synthetic world: states, regions and 3-digit zip prefixes.

ZIP3_RANGES follows the public USPS assignment of 3-digit zip prefixes to states,
simplified to contiguous ranges (a few small exceptions and military/territory
prefixes are left out). It also produces the `zip3_to_state` dbt seed.
"""

from __future__ import annotations

REGION_OF_STATE = {
    "AK": "Pacific", "CA": "Pacific", "HI": "Pacific", "OR": "Pacific", "WA": "Pacific",
    "CO": "Mountain", "ID": "Mountain", "MT": "Mountain", "NV": "Mountain", "UT": "Mountain", "WY": "Mountain",
    "AZ": "Southwest", "NM": "Southwest", "OK": "Southwest", "TX": "Southwest",
    "IA": "Midwest", "IL": "Midwest", "IN": "Midwest", "KS": "Midwest", "MI": "Midwest", "MN": "Midwest",
    "MO": "Midwest", "ND": "Midwest", "NE": "Midwest", "OH": "Midwest", "SD": "Midwest", "WI": "Midwest",
    "AL": "Southeast", "AR": "Southeast", "FL": "Southeast", "GA": "Southeast", "KY": "Southeast",
    "LA": "Southeast", "MS": "Southeast", "NC": "Southeast", "SC": "Southeast", "TN": "Southeast",
    "VA": "Southeast", "WV": "Southeast",
    "CT": "Northeast", "DC": "Northeast", "DE": "Northeast", "MA": "Northeast", "MD": "Northeast",
    "ME": "Northeast", "NH": "Northeast", "NJ": "Northeast", "NY": "Northeast", "PA": "Northeast",
    "RI": "Northeast", "VT": "Northeast",
}

STATE_NAMES = {
    "AK": "Alaska", "AL": "Alabama", "AR": "Arkansas", "AZ": "Arizona", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DC": "District of Columbia", "DE": "Delaware",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "IA": "Iowa", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "MA": "Massachusetts",
    "MD": "Maryland", "ME": "Maine", "MI": "Michigan", "MN": "Minnesota", "MO": "Missouri",
    "MS": "Mississippi", "MT": "Montana", "NC": "North Carolina", "ND": "North Dakota",
    "NE": "Nebraska", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NV": "Nevada",
    "NY": "New York", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee",
    "TX": "Texas", "UT": "Utah", "VA": "Virginia", "VT": "Vermont", "WA": "Washington",
    "WI": "Wisconsin", "WV": "West Virginia", "WY": "Wyoming",
}

# state -> list of inclusive (first, last) 3-digit zip prefix ranges
ZIP3_RANGES = {
    "MA": [(10, 27)], "RI": [(28, 29)], "NH": [(30, 38)], "ME": [(39, 49)], "VT": [(50, 59)],
    "CT": [(60, 69)], "NJ": [(70, 89)], "NY": [(100, 149)], "PA": [(150, 196)], "DE": [(197, 199)],
    "DC": [(200, 200), (202, 205)], "VA": [(201, 201), (220, 246)], "MD": [(206, 219)],
    "WV": [(247, 268)], "NC": [(270, 289)], "SC": [(290, 299)], "GA": [(300, 319), (398, 399)],
    "FL": [(320, 349)], "AL": [(350, 369)], "TN": [(370, 385)], "MS": [(386, 397)],
    "KY": [(400, 427)], "OH": [(430, 459)], "IN": [(460, 479)], "MI": [(480, 499)],
    "IA": [(500, 528)], "WI": [(530, 549)], "MN": [(550, 567)], "SD": [(570, 577)],
    "ND": [(580, 588)], "MT": [(590, 599)], "IL": [(600, 629)], "MO": [(630, 658)],
    "KS": [(660, 679)], "NE": [(680, 693)], "LA": [(700, 714)], "AR": [(716, 729)],
    "OK": [(730, 749)], "TX": [(750, 799), (885, 885)], "CO": [(800, 816)], "WY": [(820, 831)],
    "ID": [(832, 838)], "UT": [(840, 847)], "AZ": [(850, 865)], "NM": [(870, 884)],
    "NV": [(889, 898)], "CA": [(900, 961)], "HI": [(967, 968)], "OR": [(970, 979)],
    "WA": [(980, 994)], "AK": [(995, 999)],
}

REGIONS = ["Pacific", "Mountain", "Southwest", "Midwest", "Southeast", "Northeast"]


def zip3_list(state: str) -> list[str]:
    return [f"{z:03d}" for lo, hi in ZIP3_RANGES[state] for z in range(lo, hi + 1)]


def states_in(region: str) -> list[str]:
    return sorted(s for s, r in REGION_OF_STATE.items() if r == region)


def state_weights(states: list[str]) -> list[float]:
    """Number of zip prefixes as a rough stand-in for population."""
    w = [len(zip3_list(s)) for s in states]
    total = sum(w)
    return [x / total for x in w]


def write_zip3_seed(path: str) -> None:
    rows = sorted((z, s) for s in ZIP3_RANGES for z in zip3_list(s))
    with open(path, "w") as f:
        f.write("zip3,state_code\n")
        for z, s in rows:
            f.write(f"{z},{s}\n")


if __name__ == "__main__":
    write_zip3_seed("transform/seeds/zip3_to_state.csv")
    print("wrote transform/seeds/zip3_to_state.csv")
