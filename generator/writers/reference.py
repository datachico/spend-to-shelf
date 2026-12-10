"""The hand-kept store mapping sheet, the answer key (truth/) and samples/."""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from .. import config as C
from ..issues import IssueLog
from ..simulate import World

TYPOS = {
    "QuickStop": ["Quick Stop", "QuikStop", "quickstop", "QuickStop ", "Quickstop"],
    "FuelCo": ["Fuel Co", "Fuelco", "FUELCO", "FuelCo."],
    "Corner Express": ["Corner Exp.", "Corner Express ", "CornerExpress"],
    "Independent": ["Indep", "IND", "independent"],
}
BU_VARIANTS = {"Southeast": ["SE", "S.E."], "Midwest": ["Mid-West", "MW"], "Northeast": ["NE"],
               "Southwest": ["SW"], "Mountain": ["Mtn"], "Pacific": ["PAC"]}


def write_mapping(w: World, out: Path, log: IssueLog, rng: np.random.Generator) -> None:
    s = w.cstores
    n = len(s)
    keep = rng.random(n) >= C.ISSUES["mapping_missing_share"]
    m = s[keep].copy()
    log.add("stores missing from the mapping sheet", "mapping", "store_chain_mapping.csv", int((~keep).sum()))

    chain = m["chain"].astype(object).to_numpy().copy()
    typo = rng.random(len(m)) < C.ISSUES["mapping_typo_share"]
    chain[typo] = [str(rng.choice(TYPOS[c])) for c in chain[typo]]
    blank = (~typo) & (rng.random(len(m)) < C.ISSUES["mapping_blank_chain_share"])
    chain[blank] = ""
    log.add("typos and inconsistent spelling of chain names", "mapping", "Chain", int(typo.sum()))
    log.add("blank chain", "mapping", "Chain", int(blank.sum()))

    bu = np.where(m["chain"] == "QuickStop", m["region"], "").astype(object)
    variant = (bu != "") & (rng.random(len(m)) < 0.06)
    bu[variant] = [str(rng.choice(BU_VARIANTS[r])) for r in bu[variant]]
    log.add("abbreviated business unit names", "mapping", "Business Unit", int(variant.sum()))

    notes = np.full(len(m), "", dtype=object)
    granite_note = (m["chain"] == "FuelCo").to_numpy() & (rng.random(len(m)) < 0.2)
    notes[granite_note] = "shows as Granite on Summit file"
    notes[(m["close_week"] < C.N_WEEKS).to_numpy() & (rng.random(len(m)) < 0.5)] = "closed?"

    sheet = pd.DataFrame({
        "Store #": m["summit_store_number"], "Store Name": m["store_name"], "Chain": chain,
        "Business Unit": bu, "State": m["state"], "Zip": m["zip"], "Notes": notes,
    }).sample(frac=1.0, random_state=int(rng.integers(1 << 31)))
    sheet = sheet.sort_values(["Chain", "State"], key=lambda c: c.str.lower(), kind="stable")
    sheet.to_csv(out / "mapping" / "store_chain_mapping.csv", index=False)

    divisions = w.freshfields.rename(columns={"division_code": "Division Code", "division_name": "Division",
                                              "state": "State"})[["Division Code", "Division", "State"]]
    divisions.to_csv(out / "mapping" / "freshfields_divisions.csv", index=False)


def write_truth(w: World, truth: Path, log: IssueLog) -> None:
    truth.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(C.PLANTED_EFFECTS, columns=["chain", "region", "lift", "lag_weeks_to_reorders"]).to_csv(
        truth / "planted_effects.csv", index=False)
    log.frame().to_csv(truth / "planted_issues.csv", index=False)
    s = w.cstores
    pd.DataFrame({
        "summit_store_number": s["summit_store_number"], "true_chain": s["chain"], "region": s["region"],
        "state": s["state"], "zip": s["zip"], "open_week": s["open_week"], "close_week": s["close_week"],
    }).sort_values("summit_store_number").to_csv(truth / "store_truth.csv", index=False)
    c = w.campaigns.drop(columns=[]).copy()
    c.to_csv(truth / "campaigns.csv", index=False)


def write_samples(raw: Path, samples: Path) -> None:
    """One small example of each source, viewable on GitHub without running anything."""
    if samples.exists():
        for p in samples.iterdir():
            if p.name != "README.md":
                shutil.rmtree(p) if p.is_dir() else p.unlink()
    samples.mkdir(parents=True, exist_ok=True)

    def head_csv(src: Path, n: int = 40):
        dst = samples / src.parent.name / src.name
        dst.parent.mkdir(exist_ok=True)
        with open(src) as f, open(dst, "w") as g:
            for i, line in enumerate(f):
                if i >= n:
                    break
                g.write(line)

    def first(folder: str, pattern: str) -> Path:
        return sorted((raw / folder).glob(pattern))[0]

    head_csv(first("google_ads", "*.csv"))
    head_csv(first("meta_ads", "*.csv"))
    head_csv(first("tiktok_ads", "*.csv"))
    head_csv(raw / "shopify" / "orders_export.csv")
    head_csv(raw / "mapping" / "store_chain_mapping.csv")
    head_csv(raw / "mapping" / "freshfields_divisions.csv", 100)

    ev = pd.read_parquet(first("where_to_buy", "*.parquet")).head(300)
    (samples / "where_to_buy").mkdir(exist_ok=True)
    ev.to_csv(samples / "where_to_buy" / "events_sample.csv", index=False)
    ev.to_parquet(samples / "where_to_buy" / "events_sample.parquet", index=False)

    for folder, pattern in (("summit", "*2026-02.xlsx"), ("valuemart", "*.xlsx"), ("freshfields", "*.xlsx")):
        src = first(folder, pattern)
        (samples / folder).mkdir(exist_ok=True)
        shutil.copy(src, samples / folder / src.name)
