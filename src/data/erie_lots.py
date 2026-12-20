# Copyright 2026 Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns
# SPDX-License-Identifier: Apache-2.0
"""Erie County, Pennsylvania lot-area bins from PASDA (official state portal).

PASDA's public Erie County Parcels layer is the only Pennsylvania parcel layer
on the challenge's official state portal. It has no land-use or building-type
field, so these bins cover every parcel type (homes, farms, commercial, vacant
land). They are an upper-side bracket for the single-family lot screen, not a
single-family measurement.

Only ``returnCountOnly`` queries are sent. No parcel row, owner, address, or
geometry is requested or stored. ``Shape_Area`` is square feet in the layer's
native PA State Plane North (EPSG:2271) coordinates.

Refresh with ``python -m src.data.erie_lots``. The app and tests read the
committed ``data/sample/erie_lots.json`` and never call the network.
"""

from __future__ import annotations

import json
import urllib.parse
from datetime import date
from pathlib import Path
from typing import Any

from src.data.schema import ROOT

ERIE_LOTS_PATH = ROOT / "data" / "sample" / "erie_lots.json"
ERIE_LAYER = "https://mapservices.pasda.psu.edu/server/rest/services/pasda/ErieCountyParcels/MapServer/0"
# Same edges as the WPRDC Allegheny extract, so the two counties compare bin for bin.
LOT_EDGES_SQFT = (0, 1500, 2500, 3500, 5000, 7500, 10000, 15000, 21780, 43560)


def bin_where(index: int) -> str:
    low = LOT_EDGES_SQFT[index]
    if index + 1 < len(LOT_EDGES_SQFT):
        return f"Shape_Area >= {low} AND Shape_Area < {LOT_EDGES_SQFT[index + 1]}"
    return f"Shape_Area >= {low}"


def fetch_erie_lots() -> dict[str, Any]:
    from src.data.official_sources import _arcgis_count, _get_json

    meta = _get_json(f"{ERIE_LAYER}?f=json")
    native = (meta.get("sourceSpatialReference") or {}).get("latestWkid")
    if native != 2271:
        raise RuntimeError(f"Expected EPSG:2271 square feet, got {native}")
    counts = [_arcgis_count(ERIE_LAYER, bin_where(i)) for i in range(len(LOT_EDGES_SQFT))]
    total = _arcgis_count(ERIE_LAYER)
    if sum(counts) != total:
        raise RuntimeError(f"Bins hold {sum(counts)} of {total} parcels")
    return {
        "source": "Pennsylvania Spatial Data Access (PASDA), Erie County Parcels",
        "layer": ERIE_LAYER,
        "layer_name": meta.get("name", ""),
        "portal": "https://www.pasda.psu.edu/ (official Pennsylvania portal in data/DATA_SOURCES.md)",
        "access_date": date.today().isoformat(),
        "area_field": "Shape_Area, square feet in EPSG:2271 (PA State Plane North, US feet)",
        "query": "returnCountOnly per lot-area bin; no parcel rows, owners, addresses, or geometry",
        "scope": "all parcel types; the layer has no land-use or building-type field",
        "lot_edges_sqft": list(LOT_EDGES_SQFT),
        "counts": counts,
        "parcels": total,
    }


def load_erie_lots(path: Path = ERIE_LOTS_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    doc = fetch_erie_lots()
    ERIE_LOTS_PATH.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {ERIE_LOTS_PATH.relative_to(ROOT)}: {doc['parcels']:,} parcels")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["ERIE_LOTS_PATH", "LOT_EDGES_SQFT", "bin_where", "fetch_erie_lots", "load_erie_lots", "urllib"]
