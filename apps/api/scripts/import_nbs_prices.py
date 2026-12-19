"""Convert an NBS "Selected Food Prices Watch" workbook into the CSV Ọjà ships (spec §11).

    uv run --with openpyxl python scripts/import_nbs_prices.py <file.xlsx> 2024-10 <source-url>

Reads the national sheet (first) and the zone sheet ("ZONE all item"), keeps the items that map
to Ọjà commodities, and writes oja/market/data/nbs_food_price_watch_<YYYY_MM>.csv. NBS reports
average retail (shop) prices per kg for these items; they are shown to members only as labelled,
dated context and are never used as a negotiation anchor (see market/reference_prices.py).
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ITEMS = {  # NBS item label -> (Ọjà commodity id, short English description)
    "Maize grain white sold loose": ("maize", "white maize, sold loose"),
    "Rice local sold loose": ("rice_paddy", "local rice (milled), sold loose"),
    "Beans brown,sold loose": ("beans", "brown beans, sold loose"),
    "Yam tuber": ("yam", "yam tuber"),
    "Gari white,sold loose": ("garri", "white garri, sold loose"),
    "Tomato": ("tomato", "tomato"),
    "Onion bulb": ("onion", "onion bulb"),
}
ZONES = ["NORTH CENTRAL", "NORTH EAST", "NORTH WEST", "SOUTH EAST", "SOUTH SOUTH", "SOUTH WEST"]
OUT = Path(__file__).resolve().parents[1] / "oja" / "market" / "data"


def main(path: str, month: str, url: str) -> None:
    import openpyxl  # only needed for this one-off conversion

    wb = openpyxl.load_workbook(path, data_only=True)
    national, zones = wb.worksheets[0], next(ws for ws in wb.worksheets if ws.title.lower().startswith("zone"))
    header = [str(c or "") for c in next(national.iter_rows(min_row=1, max_row=1, values_only=True))]
    col = len(header) - 1 - header[::-1].index(next(h for h in reversed(header) if h.startswith("Average of")))
    nat = {r[0]: r[col] for r in national.iter_rows(min_row=2, values_only=True) if r[0]}
    zhead = [str(c or "").strip().upper() for c in next(zones.iter_rows(min_row=1, max_row=1, values_only=True))]
    zrows = {r[0]: r for r in zones.iter_rows(min_row=2, values_only=True) if r[0]}

    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / f"nbs_food_price_watch_{month.replace('-', '_')}.csv"
    with dest.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["commodity_id", "nbs_item", "description", "unit", "area", "price_ngn", "observed_on", "source_url"])
        for item, (cid, desc) in ITEMS.items():
            if item not in nat:
                sys.exit(f"item not in workbook: {item}")
            w.writerow([cid, item, desc, "kg", "national", round(float(nat[item])), f"{month}-01", url])
            for z in ZONES:
                v = zrows[item][zhead.index(z)]
                w.writerow([cid, item, desc, "kg", "zone:" + z.lower().replace(" ", "_"), round(float(v)), f"{month}-01", url])
    print(f"wrote {dest} ({len(ITEMS)} items, national + {len(ZONES)} zones, column '{header[col]}')")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
