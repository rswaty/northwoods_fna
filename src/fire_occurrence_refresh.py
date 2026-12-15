"""Clip Short FOD (7th ed, 1992–2024) to the Northwoods AOI and rebuild figures.

Outputs
  - data/processed/fod_northwoods_1992_2024.csv   (AOI + 10 km buffer)
  - outputs/maps/fod_annual_count_acres.png
  - outputs/maps/fod_seasonality_starts.png
  - outputs/maps/fod_seasonality_acres.png
  - outputs/maps/fod_size_classes_decade.png
  - outputs/maps/fod_starts_map.png
  - presentations/ridgeline.png
  - outputs/maps/fod_summary.json
  - also copies CSV + key PNGs into _northwoods/ for the recent-fires site

Source: Short, K.C. 2026. Spatial wildfire occurrence data for the United States,
1992–2024 [FPA_FOD_20260615]. 7th Edition. https://doi.org/10.2737/RDS-2013-0009.7
"""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
FOD_GPKG = REPO / "data" / "raw" / "fod" / "Data" / "FPA_FOD_20260615.gpkg"
AOI_SHP = REPO / "_northwoods" / "inputs" / "northwoods.shp"
OUT_CSV = REPO / "data" / "processed" / "fod_northwoods_1992_2024.csv"
MAP_DIR = REPO / "outputs" / "maps"
NW_DIR = REPO / "_northwoods"
BUFFER_KM = 10.0
GREEN = "#2f5d50"
ORANGE = "#e07a2f"
BLUE = "#4a90c2"
PURPLE = "#5d4d73"
TICK_SIZE = 16
LABEL_SIZE = 18
TITLE_SIZE = 18


def comma_formatter(x, _pos=None) -> str:
    """Format axis ticks with thousands separators."""
    if abs(x - round(x)) < 1e-9:
        return f"{int(round(x)):,}"
    return f"{x:,.1f}"


def style_numeric_axis(ax, axis: str = "y", size: int = TICK_SIZE) -> None:
    which = ax.yaxis if axis == "y" else ax.xaxis
    which.set_major_formatter(mticker.FuncFormatter(comma_formatter))
    ax.tick_params(axis=axis, labelsize=size)


def load_clipped() -> gpd.GeoDataFrame:
    if not FOD_GPKG.exists():
        raise SystemExit(f"Missing {FOD_GPKG} — download Short 7th-ed GPKG first.")
    if not AOI_SHP.exists():
        raise SystemExit(f"Missing {AOI_SHP}")

    aoi = gpd.read_file(AOI_SHP)
    aoi4326 = aoi.to_crs(4326)
    minx, miny, maxx, maxy = aoi4326.total_bounds
    pad = 0.6
    fod = gpd.read_file(
        FOD_GPKG,
        layer="Fires",
        bbox=(minx - pad, miny - pad, maxx + pad, maxy + pad),
    )
    aoi_albers = aoi.to_crs(5070)
    buf = aoi_albers.buffer(BUFFER_KM * 1000)
    if hasattr(buf, "union_all"):
        buf_geom = buf.union_all()
    else:
        buf_geom = buf.unary_union
    buf_gdf = gpd.GeoDataFrame(geometry=[buf_geom], crs=5070)
    fod_albers = fod.to_crs(5070)
    clipped = gpd.sjoin(fod_albers, buf_gdf, predicate="within", how="inner")
    clipped = clipped.drop(columns=[c for c in clipped.columns if c.startswith("index_")])
    clipped = clipped.to_crs(4326)
    clipped["DISCOVERY_DATE"] = pd.to_datetime(clipped["DISCOVERY_DATE"], errors="coerce")
    clipped = clipped.dropna(subset=["DISCOVERY_DATE", "FIRE_SIZE"])
    clipped["FIRE_YEAR"] = clipped["FIRE_YEAR"].astype(int)
    clipped["month"] = clipped["DISCOVERY_DATE"].dt.month
    clipped["doy"] = clipped["DISCOVERY_DATE"].dt.dayofyear
    cause = clipped["NWCG_CAUSE_CLASSIFICATION"].fillna("Missing data/not specified/undetermined")
    clipped["CAUSE_SIMPLE"] = np.where(
        cause.str.contains("Natural", case=False, na=False),
        "Natural",
        np.where(cause.str.contains("Human", case=False, na=False), "Human", "Undetermined"),
    )
    return clipped


def export_csv(gdf: gpd.GeoDataFrame) -> pd.DataFrame:
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df = gdf.drop(columns="geometry").copy()
    # Match the prior northwoods CSV date style for recent.qmd (mdy())
    def _mdy(series: pd.Series) -> pd.Series:
        dt = pd.to_datetime(series, errors="coerce")
        return dt.apply(
            lambda x: f"{x.month}/{x.day}/{x.year}" if pd.notna(x) else ""
        )

    df["DISCOVERY_DATE"] = _mdy(df["DISCOVERY_DATE"])
    if "CONT_DATE" in df.columns:
        df["CONT_DATE"] = _mdy(df["CONT_DATE"])
    df.to_csv(OUT_CSV, index=False)
    nw_csv = NW_DIR / "inputs" / "short_fod_1992_2024.csv"
    if NW_DIR.exists():
        nw_csv.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(nw_csv, index=False)
    return df


def summary_stats(gdf: gpd.GeoDataFrame) -> dict:
    annual = (
        gdf.groupby("FIRE_YEAR")
        .agg(n_fires=("FOD_ID", "count"), acres=("FIRE_SIZE", "sum"))
        .reset_index()
    )
    stats = {
        "source": "Short 2026 FPA FOD 7th ed (DOI 10.2737/RDS-2013-0009.7)",
        "years": [int(gdf.FIRE_YEAR.min()), int(gdf.FIRE_YEAR.max())],
        "n_fires": int(len(gdf)),
        "mean_fires_per_year": float(annual.n_fires.mean()),
        "min_fires_per_year": int(annual.n_fires.min()),
        "max_fires_per_year": int(annual.n_fires.max()),
        "mean_acres_per_year": float(annual.acres.mean()),
        "min_acres_per_year": float(annual.acres.min()),
        "max_acres_per_year": float(annual.acres.max()),
        "max_acres_year": int(annual.loc[annual.acres.idxmax(), "FIRE_YEAR"]),
        "n_lt_10_ac": int((gdf.FIRE_SIZE < 10).sum()),
        "n_ge_100_ac": int((gdf.FIRE_SIZE >= 100).sum()),
        "n_ge_1000_ac": int((gdf.FIRE_SIZE >= 1000).sum()),
        "cause_counts": gdf.CAUSE_SIMPLE.value_counts().to_dict(),
        "buffer_km": BUFFER_KM,
    }
    MAP_DIR.mkdir(parents=True, exist_ok=True)
    (MAP_DIR / "fod_summary.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    return stats


def fig_annual(gdf: gpd.GeoDataFrame) -> Path:
    annual = (
        gdf.groupby("FIRE_YEAR")
        .agg(n_fires=("FOD_ID", "count"), acres=("FIRE_SIZE", "sum"))
        .reset_index()
    )
    fig, ax1 = plt.subplots(figsize=(12, 7), dpi=200)
    ax1.bar(annual.FIRE_YEAR, annual.n_fires, color=BLUE, width=0.8, label="Fire count")
    ax1.set_ylabel("Number of fires", color=BLUE, fontsize=LABEL_SIZE)
    ax1.tick_params(axis="y", labelcolor=BLUE, labelsize=TICK_SIZE)
    ax1.tick_params(axis="x", labelsize=TICK_SIZE)
    style_numeric_axis(ax1, "y")
    ax2 = ax1.twinx()
    ax2.plot(annual.FIRE_YEAR, annual.acres, color=ORANGE, linewidth=2.2, label="Acres burned")
    ax2.set_ylabel("Acres burned", color=ORANGE, fontsize=LABEL_SIZE)
    ax2.tick_params(axis="y", labelcolor=ORANGE, labelsize=TICK_SIZE)
    style_numeric_axis(ax2, "y")
    ax1.set_xlim(annual.FIRE_YEAR.min() - 0.5, annual.FIRE_YEAR.max() + 0.5)
    ax1.set_title(
        "Northwoods fire count and acres burned (1992–2024)",
        loc="left",
        fontsize=TITLE_SIZE,
        color=GREEN,
    )
    ax1.text(
        0.0,
        -0.12,
        "Short FOD 7th ed · AOI + 10 km buffer · bars = starts, line = acres",
        transform=ax1.transAxes,
        fontsize=11,
        color="#555555",
    )
    ax1.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)
    path = MAP_DIR / "fod_annual_count_acres.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def _heatmap(pivot: pd.DataFrame, title: str, cbar_label: str, cmap: str, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 7), dpi=200)
    fig.subplots_adjust(left=0.10, right=0.92, top=0.90, bottom=0.10)
    im = ax.imshow(pivot.values, aspect="auto", cmap=cmap, origin="lower")
    ax.set_xticks(range(12))
    ax.set_xticklabels(list("JFMAMJJASOND"), fontsize=TICK_SIZE)
    years = pivot.index.to_list()
    step = 2 if len(years) > 20 else 1
    yticks = list(range(0, len(years), step))
    ax.set_yticks(yticks)
    ax.set_yticklabels([years[i] for i in yticks], fontsize=TICK_SIZE)
    ax.set_title(title, loc="left", fontsize=TITLE_SIZE, color=GREEN)
    cbar = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cbar.set_label(cbar_label, fontsize=LABEL_SIZE)
    cbar.ax.tick_params(labelsize=TICK_SIZE)
    cbar.ax.yaxis.set_major_formatter(mticker.FuncFormatter(comma_formatter))
    ax.set_xlabel("Month", fontsize=LABEL_SIZE)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def fig_seasonality(gdf: gpd.GeoDataFrame) -> tuple[Path, Path]:
    starts = (
        gdf.groupby(["FIRE_YEAR", "month"]).size().rename("n").reset_index()
        .pivot(index="FIRE_YEAR", columns="month", values="n")
        .reindex(columns=range(1, 13))
        .fillna(0)
    )
    acres = (
        gdf.groupby(["FIRE_YEAR", "month"])["FIRE_SIZE"].sum().reset_index()
        .pivot(index="FIRE_YEAR", columns="month", values="FIRE_SIZE")
        .reindex(columns=range(1, 13))
        .fillna(0)
    )
    p1 = MAP_DIR / "fod_seasonality_starts.png"
    p2 = MAP_DIR / "fod_seasonality_acres.png"
    _heatmap(
        starts,
        "Seasonality of fire starts (count by month × year)",
        "Starts",
        "Blues",
        p1,
    )
    _heatmap(
        acres,
        "Seasonality of acres burned (acres by month × year)",
        "Acres",
        "Oranges",
        p2,
    )
    return p1, p2


def fig_size_classes(gdf: gpd.GeoDataFrame) -> Path:
    bins = [0, 10, 100, 1000, np.inf]
    labels = ["<10 ac", "10–100", "100–1,000", "≥1,000"]
    d = gdf.copy()
    d["size_class"] = pd.cut(d.FIRE_SIZE, bins=bins, labels=labels, right=False)
    d["decade"] = (d.FIRE_YEAR // 10) * 10
    d.loc[d.FIRE_YEAR >= 2020, "decade"] = 2020
    totals = d.groupby(["decade", "size_class"], observed=False)["FIRE_SIZE"].sum().reset_index()
    decade_sum = totals.groupby("decade")["FIRE_SIZE"].transform("sum")
    totals["pct_acres"] = 100 * totals["FIRE_SIZE"] / decade_sum
    pivot = totals.pivot(index="decade", columns="size_class", values="pct_acres").fillna(0)
    pivot = pivot.reindex(columns=labels)

    fig, ax = plt.subplots(figsize=(12, 7), dpi=200)
    bottom = np.zeros(len(pivot))
    colors = ["#c6dbef", "#6baed6", "#e07a2f", "#8c2d04"]
    x = np.arange(len(pivot.index))
    for col, color in zip(labels, colors):
        vals = pivot[col].values
        ax.bar(x, vals, bottom=bottom, color=color, width=0.7, label=col, edgecolor="white")
        bottom += vals
    ax.set_xticks(x)
    ax.set_xticklabels(
        [f"{int(d)}s" if d < 2020 else "2020–24" for d in pivot.index],
        fontsize=TICK_SIZE,
    )
    ax.set_ylabel("% of acres burned", fontsize=LABEL_SIZE)
    ax.tick_params(axis="y", labelsize=TICK_SIZE)
    style_numeric_axis(ax, "y")
    ax.set_ylim(0, 100)
    ax.set_title(
        "Share of burned acres by fire-size class",
        loc="left",
        fontsize=TITLE_SIZE,
        color=GREEN,
    )
    ax.legend(
        frameon=False,
        ncol=4,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.08),
        fontsize=TICK_SIZE,
    )
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    path = MAP_DIR / "fod_size_classes_decade.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def fig_starts_map(gdf: gpd.GeoDataFrame) -> Path:
    aoi = gpd.read_file(AOI_SHP).to_crs(5070)
    pts = gdf.to_crs(5070)
    fig, ax = plt.subplots(figsize=(12, 7.5), dpi=200)
    aoi.plot(ax=ax, color="#f4f7f5", edgecolor=GREEN, linewidth=1.2)
    color_map = {"Human": BLUE, "Natural": ORANGE, "Undetermined": "#999999"}
    for cause, color in color_map.items():
        subset = pts[pts.CAUSE_SIMPLE == cause]
        if len(subset):
            subset.plot(ax=ax, markersize=2.5, color=color, alpha=0.45, label=cause)
    ax.set_axis_off()
    ax.set_title(
        "Fire starts in the Northwoods AOI (+10 km), 1992–2024",
        loc="left",
        fontsize=TITLE_SIZE,
        color=GREEN,
    )
    handles = [Patch(color=c, label=k) for k, c in color_map.items()]
    ax.legend(handles=handles, loc="lower left", frameon=True, fontsize=TICK_SIZE)
    path = MAP_DIR / "fod_starts_map.png"
    fig.savefig(path, bbox_inches="tight", pad_inches=0.2)
    plt.close(fig)
    # also write northwoods asset
    if (NW_DIR / "assets").exists():
        fig2_path = NW_DIR / "assets" / "fire_occ_1992_2024.jpg"
        # re-save as jpg-friendly png copy name expected by recent.qmd update
        import shutil

        shutil.copy(path, NW_DIR / "assets" / "fire_occ_1992_2024.png")
    return path


def fig_ridgeline(gdf: gpd.GeoDataFrame) -> Path:
    """Day-of-year fire-count ridges by year (presentation asset)."""
    daily = (
        gdf.assign(date=gdf.DISCOVERY_DATE.dt.normalize())
        .groupby(["FIRE_YEAR", "doy"])
        .size()
        .rename("count")
        .reset_index()
    )
    years = sorted(daily.FIRE_YEAR.unique(), reverse=True)
    gap = 22
    # Wide landscape ridgeline for slides
    fig, ax = plt.subplots(figsize=(16, 9), dpi=200)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.92, bottom=0.08)
    for i, year in enumerate(years):
        y0 = (i + 1) * gap
        sub = daily[daily.FIRE_YEAR == year].set_index("doy").reindex(range(1, 366), fill_value=0)
        ax.fill_between(
            sub.index,
            y0,
            y0 + sub["count"].values * 0.85,
            color=BLUE,
            alpha=0.85,
            linewidth=0,
        )
        ax.plot(sub.index, y0 + sub["count"].values * 0.85, color="#2f4e7a", linewidth=0.3)
    month_breaks = [1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335]
    ax.set_xticks(month_breaks)
    ax.set_xticklabels(
        ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        fontsize=TICK_SIZE,
    )
    # Label every other year to reduce clutter on the wide layout
    yticks = [(i + 1) * gap for i in range(len(years))]
    ax.set_yticks(yticks[::2])
    ax.set_yticklabels(years[::2], fontsize=TICK_SIZE)
    ax.set_xlim(1, 365)
    ax.set_title(
        "Fire starts by day of year (Northwoods)",
        loc="left",
        fontsize=TITLE_SIZE,
        color=GREEN,
    )
    ax.grid(axis="x", color="#dddddd", linewidth=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    path = REPO / "presentations" / "ridgeline.png"
    fig.savefig(path, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    # also into maps/
    import shutil

    shutil.copy(path, MAP_DIR / "fod_ridgeline.png")
    return path


def copy_to_presentation(paths: list[Path]) -> None:
    import shutil

    dest = REPO / "presentations"
    for p in paths:
        if p.exists():
            shutil.copy(p, dest / p.name)


def main() -> None:
    print("Clipping Short FOD 7th ed to Northwoods AOI + 10 km …")
    gdf = load_clipped()
    print(f"  {len(gdf):,} fires · {gdf.FIRE_YEAR.min()}–{gdf.FIRE_YEAR.max()}")
    export_csv(gdf)
    print(f"  Wrote {OUT_CSV}")
    stats = summary_stats(gdf)
    print(
        f"  Mean fires/yr {stats['mean_fires_per_year']:.0f} · "
        f"mean acres/yr {stats['mean_acres_per_year']:,.0f}"
    )

    MAP_DIR.mkdir(parents=True, exist_ok=True)
    annual = fig_annual(gdf)
    s1, s2 = fig_seasonality(gdf)
    sizes = fig_size_classes(gdf)
    starts = fig_starts_map(gdf)
    ridge = fig_ridgeline(gdf)
    copy_to_presentation([annual, s1, s2, sizes, starts])
    print("Wrote figures:")
    for p in [annual, s1, s2, sizes, starts, ridge]:
        print(f"  {p}")


if __name__ == "__main__":
    main()
