import os
import numpy as np
import pandas as pd
import rasterio
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick

# 1. Load lookup table from previous work
lut = pd.read_csv('other_outputs/LF2024_FDist.csv')
val_to_dir = dict(zip(lut['VALUE'], lut['FUEL_DIRECTION_1']))

tif = 'local_analysis/cook_county_fdist/extracted/jfbb3324df2e94fc59c3e6556153df0fa.tif'
years = [2016, 2023, 2024, 2025]

# State encoding: 0 = No Disturbance / Neutral, 1 = Fuel Add (+1), 2 = Fuel Remove (-1)
with rasterio.open(tif) as src:
    px_acres = abs(src.res[0] * src.res[1]) / 4046.8564224
    raw_bands = [src.read(i) for i in range(1, 5)]
    nodata = src.nodata

# Common valid mask across all 4 years
valid = np.ones_like(raw_bands[0], dtype=bool)
for arr in raw_bands:
    valid &= (arr != -9999) & (arr != -1111)
    if nodata is not None:
        valid &= (arr != nodata)

n_valid = int(valid.sum())
valid_acres = n_valid * px_acres
print(f"Common valid mapped footprint: {n_valid:,} pixels ({valid_acres:,.0f} acres)")

# Reclassify each band into states on the common valid mask
# Build vectorized lookup
max_val = max(int(arr[valid].max()) for arr in raw_bands)
lut_arr = np.zeros(max_val + 1, dtype=np.int8)
for v, d in val_to_dir.items():
    if 0 <= v <= max_val:
        if d == 1:
            lut_arr[v] = 1   # Fuel Add
        elif d == -1:
            lut_arr[v] = 2   # Fuel Remove
        else:
            lut_arr[v] = 0   # No Disturbance / Neutral

states = [lut_arr[arr[valid]] for arr in raw_bands]

# Historical summary
hist_rows = []
for yr, st in zip(years, states):
    p_none = (st == 0).mean()
    p_add = (st == 1).mean()
    p_rem = (st == 2).mean()
    hist_rows.append({
        'year': yr,
        'fuel_add_pct': p_add * 100,
        'fuel_rem_pct': p_rem * 100,
        'neutral_pct': p_none * 100,
        'fuel_add_ac': p_add * valid_acres,
        'fuel_rem_ac': p_rem * valid_acres,
        'net_delta': p_add - p_rem
    })
hist_df = pd.DataFrame(hist_rows)
print("\nHistorical FDist on common valid mask:")
print(hist_df.to_string(index=False))

# Empirical 1-year transition matrices (3x3: rows=from, cols=to)
def trans_matrix(s_from, s_to):
    M = np.zeros((3, 3), dtype=np.float64)
    for i in range(3):
        mask = (s_from == i)
        cnt = mask.sum()
        if cnt > 0:
            for j in range(3):
                M[i, j] = (s_to[mask] == j).sum() / cnt
        else:
            M[i, i] = 1.0
    return M

P_23_24 = trans_matrix(states[1], states[2])
P_24_25 = trans_matrix(states[2], states[3])

print("\nEmpirical 1-yr transition matrix 2023->2024 (rows: None, Add, Rem):")
print(np.round(P_23_24, 5))
print("\nEmpirical 1-yr transition matrix 2024->2025 (rows: None, Add, Rem):")
print(np.round(P_24_25, 5))

# Also construct a low-activity / baseline 1-yr transition matrix from 2016->2023 (7-yr average)
# For 2016->2023, annualize new Fuel Add and Fuel Remove entry rates, with 10-yr FDist expiration (~0.10/yr)
p_add_2023 = (states[1] == 1).mean()
p_rem_2023 = (states[1] == 2).mean()
# Annual entry rate to reach 2023 10-yr footprint from 2016 over 7 yrs (approx p / 7 for add, p / 10 for rem)
r_add_base = p_add_2023 / 7.0
r_rem_base = p_rem_2023 / 10.0
P_base = np.array([
    [1.0 - r_add_base - r_rem_base, r_add_base, r_rem_base],
    [0.10, 0.90 - r_rem_base, r_rem_base],
    [0.10, r_add_base, 0.90 - r_add_base]
], dtype=np.float64)

# Note: In 2024->2025, FDist expiration of older Fuel Add pixels is already partially visible,
# but because the budworm pulse is recent (mostly 1-5 yr bin), we enforce a floor of 10%/yr
# expiration (10-yr rolling window property of FDist) in long-run projections so Fuel Add
# cannot stay permanently stuck above its 10-yr rolling equilibrium.
def with_10yr_expiry(P):
    Q = P.copy()
    # Ensure at least 0.10/yr exit from disturbed states back to Neutral/None (10-yr FDist window)
    for s in (1, 2):
        if Q[s, 0] < 0.10:
            deficit = 0.10 - Q[s, 0]
            Q[s, 0] = 0.10
            Q[s, s] = max(0.0, Q[s, s] - deficit)
            Q[s] /= Q[s].sum()
    return Q

P_active_steady = with_10yr_expiry(P_24_25)
P_pulse = with_10yr_expiry(P_23_24)

# 30-year projection (2026..2055)
proj_years = np.arange(2025, 2056)  # 2025 (observed) + 30 years
n_steps = len(proj_years) - 1
v0 = np.array([(states[3] == 0).mean(), (states[3] == 1).mean(), (states[3] == 2).mean()])

def run_det(P, v_init, steps):
    out = np.zeros((steps + 1, 3))
    out[0] = v_init
    for t in range(steps):
        out[t + 1] = out[t] @ P
    return out

# Deterministic scenarios
traj_low = run_det(P_base, v0, n_steps)           # Return to 2016-2023 baseline rate
traj_high = run_det(P_active_steady, v0, n_steps) # Sustained 2024-2025 active rate (with 10-yr expiry)

# Monte Carlo regime-switching ensemble (2,000 runs):
# Each year draws from observed regimes: 50% baseline (2016-2023), 35% active steady (2024-2025), 15% pulse (2023-2024)
rng = np.random.default_rng(42)
n_sim = 2000
sims = np.zeros((n_sim, n_steps + 1, 3))
sims[:, 0, :] = v0
regimes = [P_base, P_active_steady, P_pulse]
probs = [0.50, 0.35, 0.15]

for s in range(n_sim):
    choices = rng.choice(3, size=n_steps, p=probs)
    v = v0.copy()
    for t in range(n_steps):
        v = v @ regimes[choices[t]]
        sims[s, t + 1] = v

mc_med = np.median(sims, axis=0)
mc_p10 = np.percentile(sims, 10, axis=0)
mc_p90 = np.percentile(sims, 90, axis=0)

print("\n30-Year Projection Summary (2055):")
print(f"  Fuel Add (+1) 2025 observed: {v0[1]*100:.2f}% ({v0[1]*valid_acres:,.0f} ac)")
print(f"  Fuel Add (+1) 2055 MC median: {mc_med[-1,1]*100:.2f}% (10th-90th: {mc_p10[-1,1]*100:.2f}% - {mc_p90[-1,1]*100:.2f}%)")
print(f"  Fuel Add (+1) 2055 Baseline-return: {traj_low[-1,1]*100:.2f}% | Sustained-active: {traj_high[-1,1]*100:.2f}%")
print(f"  Fuel Remove (-1) 2025 observed: {v0[2]*100:.2f}% ({v0[2]*valid_acres:,.0f} ac)")
print(f"  Fuel Remove (-1) 2055 MC median: {mc_med[-1,2]*100:.2f}% (10th-90th: {mc_p10[-1,2]*100:.2f}% - {mc_p90[-1,2]*100:.2f}%)")

# Save projection table
proj_df = pd.DataFrame({
    'year': proj_years,
    'add_med_pct': mc_med[:, 1] * 100,
    'add_p10_pct': mc_p10[:, 1] * 100,
    'add_p90_pct': mc_p90[:, 1] * 100,
    'add_low_pct': traj_low[:, 1] * 100,
    'add_high_pct': traj_high[:, 1] * 100,
    'rem_med_pct': mc_med[:, 2] * 100,
    'rem_p10_pct': mc_p10[:, 2] * 100,
    'rem_p90_pct': mc_p90[:, 2] * 100,
})
proj_df.to_csv('local_analysis/cook_county_fdist/projection_30yr.csv', index=False)

# Plot
plt.style.use('seaborn-v0_8-whitegrid')
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.4), dpi=180)

# Panel A: Fuel Add (+1)
ax1.fill_between(proj_years, mc_p10[:, 1]*100, mc_p90[:, 1]*100, color='#b86b35', alpha=0.22, label='Regime-switching 10th–90th pct')
ax1.plot(proj_years, mc_med[:, 1]*100, color='#8c4314', lw=2.4, label='Regime-switching median')
ax1.plot(proj_years, traj_high[:, 1]*100, color='#c0392b', lw=1.4, ls='--', label='Sustained 2024–25 active rate')
ax1.plot(proj_years, traj_low[:, 1]*100, color='#7f8c8d', lw=1.4, ls=':', label='Return to 2016–23 baseline rate')
ax1.plot(hist_df['year'], hist_df['fuel_add_pct'], 'o-', color='#2c1810', lw=2.0, ms=6, zorder=5, label='Observed LF FDist (4 snapshots)')
ax1.axvline(2025, color='#444444', lw=1, ls='-.', alpha=0.6)
ax1.set_title('Fuel-Adding Disturbance (+1: Insects/Disease & Windthrow)', fontsize=11.5, fontweight='bold', pad=10)
ax1.set_xlabel('Year')
ax1.set_ylabel('% of Common Mapped Footprint (1.95M ac)')
ax1.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax1.set_xlim(2015, 2056)
ax1.set_ylim(0, max(25, mc_p90[:, 1].max()*100 + 3))
ax1.legend(frameon=True, fontsize=8.5, loc='upper left')

# Panel B: Fuel Remove (-1)
ax2.fill_between(proj_years, mc_p10[:, 2]*100, mc_p90[:, 2]*100, color='#2e7d32', alpha=0.22, label='Regime-switching 10th–90th pct')
ax2.plot(proj_years, mc_med[:, 2]*100, color='#1b5e20', lw=2.4, label='Regime-switching median')
ax2.plot(proj_years, traj_high[:, 2]*100, color='#27ae60', lw=1.4, ls='--', label='Sustained 2024–25 active rate')
ax2.plot(proj_years, traj_low[:, 2]*100, color='#7f8c8d', lw=1.4, ls=':', label='Return to 2016–23 baseline rate')
ax2.plot(hist_df['year'], hist_df['fuel_rem_pct'], 'o-', color='#0d3b14', lw=2.0, ms=6, zorder=5, label='Observed LF FDist (4 snapshots)')
ax2.axvline(2025, color='#444444', lw=1, ls='-.', alpha=0.6)
ax2.set_title('Fuel-Removing Disturbance (-1: Fire, Mech. Remove/Add, Mastic.)', fontsize=11.5, fontweight='bold', pad=10)
ax2.set_xlabel('Year')
ax2.set_ylabel('% of Common Mapped Footprint (1.95M ac)')
ax2.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=1))
ax2.set_xlim(2015, 2056)
ax2.set_ylim(0, max(4.0, mc_p90[:, 2].max()*100 + 0.8))
ax2.legend(frameon=True, fontsize=8.5, loc='upper left')

fig.suptitle('Cook County, MN (Bounding Box) — LANDFIRE FDist 10-Year Rolling Footprint & 30-Year Bounded Projection',
             fontsize=13, fontweight='bold', y=1.01)
plt.tight_layout()
out_png = 'local_analysis/cook_county_fdist/cook_county_fdist_30yr_projection.png'
plt.savefig(out_png, bbox_inches='tight')
print(f"\nSaved chart to {out_png}")
