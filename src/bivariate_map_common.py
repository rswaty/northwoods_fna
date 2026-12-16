"""Shared helpers for bivariate slide maps (county outlines, etc.)."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import geopandas as gpd
import urllib.request

REPO = Path(__file__).resolve().parents[1]
COUNTIES_CACHE = REPO / "data" / "processed" / "tiger_counties_mi_mn_wi.geojson"

# Census cartographic boundary counties (5m) — light, suitable for map overlays
_CB_URL = "https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_county_5m.zip"
_STATEFPS = {"26", "27", "55"}  # MI, MN, WI


def load_counties_5070(aoi_5070: gpd.GeoDataFrame | None = None) -> gpd.GeoDataFrame:
    """MI/MN/WI counties in EPSG:5070, optionally clipped to AOI (+ buffer)."""
    if COUNTIES_CACHE.exists():
        counties = gpd.read_file(COUNTIES_CACHE)
    else:
        print(f"Downloading Census county boundaries…")
        with urllib.request.urlopen(_CB_URL, timeout=180) as resp:
            raw = resp.read()
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            zf.extractall(COUNTIES_CACHE.parent / "_tiger_county_tmp")
        shp = next((COUNTIES_CACHE.parent / "_tiger_county_tmp").glob("*.shp"))
        counties = gpd.read_file(shp)
        counties = counties[counties["STATEFP"].isin(_STATEFPS)].copy()
        COUNTIES_CACHE.parent.mkdir(parents=True, exist_ok=True)
        counties.to_file(COUNTIES_CACHE, driver="GeoJSON")
        print(f"Cached {len(counties)} counties → {COUNTIES_CACHE}")

    counties = counties.to_crs(5070)
    if aoi_5070 is not None:
        aoi_u = aoi_5070.dissolve().geometry.iloc[0]
        # Keep only counties that meet the AOI; clip so lines don't spill outside
        counties = counties[counties.intersects(aoi_u)].copy()
        counties["geometry"] = counties.geometry.intersection(aoi_u)
        counties = counties[~counties.is_empty].copy()
    return counties
