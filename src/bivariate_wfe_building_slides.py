"""Slide PNGs: WFE × building density — region + three portrait zooms.

Writes to outputs/maps/ and copies into presentations/:
  - bivariate_wfe_building_region.png
  - bivariate_wfe_building_zoom_arrowhead.png
  - bivariate_wfe_building_zoom_e_up.png
  - bivariate_wfe_building_zoom_n_lp.png

Plain-language captions; building thirds are AOI-relative (not city-scale).
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from pyproj import Transformer
from shapely.geometry import box

from bivariate_map_common import load_counties_5070
from bivariate_wfe_building import COLORS, classify

HEX_GJ = REPO / "outputs" / "hex" / "faa_hex_scores.geojson"
OUT_DIR = REPO / "outputs" / "maps"
PRES_DIR = REPO / "presentations"

# Lon/lat windows for portrait zooms (matched to WFE hotspots + people story)
ZOOMS = [
    {
        "stem": "zoom_arrowhead",
        "title": "NE Minnesota — Arrowhead",
        "bounds_ll": (-93.15, 46.85, -89.85, 48.55),  # west, south, east, north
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


def _legend(ax, fontsize: int = 11) -> None:
    ax.set_xlim(0, 3)
    ax.set_ylim(0, 3)
    ax.set_aspect("equal")
    for key, color in COLORS.items():
        w, b = (int(x) for x in key.split("-"))
        ax.add_patch(
            Rectangle(
                (w - 1, b - 1),
                1,
                1,
                facecolor=color,
                edgecolor="white",
                linewidth=1.6,
            )
        )
    ax.set_xticks([0.5, 1.5, 2.5])
    ax.set_xticklabels(["Lower", "Moderate", "Higher"], fontsize=fontsize - 1)
    ax.set_yticks([0.5, 1.5, 2.5])
    ax.set_yticklabels(["Fewer\nbuildings", "Typical", "More\nbuildings"], fontsize=fontsize - 1)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xlabel("Wildfire exposure →", fontsize=fontsize, labelpad=4)


def _locator(ax, aoi_boundary, zoom_bounds_5070) -> None:
    """Tiny AOI silhouette with zoom window outlined."""
    aoi_boundary.plot(ax=ax, color="#dfe6e2", edgecolor="#6b756f", linewidth=0.6)
    x0, y0, x1, y1 = zoom_bounds_5070
    ax.add_patch(
        Rectangle(
            (x0, y0),
            x1 - x0,
            y1 - y0,
            fill=False,
            edgecolor="#2f5d50",
            linewidth=1.4,
        )
    )
    ax.set_axis_off()
    xmin, ymin, xmax, ymax = aoi_boundary.total_bounds
    pad_x = (xmax - xmin) * 0.04
    pad_y = (ymax - ymin) * 0.04
    ax.set_xlim(xmin - pad_x, xmax + pad_x)
    ax.set_ylim(ymin - pad_y, ymax + pad_y)


def draw_region(gdf: gpd.GeoDataFrame, path: Path, counties: gpd.GeoDataFrame | None = None) -> None:
    plot = gdf.to_crs(5070)
    boundary = plot.dissolve()

    # Landscape: map + legend; source line under the map for the slide
    fig = plt.figure(figsize=(15.2, 8.55), dpi=200)
    ax = fig.add_axes([0.01, 0.09, 0.78, 0.85])
    plot.plot(ax=ax, color=plot["BIVAR_COLOR"], edgecolor="none")
    if counties is not None and len(counties):
        counties.boundary.plot(ax=ax, color="#5c6663", linewidth=0.55, alpha=0.85)
    boundary.boundary.plot(ax=ax, color="#555555", linewidth=0.5)
    ax.set_axis_off()
    ax.set_aspect("equal")
    ax.set_title(
        "Wildfire exposure × buildings — Northwoods",
        fontsize=18,
        loc="left",
        color="#26332e",
        pad=8,
        fontweight="600",
    )

    leg = fig.add_axes([0.80, 0.30, 0.17, 0.38])
    _legend(leg, fontsize=10)
    fig.text(
        0.02,
        0.035,
        "Sources: Wildfire Exposure Risk (Beverly-style / LANDFIRE EVT) · "
        "Building density = WRTC Building Density (footprints ≥40 m²), "
        "rated in thirds within the Northwoods only · Counties: Census TIGER",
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
    # Tight crop to hexes in the window so portrait frames stay full
    hit = plot[plot.intersects(win)]
    if hit.empty:
        hit = plot
    bx0, by0, bx1, by1 = hit.total_bounds
    pad = max(bx1 - bx0, by1 - by0) * 0.02
    x0, y0, x1, y1 = bx0 - pad, by0 - pad, bx1 + pad, by1 + pad
    geo_w, geo_h = x1 - x0, y1 - y0

    # Portrait: map + title + locator only (shared legend lives on the slide)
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
    gdf = gpd.read_file(HEX_GJ)
    for col in ("WFE_CAT", "WRTC_BLDG_DENSITY_MEAN"):
        if col not in gdf.columns:
            sys.exit(f"{col} missing from hex GeoJSON")

    gdf, cuts = classify(gdf)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PRES_DIR.mkdir(parents=True, exist_ok=True)

    aoi = gdf.to_crs(5070)[["geometry"]]
    counties = load_counties_5070(aoi)

    region_path = OUT_DIR / "bivariate_wfe_building_region.png"
    draw_region(gdf, region_path, counties=counties)
    print(f"Wrote {region_path}")

    for z in ZOOMS:
        path = OUT_DIR / f"bivariate_wfe_building_{z['stem']}.png"
        draw_zoom(gdf, aoi, z["title"], z["bounds_ll"], path, counties=counties)
        print(f"Wrote {path}")

    # Keep presentation folder in sync for Quarto
    for p in list(OUT_DIR.glob("bivariate_wfe_building_region.png")) + list(
        OUT_DIR.glob("bivariate_wfe_building_zoom_*.png")
    ):
        shutil.copy2(p, PRES_DIR / p.name)
        print(f"Copied {p.name} → presentations/")

    print(
        f"Building density AOI thirds (for reference): ≤{cuts[0]:.3f} | ≤{cuts[1]:.3f} | >{cuts[1]:.3f}"
    )


if __name__ == "__main__":
    main()
