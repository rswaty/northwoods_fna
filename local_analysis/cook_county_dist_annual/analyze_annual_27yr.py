import glob, rasterio, numpy as np, pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
from scipy import stats

# Map any LF Annual Disturbance VALUE (1999-2025) to FUEL_DIRECTION_1 (+1 Add, -1 Remove, 0 Neutral)
def classify_dist_val(v):
    v = int(v)
    if v in (-9999, -1111, 0):
        return 0
    # LF2024-2025 (2400-2799 scheme)
    if v >= 2400:
        if 2510 <= v <= 2549:
            return 1   # Windthrow (2510-2519) & Insects-Disease (2540-2549) -> Fuel Add
        if (2410 <= v <= 2469) or (2480 <= v <= 2509) or (2700 <= v <= 2709):
            return -1  # Mechanical Remove/Add, Mastication, Fire -> Fuel Remove
        return 0       # 2570-2579, 2720-2739 Mechanical Unknown / Other -> Neutral
    # LF1999-2023 classic scheme
    if 11 <= v <= 19:
        return -1      # Fire (1999-2007)
    if 21 <= v <= 29:
        return -1      # Mechanical (1999-2007)
    if 31 <= v <= 39:
        return 1       # Insects/Disease/Weather (1999-2007)
    # 3-4 digit classic codes (400-1199): tens digit encodes disturbance type!
    # x2x, x3x, x4x (4xx, 7xx, 9xx) = Mechanical Remove (-1)
    # x5x (45x, 75x, 95x) = Mastication (-1)
    # x6x (46x, 76x) = Mechanical Add (-1); 961 = Mechanical Unknown (0)
    # x9x (49x, 79x, 99x) = Fire (-1)
    # 53x, 83x, 103x = Weather/Windthrow (+1)
    # 54x, 84x, 104x = Insects/Disease (+1)
    # 51x, 52x, 81x, 82x, 101x, 102x = Weather/Insects/Disease (+1)
    # 60x, 70x, 110x = Mechanical Unknown / Other (0)
    if (500 <= v <= 599) or (800 <= v <= 899) or (1000 <= v <= 1099):
        return 1       # Biological (Insects/Disease) & Weather/Windthrow -> Fuel Add
    if (420 <= v <= 499) or (720 <= v <= 799) or (920 <= v <= 959) or (990 <= v <= 999):
        return -1      # Fire, Mechanical Remove/Add, Mastication -> Fuel Remove
    if (600 <= v <= 719) or (960 <= v <= 989) or (1100 <= v <= 1199):
        return 0       # Mechanical Unknown / Other -> Neutral
    return 0

def year_from_desc(desc):
    # e.g. LF2001_Dist99_CONUS -> 1999
    tok = desc.split('Dist')[1].split('_')[0]
    yy = int(tok)
    return 1900 + yy if yy >= 90 else 2000 + yy

# Use the common valid mask from LF2016_FDist (1,948,012 acres) so denominator matches!
fdist_tif = 'local_analysis/cook_county_fdist/extracted/jfbb3324df2e94fc59c3e6556153df0fa.tif'
with rasterio.open(fdist_tif) as fsrc:
    px_acres = abs(fsrc.res[0] * fsrc.res[1]) / 4046.8564224
    f16 = fsrc.read(1)
    valid = (f16 != -9999) & (f16 != -1111)
    if fsrc.nodata is not None:
        valid &= (f16 != fsrc.nodata)

n_valid = int(valid.sum())
valid_acres = n_valid * px_acres
print(f"Common valid footprint: {valid_acres:,.0f} acres")

rows = []
for bdir in sorted(['local_analysis/cook_county_dist_annual/batch_1', 'local_analysis/cook_county_dist_annual/batch_2', 'local_analysis/cook_county_dist_annual/batch_3']):
    tif = glob.glob(f'{bdir}/*.tif')[0]
    with rasterio.open(tif) as src:
        for b in range(1, src.count + 1):
            yr = year_from_desc(src.descriptions[b-1])
            arr = src.read(b)[valid]
            vals, cnts = np.unique(arr, return_counts=True)
            add_px = 0
            rem_px = 0
            for v, c in zip(vals, cnts):
                d = classify_dist_val(v)
                if d == 1:
                    add_px += int(c)
                elif d == -1:
                    rem_px += int(c)
            rows.append({
                'year': yr,
                'add_ac': add_px * px_acres,
                'rem_ac': rem_px * px_acres,
                'add_pct': 100.0 * add_px / n_valid,
                'rem_pct': 100.0 * rem_px / n_valid,
            })

df = pd.DataFrame(rows).sort_values('year').reset_index(drop=True)
df['add_10yr_sum_pct'] = df['add_pct'].rolling(10, min_periods=10).sum()
df['rem_10yr_sum_pct'] = df['rem_pct'].rolling(10, min_periods=10).sum()
df.to_csv('local_analysis/cook_county_dist_annual/annual_dist_1999_2025.csv', index=False)
print("\nAnnual Disturbance (1999-2025) on Cook County common footprint:")
print(df[['year', 'add_ac', 'add_pct', 'rem_ac', 'rem_pct']].to_string(index=False))

# Trend tests (Mann-Kendall / Kendall's tau + Theil-Sen robust slope)
tau_add, p_add = stats.kendalltau(df['year'], df['add_pct'])
ts_add = stats.theilslopes(df['add_pct'], df['year'])
tau_rem, p_rem = stats.kendalltau(df['year'], df['rem_pct'])
ts_rem = stats.theilslopes(df['rem_pct'], df['year'])
print(f"\nFuel Add (+1) 1999-2025: Kendall tau={tau_add:+.3f} (p={p_add:.4f}), Theil-Sen slope={ts_add.slope:+.4f}%/yr, mean={df['add_pct'].mean():.2f}%/yr, median={df['add_pct'].median():.2f}%/yr")
print(f"Fuel Rem (-1) 1999-2025: Kendall tau={tau_rem:+.3f} (p={p_rem:.4f}), Theil-Sen slope={ts_rem.slope:+.4f}%/yr, mean={df['rem_pct'].mean():.2f}%/yr, median={df['rem_pct'].median():.2f}%/yr")

# 30-year projection (2026-2055) using 3-year moving-block bootstrap of the 27-year annual series
# Why block bootstrap? Preserves multi-year outbreak autocorrelation (e.g., spruce budworm runs)
# AND produces both annual rates and 10-year rolling cumulative exposure!
rng = np.random.default_rng(42)
n_sim = 5000
horizon = 30
block_len = 3

add_hist = df['add_pct'].values
rem_hist = df['rem_pct'].values
n_hist = len(add_hist)

def block_bootstrap_sim(series, n_sim, horizon, block_len):
    sims = np.zeros((n_sim, horizon))
    n_blocks = int(np.ceil(horizon / block_len))
    max_start = len(series) - block_len
    for s in range(n_sim):
        starts = rng.integers(0, max_start + 1, size=n_blocks)
        seq = np.concatenate([series[st:st+block_len] for st in starts])[:horizon]
        sims[s] = seq
    return sims

# Stationary 27-yr block bootstrap (1999-2025)
sim_add_all = block_bootstrap_sim(add_hist, n_sim, horizon, block_len)
sim_rem_all = block_bootstrap_sim(rem_hist, n_sim, horizon, block_len)

# Also compute recent-era (2011-2025, last 15 yrs) block bootstrap as an "elevated regime" sensitivity
sim_add_rec = block_bootstrap_sim(add_hist[-15:], n_sim, horizon, block_len)

# Compute 10-year rolling cumulative % (capped at 100%, bridging from observed 2016-2025)
def rolling_10yr(hist_tail, sim_future):
    # hist_tail: last 9 observed years (2017-2025)
    full = np.hstack([np.tile(hist_tail, (sim_future.shape[0], 1)), sim_future])
    # Rolling 10-yr sum for each future year t=0..29
    roll = np.zeros_like(sim_future)
    for t in range(sim_future.shape[1]):
        roll[:, t] = np.minimum(100.0, full[:, t:t+10].sum(axis=1))
    return roll

roll_add_all = rolling_10yr(add_hist[-9:], sim_add_all)
roll_add_rec = rolling_10yr(add_hist[-9:], sim_add_rec)
roll_rem_all = rolling_10yr(rem_hist[-9:], sim_rem_all)

proj_years = np.arange(2026, 2056)

print("\n30-Year Projection (2055) from 27-yr Annual Disturbance:")
print(f"  Fuel Add 10-yr rolling (1999-2025 stationary): median={np.median(roll_add_all[:,-1]):.1f}% (10th-90th: {np.percentile(roll_add_all[:,-1],10):.1f}%-{np.percentile(roll_add_all[:,-1],90):.1f}%)")
print(f"  Fuel Add 10-yr rolling (2011-2025 recent regime): median={np.median(roll_add_rec[:,-1]):.1f}% (10th-90th: {np.percentile(roll_add_rec[:,-1],10):.1f}%-{np.percentile(roll_add_rec[:,-1],90):.1f}%)")
print(f"  Fuel Rem 10-yr rolling (1999-2025 stationary): median={np.median(roll_rem_all[:,-1]):.1f}% (10th-90th: {np.percentile(roll_rem_all[:,-1],10):.1f}%-{np.percentile(roll_rem_all[:,-1],90):.1f}%)")

# Plot 2x2 figure: Top row = Observed Annual % (1999-2025), Bottom row = 10-yr Rolling Footprint + 30-yr Projection
plt.style.use('seaborn-v0_8-whitegrid')
fig, axes = plt.subplots(2, 2, figsize=(14, 9.2), dpi=180)

# Top-left: Annual Fuel Add (1999-2025)
ax = axes[0, 0]
ax.bar(df['year'], df['add_pct'], color='#b86b35', alpha=0.85, width=0.75, label='Observed annual Fuel Add (+1)')
ax.axhline(df['add_pct'].mean(), color='#5c2808', ls='--', lw=1.4, label=f"27-yr mean ({df['add_pct'].mean():.2f}%/yr)")
ax.set_title('Observed Annual Fuel-Adding Disturbance (1999–2025)', fontsize=11, fontweight='bold')
ax.set_ylabel('% of Mapped Footprint / yr')
ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax.legend(fontsize=8.5, frameon=True, loc='upper left')

# Top-right: Annual Fuel Remove (1999-2025)
ax = axes[0, 1]
ax.bar(df['year'], df['rem_pct'], color='#2e7d32', alpha=0.85, width=0.75, label='Observed annual Fuel Remove (-1)')
ax.axhline(df['rem_pct'].mean(), color='#0d3b14', ls='--', lw=1.4, label=f"27-yr mean ({df['rem_pct'].mean():.2f}%/yr)")
ax.set_title('Observed Annual Fuel-Removing Disturbance (1999–2025)', fontsize=11, fontweight='bold')
ax.set_ylabel('% of Mapped Footprint / yr')
ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=1))
ax.legend(fontsize=8.5, frameon=True, loc='upper left')

# Bottom-left: 10-yr Rolling Fuel Add + 30-yr Projection
ax = axes[1, 0]
obs_roll = df.dropna(subset=['add_10yr_sum_pct'])
ax.fill_between(proj_years, np.percentile(roll_add_rec, 10, axis=0), np.percentile(roll_add_rec, 90, axis=0),
                color='#d35400', alpha=0.18, label='Recent-regime (2011–25) 10th–90th pct')
ax.plot(proj_years, np.median(roll_add_rec, axis=0), color='#c0392b', lw=2.2, ls='--', label='Recent-regime (2011–25) median')
ax.fill_between(proj_years, np.percentile(roll_add_all, 10, axis=0), np.percentile(roll_add_all, 90, axis=0),
                color='#8c4314', alpha=0.22, label='Full 27-yr (1999–25) 10th–90th pct')
ax.plot(proj_years, np.median(roll_add_all, axis=0), color='#5c2808', lw=2.4, label='Full 27-yr (1999–25) median')
ax.plot(obs_roll['year'], obs_roll['add_10yr_sum_pct'], 'o-', color='#1a1a1a', lw=2.0, ms=4.5, zorder=5, label='Observed 10-yr rolling sum (2008–25)')
ax.axvline(2025, color='#444', lw=1, ls='-.', alpha=0.6)
ax.set_title('10-Yr Rolling Fuel-Adding Footprint & 30-Yr Projection', fontsize=11, fontweight='bold')
ax.set_xlabel('Year')
ax.set_ylabel('10-Yr Cumulative % of Footprint')
ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax.set_xlim(2007, 2056)
ax.legend(fontsize=8, frameon=True, loc='upper left')

# Bottom-right: 10-yr Rolling Fuel Remove + 30-yr Projection
ax = axes[1, 1]
obs_roll_r = df.dropna(subset=['rem_10yr_sum_pct'])
ax.fill_between(proj_years, np.percentile(roll_rem_all, 10, axis=0), np.percentile(roll_rem_all, 90, axis=0),
                color='#2e7d32', alpha=0.22, label='Full 27-yr (1999–25) 10th–90th pct')
ax.plot(proj_years, np.median(roll_rem_all, axis=0), color='#1b5e20', lw=2.4, label='Full 27-yr (1999–25) median')
ax.plot(obs_roll_r['year'], obs_roll_r['rem_10yr_sum_pct'], 'o-', color='#0d3b14', lw=2.0, ms=4.5, zorder=5, label='Observed 10-yr rolling sum (2008–25)')
ax.axvline(2025, color='#444', lw=1, ls='-.', alpha=0.6)
ax.set_title('10-Yr Rolling Fuel-Removing Footprint & 30-Yr Projection', fontsize=11, fontweight='bold')
ax.set_xlabel('Year')
ax.set_ylabel('10-Yr Cumulative % of Footprint')
ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax.set_xlim(2007, 2056)
ax.legend(fontsize=8, frameon=True, loc='upper left')

fig.suptitle('Cook County, MN (Bounding Box) — LANDFIRE Annual Disturbance (1999–2025) & 30-Year Block-Bootstrap Projection',
             fontsize=13, fontweight='bold', y=1.01)
plt.tight_layout()
out_png = 'local_analysis/cook_county_dist_annual/cook_county_annual_dist_30yr_projection.png'
plt.savefig(out_png, bbox_inches='tight')
print(f"\nSaved chart to {out_png}")
