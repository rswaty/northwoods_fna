"""Slide PNGs: WFE × major electric transmission (HIFLD) — region + 3 zooms.

Fetches/clips HIFLD Open transmission lines to the Northwoods AOI (cached),
sums line-km per ~10k-acre hex, classifies into AOI thirds, and writes:

  - bivariate_wfe_grid_region.png
  - bivariate_wfe_grid_zoom_arrowhead.png
  - bivariate_wfe_grid_zoom_e_up.png
  - bivariate_wfe_grid_zoom_n_lp.png

Transmission = major grid corridors (typically ≥69 kV), not local distribution.
"""

from __future__ import annotations

import json
import shutil
import sys
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import geopandas as gpd
import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from pyproj import Transformer
from shapely.geometry import box, shape
from shapely.ops import unary_union

from bivariate_map_common import load_counties_5070
from bivariate_wfe_building import WFE_CLASS

HEX_GJ = REPO / "outputs" / "hex" / "faa_hex_scores.geojson"
AOI_SHP = REPO / "_northwoods" / "inputs" / "northwoods.shp"
LINES_CACHE = REPO / "data" / "processed" / "hifld_transmission_northwoods.geojson"
OUT_DIR = REPO / "outputs" / "maps"
PRES_DIR = REPO / "presentations"

# Distinct from buildings (orange × blue): WFE amber/rust × grid teal/green
COLORS = {
    "1-1": "#e8e8e8", "2-1": "#f0c27a", "3-1": "#c45c26",
    "1-2": "#9dcec3", "2-2": "#b8a66a", "3-2": "#9a6b3c",
    "1-3": "#2a9d8f", "2-3": "#4a7c6f", "3-3": "#264653",
}

# HIFLD Open mirror on ArcGIS Online (maxRecordCount often 2000)
HIFLD_QUERY = (
    "https://services1.arcgis.com/Hp6G80Pky0om7QvQ/arcgis/rest/services/"
    "Electric_Power_Transmission_Lines/FeatureServer/0/query"
)

ZOOMS = [
    {
        "stem": "zoom_arrowhead",
        "title": "NE Minnesota — Arrowhead",
        "bounds_ll": (-93.15, 46.85, -89.85, 48.55),
    },
    {
        "stem": "zoom_e_up",
        "title": "Eastern Upper Peninsula",
        "bounds_ll": (-87.05, 45.65, -84.35, 47.05),
    },
    {
        "stem": "zoom_n_lp",
        "title": "N-central Lower Peninsula",
        "bounds_ll": (-85.85, 43.85, -83.25, 45.55),
    },
]

def _ll_box_to_5070(west: float, south: float, east: float, north: float):
    tr = Transformer.from_crs(4326, 5070, always_xy=True)
    xs, ys = [], []
    for lon, lat in ((west, south), (west, north), (east, south), (east, north)):
        x, y = tr.transform(lon, lat)
        xs.append(x)
        ys.append(y)
    return min(xs), min(ys), max(xs), max(ys)


def fetch_hifld_lines(aoi_4326: gpd.GeoDataFrame, cache: Path) -> gpd.GeoDataFrame:
    if cache.exists():
        print(f"Using cached lines: {cache}")
        return gpd.read_file(cache)

    west, south, east, north = aoi_4326.total_bounds
    pad = 0.15
    west, south, east, north = west - pad, south - pad, east + pad, north + pad
    # ArcGIS envelope expects xmin,ymin,xmax,ymax in the given WKID
    envelope = f"{west},{south},{east},{north}"

    features = []
    offset = 0
    page = 2000
    while True:
        params = {
            "where": "1=1",
            "geometry": envelope,
            "geometryType": "esriGeometryEnvelope",
            "inSR": "4326",
            "spatialRel": "esriSpatialRelIntersects",
            "outFields": "OBJECTID,TYPE,STATUS,VOLTAGE,VOLT_CLASS,OWNER",
            "returnGeometry": "true",
            "outSR": "4326",
            "f": "geojson",
            "resultOffset": str(offset),
            "resultRecordCount": str(page),
        }
        url = HIFLD_QUERY + "?" + urllib.parse.urlencode(params)
        print(f"Fetching HIFLD lines offset={offset} …")
        with urllib.request.urlopen(url, timeout=120) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        batch = payload.get("features") or []
        if not batch:
            break
        features.extend(batch)
        if len(batch) < page:
            break
        offset += page
        if offset > 100_000:
            break

    if not features:
        sys.exit("No HIFLD transmission features returned for AOI bbox.")

    geoms = [shape(f["geometry"]) for f in features if f.get("geometry")]
    props = [f.get("properties") or {} for f in features if f.get("geometry")]
    lines = gpd.GeoDataFrame(props, geometry=geoms, crs="EPSG:4326")
    # Clip to AOI (+ small buffer already in bbox)
    aoi_u = unary_union(aoi_4326.geometry)
    lines = lines[lines.intersects(aoi_u)].copy()
    cache.parent.mkdir(parents=True, exist_ok=True)
    lines.to_file(cache, driver="GeoJSON")
    print(f"Cached {len(lines):,} line features → {cache}")
    return lines


def classify_grid(hex_gdf: gpd.GeoDataFrame, lines_5070: gpd.GeoDataFrame) -> tuple[gpd.GeoDataFrame, list[float]]:
    """Sum transmission km per hex; tertile on km (zeros included)."""
    hexes = hex_gdf.to_crs(5070).copy()
    # Overlay: intersection length
    # Faster path: spatial index join then clip length
    joined = gpd.overlay(
        hexes[["GRID_ID", "geometry"]],
        lines_5070[["geometry"]],
        how="intersection",
        keep_geom_type=False,
    )
    if joined.empty:
        hexes["GRID_KM"] = 0.0
    else:
        joined["seg_km"] = joined.geometry.length / 1000.0
        km = joined.groupby("GRID_ID", as_index=False)["seg_km"].sum()
        km = km.rename(columns={"seg_km": "GRID_KM"})
        hexes = hexes.merge(km, on="GRID_ID", how="left")
        hexes["GRID_KM"] = hexes["GRID_KM"].fillna(0.0)

    gdf = hex_gdf.copy()
    gdf["GRID_KM"] = hexes.set_index("GRID_ID").loc[gdf["GRID_ID"].values, "GRID_KM"].values
    gdf["BIVAR_WFE"] = gdf["WFE_CAT"].map(WFE_CLASS).astype("Int64")
    km = gdf["GRID_KM"].astype(float)
    cuts = [float(km.quantile(1 / 3)), float(km.quantile(2 / 3))]
    # If many zeros, tertiles can collapse — bump mid/high among hexes with any line
    if cuts[0] == 0.0 and cuts[1] == 0.0:
        positive = km[km > 0]
        if len(positive) >= 3:
            cuts = [0.0, float(positive.quantile(0.5))]
            gdf["BIVAR_GRID"] = 1
            gdf.loc[km > 0, "BIVAR_GRID"] = 2
            gdf.loc[km > cuts[1], "BIVAR_GRID"] = 3
        else:
            gdf["BIVAR_GRID"] = 1 + (km > 0).astype(int)
            cuts = [0.0, 0.0]
    else:
        gdf["BIVAR_GRID"] = 1 + (km > cuts[0]).astype(int) + (km > cuts[1]).astype(int)

    gdf["BIVAR_CLASS"] = [
        "nodata" if pd.isna(w) else f"{int(w)}-{int(b)}"
        for w, b in zip(gdf["BIVAR_WFE"], gdf["BIVAR_GRID"])
    ]
    gdf["BIVAR_COLOR"] = gdf["BIVAR_CLASS"].map(COLORS).fillna("#ffffff")
    return gdf, cuts


def _legend(ax, fontsize: int = 11) -> None:
    ax.set_xlim(0, 3)
    ax.set_ylim(0, 3)
    ax.set_aspect("equal")
    for key, color in COLORS.items():
        w, b = (int(x) for x in key.split("-"))
        ax.add_patch(
            Rectangle((w - 1, b - 1), 1, 1, facecolor=color, edgecolor="white", linewidth=1.6)
        )
    ax.set_xticks([0.5, 1.5, 2.5])
    ax.set_xticklabels(["Lower", "Moderate", "Higher"], fontsize=fontsize - 1)
    ax.set_yticks([0.5, 1.5, 2.5])
    ax.set_yticklabels(["Less\ngrid", "Some\ngrid", "More\ngrid"], fontsize=fontsize - 1)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xlabel("Wildfire exposure →", fontsize=fontsize, labelpad=4)


def _locator(ax, aoi_boundary, zoom_bounds_5070) -> None:
    aoi_boundary.plot(ax=ax, color="#dfe6e2", edgecolor="#6b756f", linewidth=0.6)
    x0, y0, x1, y1 = zoom_bounds_5070
    ax.add_patch(
        Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, edgecolor="#2f5d50", linewidth=1.4)
    )
    ax.set_axis_off()
    xmin, ymin, xmax, ymax = aoi_boundary.total_bounds
    pad_x = (xmax - xmin) * 0.04
    pad_y = (ymax - ymin) * 0.04
    ax.set_xlim(xmin - pad_x, xmax + pad_x)
    ax.set_ylim(ymin - pad_y, ymax + pad_y)


def draw_region(
    gdf: gpd.GeoDataFrame, path: Path, counties: gpd.GeoDataFrame | None = None
) -> None:
    plot = gdf.to_crs(5070)
    boundary = plot.dissolve()
    fig = plt.figure(figsize=(15.2, 8.55), dpi=200)
    ax = fig.add_axes([0.01, 0.11, 0.78, 0.83])
    plot.plot(ax=ax, color=plot["BIVAR_COLOR"], edgecolor="none")
    if counties is not None and len(counties):
        counties.boundary.plot(ax=ax, color="#5c6663", linewidth=0.55, alpha=0.85)
    boundary.boundary.plot(ax=ax, color="#555555", linewidth=0.5)
    ax.set_axis_off()
    ax.set_aspect("equal")
    ax.set_title(
        "Wildfire exposure × major electric grid — Northwoods",
        fontsize=18,
        loc="left",
        color="#26332e",
        pad=8,
        fontweight="600",
    )
    leg = fig.add_axes([0.80, 0.32, 0.17, 0.38])
    _legend(leg, fontsize=10)
    fig.text(
        0.02,
        0.045,
        "Sources: Wildfire Exposure Risk (Beverly-style / LANDFIRE EVT) · "
        "Grid = HIFLD Open electric transmission lines (typically ≥69 kV; "
        "major corridors only — not local distribution / neighborhood lines; data can lag) · "
        "Counties: Census TIGER",
        fontsize=9.5,
        color="#555555",
        va="center",
    )
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def draw_zoom(
    gdf: gpd.GeoDataFrame,
    aoi_5070: gpd.GeoDataFrame,
    title: str,
    bounds_ll: tuple[float, float, float, float],
    path: Path,
    counties: gpd.GeoDataFrame | None = None,
) -> None:
    plot = gdf.to_crs(5070)
    boundary = aoi_5070.dissolve()
    x0, y0, x1, y1 = _ll_box_to_5070(*bounds_ll)
    win = box(x0, y0, x1, y1)
    hit = plot[plot.intersects(win)]
    if hit.empty:
        hit = plot
    bx0, by0, bx1, by1 = hit.total_bounds
    pad = max(bx1 - bx0, by1 - by0) * 0.02
    x0, y0, x1, y1 = bx0 - pad, by0 - pad, bx1 + pad, by1 + pad
    geo_w, geo_h = x1 - x0, y1 - y0

    map_w_in = 6.8
    map_h_in = map_w_in * (geo_h / geo_w)
    fig_w, fig_h = 7.2, min(max(map_h_in + 0.7, 8.5), 11.0)

    fig = plt.figure(figsize=(fig_w, fig_h), dpi=200)
    ax = fig.add_axes([0.03, 0.03, 0.94, 0.90])
    hit.plot(ax=ax, color=hit["BIVAR_COLOR"], edgecolor="#ffffff", linewidth=0.2)
    if counties is not None and len(counties):
        counties.boundary.plot(ax=ax, color="#5c6663", linewidth=0.65, alpha=0.9)
    boundary.boundary.plot(ax=ax, color="#555555", linewidth=0.45)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.set_axis_off()
    ax.set_title(title, fontsize=15, loc="left", color="#26332e", pad=6, fontweight="600")

    loc = fig.add_axes([0.74, 0.82, 0.22, 0.12])
    _locator(loc, boundary, (x0, y0, x1, y1))
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def main() -> None:
    if not HEX_GJ.exists():
        sys.exit(f"Missing {HEX_GJ}")
    if not AOI_SHP.exists():
        sys.exit(f"Missing {AOI_SHP}")

    hex_gdf = gpd.read_file(HEX_GJ)
    if "WFE_CAT" not in hex_gdf.columns:
        sys.exit("WFE_CAT missing from hex GeoJSON")

    aoi = gpd.read_file(AOI_SHP).to_crs(4326)
    lines = fetch_hifld_lines(aoi, LINES_CACHE)
    lines_5070 = lines.to_crs(5070)
    # Keep only line-like geometries
    lines_5070 = lines_5070[lines_5070.geometry.type.isin(["LineString", "MultiLineString"])].copy()

    print("Intersecting lines with hexes (this can take a minute)…")
    gdf, cuts = classify_grid(hex_gdf, lines_5070)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    aoi_5070 = hex_gdf.to_crs(5070)[["geometry"]]
    counties = load_counties_5070(aoi_5070)

    region_path = OUT_DIR / "bivariate_wfe_grid_region.png"
    draw_region(gdf, region_path, counties=counties)
    print(f"Wrote {region_path}")

    for z in ZOOMS:
        path = OUT_DIR / f"bivariate_wfe_grid_{z['stem']}.png"
        draw_zoom(gdf, aoi_5070, z["title"], z["bounds_ll"], path, counties=counties)
        print(f"Wrote {path}")

    for p in list(OUT_DIR.glob("bivariate_wfe_grid_region.png")) + list(
        OUT_DIR.glob("bivariate_wfe_grid_zoom_*.png")
    ):
        shutil.copy2(p, PRES_DIR / p.name)
        print(f"Copied {p.name} → presentations/")

    n_with = int((gdf["GRID_KM"] > 0).sum())
    print(
        f"Hexes with transmission: {n_with:,} / {len(gdf):,} | "
        f"km thirds: ≤{cuts[0]:.2f} | ≤{cuts[1]:.2f} | >{cuts[1]:.2f}"
    )
    print("Class counts:")
    print(gdf["BIVAR_CLASS"].value_counts().sort_index().to_string())


if __name__ == "__main__":
    main()
