"""Rapid check: FOD starts vs people proxies (cause, roads, campgrounds).

Outputs
  - outputs/maps/fod_people_causes.png
  - outputs/maps/fod_near_roads.png
  - outputs/maps/fod_people_summary.json
  - copies PNGs into presentations/
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
FOD_CSV = REPO / "data" / "processed" / "fod_northwoods_1992_2024.csv"
AOI_SHP = REPO / "_northwoods" / "inputs" / "northwoods.shp"
ROAD_DIR = REPO / "data" / "raw" / "tiger_roads"
CAMP_CSV = REPO / "data" / "processed" / "osm_camp_sites_northwoods.csv"
MAP_DIR = REPO / "outputs" / "maps"
PRES = REPO / "presentations"

GREEN = "#2f5d50"
ORANGE = "#e07a2f"
BLUE = "#4a90c2"
TICK = 15
LABEL = 16
TITLE = 17


def comma(x, _p=None) -> str:
    if abs(x - round(x)) < 1e-9:
        return f"{int(round(x)):,}"
    return f"{x:,.1f}"


def load_fires() -> gpd.GeoDataFrame:
    df = pd.read_csv(
        FOD_CSV,
        usecols=[
            "FOD_ID",
            "LATITUDE",
            "LONGITUDE",
            "CAUSE_SIMPLE",
            "NWCG_GENERAL_CAUSE",
            "FIRE_SIZE",
            "FIRE_YEAR",
        ],
        low_memory=False,
    )
    gdf = gpd.GeoDataFrame(
        df,
        geometry=gpd.points_from_xy(df.LONGITUDE, df.LATITUDE),
        crs=4326,
    ).to_crs(5070)
    return gdf


def load_roads(aoi_5070: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    frames = []
    for zpath in sorted(ROAD_DIR.glob("tl_2024_*_prisecroads.zip")):
        with zipfile.ZipFile(zpath) as zf:
            # extract shp stem
            shp = [n for n in zf.namelist() if n.endswith(".shp")][0]
            # geopandas can read zip via /vsizip/
            g = gpd.read_file(f"zip://{zpath}!{shp}").to_crs(5070)
            frames.append(g[["LINEARID", "FULLNAME", "MTFCC", "geometry"]])
    roads = pd.concat(frames, ignore_index=True)
    roads = gpd.GeoDataFrame(roads, geometry="geometry", crs=5070)
    # clip to AOI + 20 km for join speed
    buf = aoi_5070.dissolve().buffer(20_000)
    roads = roads[roads.intersects(buf.iloc[0])].copy()
    return roads


def nearest_dist_m(points: gpd.GeoDataFrame, lines: gpd.GeoDataFrame) -> np.ndarray:
    """Distance (m) from each point to nearest line."""
    # sjoin_nearest needs recent geopandas
    j = gpd.sjoin_nearest(points[["geometry"]], lines[["geometry"]], how="left", distance_col="dist_m")
    # if duplicates (ties), keep first
    j = j[~j.index.duplicated(keep="first")]
    return j.reindex(points.index)["dist_m"].to_numpy()


def fig_causes(gdf: gpd.GeoDataFrame) -> Path:
    # Collapse missing under human class into "Undetermined/missing" for clarity
    cause = gdf["NWCG_GENERAL_CAUSE"].fillna("Missing data/not specified/undetermined")
    vc = cause.value_counts()
    # short labels
    rename = {
        "Debris and open burning": "Debris / open burning",
        "Missing data/not specified/undetermined": "Missing / undetermined",
        "Arson/incendiarism": "Arson",
        "Equipment and vehicle use": "Equipment / vehicles",
        "Other causes": "Other",
        "Recreation and ceremony": "Recreation / ceremony",
        "Misuse of fire by a minor": "Misuse by minor",
        "Natural": "Natural (lightning etc.)",
        "Power generation/transmission/distribution": "Power infrastructure",
        "Railroad operations and maintenance": "Railroad",
        "Smoking": "Smoking",
        "Fireworks": "Fireworks",
        "Firearms and explosives use": "Firearms / explosives",
    }
    vc.index = [rename.get(i, i) for i in vc.index]
    top = vc.head(10).iloc[::-1]
    pct = 100 * top / len(gdf)

    fig, ax = plt.subplots(figsize=(11, 7), dpi=200)
    ax.barh(top.index, pct.values, color=BLUE)
    ax.set_xlabel("% of starts (1992–2024)", fontsize=LABEL)
    ax.tick_params(labelsize=TICK)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, p: f"{x:.0f}"))
    ax.set_title("How starts are coded (NWCG general cause)", loc="left", fontsize=TITLE, color=GREEN)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    path = MAP_DIR / "fod_people_causes.png"
    fig.savefig(path, bbox_inches="tight", pad_inches=0.2)
    plt.close(fig)
    return path


def fig_road_dist(dist_m: np.ndarray, cause: pd.Series) -> tuple[Path, dict]:
    dist_km = dist_m / 1000.0
    bins = [0, 0.1, 0.5, 1, 2, 5, 10, np.inf]
    labels = ["<100 m", "100–500 m", "0.5–1 km", "1–2 km", "2–5 km", "5–10 km", "≥10 km"]
    cat = pd.cut(dist_km, bins=bins, labels=labels, right=False)
    overall = (cat.value_counts().reindex(labels).fillna(0) / len(cat)) * 100

    human = cause.eq("Human")
    human_share = (
        pd.DataFrame({"bin": cat, "human": human})
        .groupby("bin", observed=False)["human"]
        .mean()
        .reindex(labels)
        * 100
    )

    fig, axes = plt.subplots(1, 2, figsize=(13, 6.2), dpi=200)
    axes[0].bar(range(len(labels)), overall.values, color=BLUE)
    axes[0].set_xticks(range(len(labels)))
    axes[0].set_xticklabels(labels, rotation=35, ha="right", fontsize=12)
    axes[0].set_ylabel("% of starts", fontsize=LABEL)
    axes[0].tick_params(axis="y", labelsize=TICK)
    axes[0].set_title("Distance to nearest primary/secondary road", loc="left", fontsize=TITLE - 1, color=GREEN)
    axes[0].spines["top"].set_visible(False)
    axes[0].spines["right"].set_visible(False)

    axes[1].bar(range(len(labels)), human_share.values, color=ORANGE)
    axes[1].set_xticks(range(len(labels)))
    axes[1].set_xticklabels(labels, rotation=35, ha="right", fontsize=12)
    axes[1].set_ylabel("% human-caused within bin", fontsize=LABEL)
    axes[1].tick_params(axis="y", labelsize=TICK)
    axes[1].set_ylim(0, 100)
    axes[1].set_title("Human share by road distance", loc="left", fontsize=TITLE - 1, color=GREEN)
    axes[1].spines["top"].set_visible(False)
    axes[1].spines["right"].set_visible(False)

    fig.text(
        0.01,
        0.02,
        "TIGER/Line 2024 primary + secondary roads (MI/MN/WI) · Short FOD 7th ed",
        fontsize=11,
        color="#555555",
    )
    fig.tight_layout(rect=[0, 0.05, 1, 1])
    path = MAP_DIR / "fod_near_roads.png"
    fig.savefig(path, bbox_inches="tight", pad_inches=0.2)
    plt.close(fig)

    stats = {
        "pct_within_100m": float((dist_m < 100).mean() * 100),
        "pct_within_500m": float((dist_m < 500).mean() * 100),
        "pct_within_1km": float((dist_m < 1000).mean() * 100),
        "pct_within_2km": float((dist_m < 2000).mean() * 100),
        "median_dist_m": float(np.nanmedian(dist_m)),
        "mean_dist_m": float(np.nanmean(dist_m)),
    }
    return path, stats


def camp_stats(fires: gpd.GeoDataFrame) -> dict | None:
    if not CAMP_CSV.exists():
        return None
    camps = pd.read_csv(CAMP_CSV)
    if camps.empty:
        return None
    cg = gpd.GeoDataFrame(
        camps,
        geometry=gpd.points_from_xy(camps.lon, camps.lat),
        crs=4326,
    ).to_crs(5070)
    # nearest campground distance
    j = gpd.sjoin_nearest(fires[["geometry"]], cg[["geometry"]], how="left", distance_col="camp_m")
    j = j[~j.index.duplicated(keep="first")]
    d = j.reindex(fires.index)["camp_m"].to_numpy()
    return {
        "n_camp_sites": int(len(cg)),
        "pct_within_500m": float((d < 500).mean() * 100),
        "pct_within_1km": float((d < 1000).mean() * 100),
        "pct_within_2km": float((d < 2000).mean() * 100),
        "median_dist_m": float(np.nanmedian(d)),
    }


def main() -> None:
    MAP_DIR.mkdir(parents=True, exist_ok=True)
    aoi = gpd.read_file(AOI_SHP).to_crs(5070)
    fires = load_fires()
    print(f"Fires: {len(fires):,}")

    p_cause = fig_causes(fires)
    print(f"  {p_cause}")

    roads = load_roads(aoi)
    print(f"Road segments in AOI+20km: {len(roads):,}")
    dist = nearest_dist_m(fires, roads)
    p_road, road_stats = fig_road_dist(dist, fires["CAUSE_SIMPLE"])
    print(f"  {p_road}")
    print(f"  road median {road_stats['median_dist_m']:.0f} m · <500 m {road_stats['pct_within_500m']:.1f}%")

    cstats = camp_stats(fires)
    if cstats:
        print(
            f"  camps {cstats['n_camp_sites']:,} · <1 km {cstats['pct_within_1km']:.1f}% · "
            f"median {cstats['median_dist_m']:.0f} m"
        )
    else:
        print("  campgrounds: not available")

    # recreation cause share
    rec = fires["NWCG_GENERAL_CAUSE"].eq("Recreation and ceremony")
    debris = fires["NWCG_GENERAL_CAUSE"].eq("Debris and open burning")
    summary = {
        "n_fires": int(len(fires)),
        "pct_human": float((fires.CAUSE_SIMPLE == "Human").mean() * 100),
        "pct_natural": float((fires.CAUSE_SIMPLE == "Natural").mean() * 100),
        "pct_recreation_ceremony": float(rec.mean() * 100),
        "pct_debris_open_burning": float(debris.mean() * 100),
        "roads": road_stats,
        "campgrounds": cstats,
        "notes": (
            "Rapid screen only. Primary/secondary roads omit many local/forest roads. "
            "OSM camp sites are incomplete. Cause codes include large Missing/undetermined share."
        ),
    }
    out_json = MAP_DIR / "fod_people_summary.json"
    out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"  {out_json}")

    for p in [p_cause, p_road]:
        dest = PRES / p.name
        dest.write_bytes(p.read_bytes())
        print(f"  copied {dest.name}")


if __name__ == "__main__":
    main()
