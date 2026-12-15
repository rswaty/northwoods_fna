# Local data notes

Put **rasters and bulky downloads** under `data/rasters/` or in your ArcGIS Pro file geodatabase.
Those paths are gitignored — never commit them.

## v1 inputs (local / Pro)

| Input | Notes |
|-------|--------|
| WFE hexes | Vectors — may also live in `data/hex/` (OK to commit) |
| WRTC Building Density | **Primary** people layer (MI/WI/MN; homes, cabins, other ≥40 m²). See `config/WRTC_DATASETS.md` |
| WRTC Housing Unit Density | **Context map** companion (Census housing units); not scored |
| WRTC HU Risk / Exposure | Optional companions (not scored — avoid double-counting WFE) |
| LANDFIRE EVT | Peat + plantation flags only |
| PAD-US | Filter to **GAP Status 1–3** in zonal step |
| TNC Resilient Lands | Optional later — not required for v1 |
| Recreation | Deferred |

Point `config/paths.local.yaml` at clipped layers in the Pro project.

## Short fire occurrence (optional refresh)

Karen Short FPA FOD 7th ed (1992–2024) downloads under `data/raw/fod/` (gitignored).
Clip + figures: `python3 src/fire_occurrence_refresh.py`  
Uses `_northwoods/inputs/northwoods.shp` (AOI + 10 km). Writes charts to `outputs/maps/` and `presentations/`, and refreshes the companion northwoods `recent` page inputs when that clone is present.
