"""Generate Brightline Health's synthetic world and write every source file into raw/.

    python -m generator --out raw --truth truth --seed 42 [--samples samples]

See docs/generator-design.md. The answer key goes to truth/ and is never loaded
into the warehouse.
"""

from __future__ import annotations

import argparse
import shutil
import time
from pathlib import Path

import numpy as np

from . import config as C
from . import simulate, world
from .issues import IssueLog
from .writers import ads, reference, retail, web_and_shop

SOURCE_FOLDERS = ["google_ads", "meta_ads", "tiktok_ads", "where_to_buy", "shopify",
                  "summit", "valuemart", "freshfields", "mapping"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=Path("raw"))
    parser.add_argument("--truth", type=Path, default=Path("truth"))
    parser.add_argument("--samples", type=Path, default=None, help="also refresh small samples here")
    parser.add_argument("--seed", type=int, default=C.SEED)
    args = parser.parse_args()

    t0 = time.time()

    def step(msg: str) -> None:
        print(f"[{time.time() - t0:5.1f}s] {msg}", flush=True)

    if args.out.exists():
        shutil.rmtree(args.out)
    for folder in SOURCE_FOLDERS:
        (args.out / folder).mkdir(parents=True)

    # Independent random streams, so changing one part doesn't reshuffle the others.
    seeds = np.random.SeedSequence(args.seed).spawn(4)
    rng_world, rng_sim, rng_write, rng_issue = (np.random.default_rng(s) for s in seeds)

    step(f"Building the world (seed {args.seed}, {C.START} to {C.END})")
    w = simulate.World(
        cstores=world.build_cstores(rng_world),
        valuemart=world.build_valuemart(rng_world),
        freshfields=world.build_freshfields(),
        campaigns=world.build_campaigns(rng_world),
    )
    step(f"  {len(w.cstores):,} convenience stores, {len(w.valuemart):,} ValueMart stores, "
         f"{len(w.freshfields)} FreshFields divisions, {len(w.campaigns)} campaigns")

    step("Simulating spend, shoppers, shelves and orders")
    simulate.run(w, rng_sim)

    log = IssueLog()
    step("Writing ad platform exports")
    ads.write_google(w, args.out, log)
    ads.write_meta(w, args.out, log)
    ads.write_tiktok(w, args.out, log, rng_write)
    step("Writing Where to Buy events and Shopify orders")
    web_and_shop.write_where_to_buy(w, args.out, log, rng_issue)
    web_and_shop.write_shopify(w, args.out, log, rng_write)
    step("Writing Summit monthly files")
    retail.write_summit(w, args.out, log, rng_issue)
    step("Writing ValueMart and FreshFields weekly files")
    retail.write_valuemart(w, args.out, log)
    retail.write_freshfields(w, args.out, log)
    step("Writing the store mapping sheet and the answer key")
    reference.write_mapping(w, args.out, log, rng_issue)
    reference.write_truth(w, args.truth, log)
    if args.samples:
        reference.write_samples(args.out, args.samples)

    files = [p for p in args.out.rglob("*") if p.is_file()]
    size = sum(p.stat().st_size for p in files) / 1e6
    step(f"Done: {len(files):,} files, {size:,.0f} MB in {args.out}/; answer key in {args.truth}/")


if __name__ == "__main__":
    main()
