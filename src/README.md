# Python scripts (ArcGIS Pro)

Run in order from **ArcGIS Pro Python** (Python window, Notebook, or Pro `python.exe`).

| Script | Purpose |
|--------|---------|
| `01_check_paths.py` | Validate `config/paths.local.yaml` |
| `02_zonal_wrtc.py` | WRTC **Building Density** (primary) → `WRTC_BLDG_DENSITY_MEAN`; optional **Housing Unit Density** / Risk / Exposure (Context only) |
| `03_zonal_evt_padus.py` | EVT **top 3 by area** (+ majority); PAD → `PADUS_FRAC` (**context**); BpS/MFRI; FDist → `FDIST_FUEL_DELTA` |
| `04_score_actions.py` | Action cascade + `PEOPLE_CAT` + scores; **Goldilocks = people_first** |
| `05_export_hex_geojson.py` | Write `outputs/hex/` for GitHub / Quarto |
| `rescore_hex_exports.py` | Offline rescore of exported hex CSV/GeoJSON (no ArcGIS) |
| `bivariate_wfe_building.py` | WFE × building-density 3×3 map (no ArcGIS) |
| `fire_occurrence_refresh.py` | Clip Short FOD to AOI; rebuild occurrence charts / northwoods recent inputs |

## Setup

```text
copy config\paths.example.yaml config\paths.local.yaml
```

Point paths at Pro GDB / clipped rasters (including **FDist** as `landfire_fdist`). See `config/WRTC_DATASETS.md`.

## v1 scoring behavior

**Actions** (`lib/action_assign.py` — first match):

1. Plantation → `value_to_protect_from_fire`
2. Peat → `wetlands_assess_locally`
3. High/VH WFE + Moderate/High/VH buildings, or Moderate WFE + Very High buildings → `treat_fire_risk_for_people` ("Treat fire risk near communities")
4. High/VH WFE → `ecosystem_health_focus`
5. Pine/oak in EVT top 3 + buildings Moderate/Low/VL → `ecosystem_health_focus`
6. Else → `defer_monitor`

"Buildings" = `PEOPLE_CAT`, AOI quintiles of building density (a proxy for people).
PAD / BpS / EVT_FIRE / FDist do **not** pick the action. Fuel is a map layer and a Goldilocks score multiplier.

**Scores** (all written on the working hex FC):

| Field | Preset |
|-------|--------|
| `PEOPLE_CAT` | AOI quintiles of WRTC HU Density (Very Low … Very High) |
| `SCORE_PEOPLE` | `people_first` — **default Goldilocks** (density + WFE + plantation; no fuel) |
| `SCORE_PLANTATION` | `plantation_asset_first` |
| `SCORE_PAD` | legacy preset label — **PAD weight unused** |
| `SCORE_BALANCED` | `balanced` |
| `GOLDILOCKS_5` / `_10` / `_15` | Top 5/10/15% by **`SCORE_PEOPLE`** (defer + wetlands excluded; **AOI-wide**) |
| `GOLDILOCKS_PRIORITY` | 0–3: 3=top5%, 2=top10%, 1=top15%, 0=rest (defers and wetlands always 0) |

Goldilocks excludes `defer_monitor` and `wetlands_assess_locally`.

### When to re-run

| Change | Scripts |
|--------|---------|
| Action / score / Goldilocks only | **04 → 05** |
| First FDist path or EVT/PAD/BpS inputs | **03 → 04 → 05** |
| WRTC inputs changed | from 02 onward |

## Notes

- Spatial Analyst required for zonal steps.
- Until EVT codes are listed in `config/evt_rules_draft.csv`, peat/plantation flags stay off; actions still follow HU Density + WFE.
- Score fields use raw density/WFE scales initially — normalize after the first real run if needed.
- Do **not** use HU Risk as the people term (wildfire already in WFE).
- Commit hex GeoJSON only; never rasters or the `.aprx`.
