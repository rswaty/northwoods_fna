import glob, rasterio, numpy as np, pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick

# 1. Measure exact UNIQUE pixels hit by Fuel Add (+1) in 2021-2025 on the common valid mask
fdist_tif = 'local_analysis/cook_county_fdist/extracted/jfbb3324df2e94fc59c3e6556153df0fa.tif'
b3_tif = glob.glob('local_analysis/cook_county_dist_annual/batch_3/*.tif')[0]

with rasterio.open(fdist_tif) as fsrc:
    px_acres = abs(fsrc.res[0] * fsrc.res[1]) / 4046.8564224
    f16 = fsrc.read(1)
    valid = (f16 != -9999) & (f16 != -1111)
    if fsrc.nodata is not None:
        valid &= (f16 != fsrc.nodata)
n_valid = int(valid.sum())
valid_acres = n_valid * px_acres

def is_fuel_add(arr):
    # 2021-2023 classic (500-599, 800-899, 1000-1099) or 2024-2025 (2510-2549)
    return ((arr >= 500) & (arr <= 599)) | ((arr >= 800) & (arr <= 899)) | ((arr >= 1000) & (arr <= 1099)) | ((arr >= 2510) & (arr <= 2549))

with rasterio.open(b3_tif) as s3:
    # Bands 5..9 are 2021..2025
    ever_hit = np.zeros(n_valid, dtype=bool)
    hit_counts = np.zeros(n_valid, dtype=np.int8)
    for b, yr in zip(range(5, 10), range(2021, 2026)):
        m = is_fuel_add(s3.read(b)[valid])
        ever_hit |= m
        hit_counts += m.astype(np.int8)

unique_21_25_pct = 100.0 * ever_hit.mean()
unique_21_25_ac = ever_hit.sum() * px_acres
multi_hit_pct = 100.0 * (hit_counts >= 2).sum() / ever_hit.sum()
print(f"2021-2025 Unique Fuel-Add footprint: {unique_21_25_ac:,.0f} ac ({unique_21_25_pct:.2f}% of landscape)")
print(f"  Share of hit pixels hit >=2 years (repeat defoliation): {multi_hit_pct:.1f}%")

# Load 1999-2025 annual series
df = pd.read_csv('local_analysis/cook_county_dist_annual/annual_dist_1999_2025.csv')

# 2. Host-Limited Ecological Model (2026-2055)
# Structure:
#   - Susceptible spruce-fir host pool (H_total): ~16% to 22% of Cook County footprint
#     (since 13.5-15% unique acres already hit in 2021-2025, remaining susceptible host in 2025 is small: ~2-7%).
#   - Outbreak periodicity: Eastern spruce budworm in Laurentian Mixed Forest cycles every 30-40 years
#     (outbreak active phase ~6-8 yrs; host recovery/immature phase ~25-35 yrs before regenerating fir/spruce
#     re-enters susceptible canopy/midstory).
#   - Dead-fuel persistence window: 10 years (matches LANDFIRE FDist 10-yr fuel adjustment window).
#   - Background windthrow (non-host-limited): stochastic Poisson/empirical events (~0.15%/yr mean, occasional
#     derecho-scale pulse like 1999's 2.8%).
#
# Simulate 3,000 ecological trajectories (2026-2055) varying:
#   - Total susceptible host pool H_total ~ Uniform(16%, 22%) of landscape
#   - Host recovery / cycle period T_cycle ~ Uniform(30, 40) years (from 2021 outbreak onset)
#   - Outbreak tail duration after 2025 ~ Uniform(1, 3) years to exhaust remaining susceptible host
#   - Stochastic windthrow background (independent of budworm host pool)

rng = np.random.default_rng(42)
n_sim = 3000
years_proj = np.arange(2026, 2056)
horizon = len(years_proj)

# Observed unique-acre approximate annual new mortality (2021-2025) scaled to unique footprint
obs_21_25 = df[df['year'] >= 2021]['add_pct'].values
scale_unique = unique_21_25_pct / obs_21_25.sum()
obs_unique_new = np.zeros(27)
obs_unique_new[:22] = df['add_pct'].values[:22]  # pre-2021 mostly single-hit events (e.g. 1999 blowdown)
obs_unique_new[22:] = obs_21_25 * scale_unique

sim_annual_new = np.zeros((n_sim, horizon))
sim_dead_fuel_10yr = np.zeros((n_sim, horizon))

for s in range(n_sim):
    H_total = rng.uniform(16.0, 22.0)               # % of landscape in susceptible spruce-fir host
    rem_host = max(0.5, H_total - unique_21_25_pct) # remaining susceptible host at end of 2025
    T_cycle = rng.uniform(30.0, 40.0)               # outbreak return interval (years from 2021 onset)
    next_peak_yr = 2021.0 + T_cycle                 # next outbreak peak (~2051-2061)
    next_width = rng.uniform(2.0, 3.5)              # Gaussian width of next outbreak wave (yrs)
    next_amp = rng.uniform(0.75, 1.15) * H_total    # total host killed in next wave (climate may amplify)

    # Tail of current outbreak (2026-2028) decays exponentially as remaining host is exhausted
    tail_rate = rng.uniform(0.45, 0.70)
    avail = rem_host

    ann = np.zeros(horizon)
    for t, yr in enumerate(years_proj):
        # 1) Tail of current 2021-2025 budworm wave (host-limited)
        tail_mort = avail * tail_rate
        avail = max(0.0, avail - tail_mort)

        # 2) Next budworm cycle building as regenerating fir/spruce reaches susceptible size
        # Gaussian wave centered at next_peak_yr
        wave_pdf = np.exp(-0.5 * ((yr - next_peak_yr) / next_width) ** 2) / (next_width * np.sqrt(2 * np.pi))
        next_mort = next_amp * wave_pdf

        # 3) Non-host-limited windthrow / blowdown (stochastic: ~96% quiet ~0.03%, ~4% derecho 1.5-3.5%)
        if rng.random() < 0.04:
            wind = rng.uniform(1.5, 3.5)
        else:
            wind = rng.uniform(0.01, 0.06)

        ann[t] = tail_mort + next_mort + wind

    sim_annual_new[s] = ann
    # 10-year dead-fuel rolling window (unique acres in 10-yr FDist window)
    full_series = np.concatenate([obs_unique_new[-9:], ann])
    for t in range(horizon):
        sim_dead_fuel_10yr[s, t] = min(H_total + 4.0, full_series[t:t+10].sum())

# Observed 10-yr rolling unique-scaled dead-fuel window (2008-2025)
obs_10yr_unique = pd.Series(obs_unique_new).rolling(10).sum().values
obs_years = df['year'].values

print("\nEcological Host-Limited 30-Yr Projection (Fuel Add, unique-acre 10-yr dead-fuel window):")
for yr_check in [2026, 2030, 2035, 2040, 2045, 2050, 2055]:
    idx = yr_check - 2026
    med = np.median(sim_dead_fuel_10yr[:, idx])
    p10 = np.percentile(sim_dead_fuel_10yr[:, idx], 10)
    p90 = np.percentile(sim_dead_fuel_10yr[:, idx], 90)
    print(f"  {yr_check}: median={med:5.1f}%  (10th-90th: {p10:4.1f}% - {p90:5.1f}%)")

# Plot 2-panel ecological figure
plt.style.use('seaborn-v0_8-whitegrid')
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5), dpi=180)

# Panel A: Annual New Fuel-Adding Mortality (Unique-Scaled)
ax1.bar(obs_years, obs_unique_new, color='#8c4314', alpha=0.85, width=0.75, label='Observed annual (unique-scaled, 1999–2025)')
ax1.fill_between(years_proj, np.percentile(sim_annual_new, 10, axis=0), np.percentile(sim_annual_new, 90, axis=0),
                 color='#d35400', alpha=0.22, label='Ecological model 10th–90th pct')
ax1.plot(years_proj, np.median(sim_annual_new, axis=0), color='#a04000', lw=2.3, label='Ecological model median')
ax1.axvline(2025.5, color='#444', lw=1, ls='-.', alpha=0.7)
ax1.annotate('1999\nDerecho', xy=(1999, 2.8), xytext=(2000.5, 4.2),
             arrowprops=dict(arrowstyle='->', color='#444', lw=0.8), fontsize=8.5)
ax1.annotate('2021–25\nBudworm\noutbreak', xy=(2024, obs_unique_new[-2]), xytext=(2012, 5.5),
             arrowprops=dict(arrowstyle='->', color='#444', lw=0.8), fontsize=8.5)
ax1.annotate('Host-depleted\ntrough\n(windthrow only)', xy=(2038, 0.2), xytext=(2032, 3.0),
             arrowprops=dict(arrowstyle='->', color='#444', lw=0.8), fontsize=8.5)
ax1.annotate('Next cycle\nbuilding\n(30–40 yr)', xy=(2053, np.median(sim_annual_new[:, -3])), xytext=(2043, 5.0),
             arrowprops=dict(arrowstyle='->', color='#444', lw=0.8), fontsize=8.5)
ax1.set_title('Annual New Fuel-Adding Disturbance (Host-Limited)', fontsize=11.5, fontweight='bold')
ax1.set_xlabel('Year')
ax1.set_ylabel('% of Landscape / yr (Unique Acres)')
ax1.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax1.set_xlim(1998, 2056)
ax1.legend(fontsize=8, frameon=True, loc='upper left')

# Panel B: 10-Year Dead-Fuel Window (FDist Equivalent)
mask_obs = ~np.isnan(obs_10yr_unique)
ax2.fill_between(years_proj, np.percentile(sim_dead_fuel_10yr, 10, axis=0), np.percentile(sim_dead_fuel_10yr, 90, axis=0),
                 color='#b86b35', alpha=0.22, label='Ecological model 10th–90th pct')
ax2.plot(years_proj, np.median(sim_dead_fuel_10yr, axis=0), color='#8c4314', lw=2.4, label='Ecological model median')
ax2.plot(obs_years[mask_obs], obs_10yr_unique[mask_obs], 'o-', color='#1a1a1a', lw=2.0, ms=4.5, zorder=5, label='Observed 10-yr dead-fuel footprint (2008–25)')
ax2.axvline(2025.5, color='#444', lw=1, ls='-.', alpha=0.7)
ax2.annotate('Dead fir stays\nin 10-yr fuel\nwindow (~2026–33)', xy=(2029, np.median(sim_dead_fuel_10yr[:, 3])), xytext=(2028, 21),
             arrowprops=dict(arrowstyle='->', color='#444', lw=0.8), fontsize=8.5)
ax2.annotate('Dead wood\ndecays out;\nhost regrowing', xy=(2040, np.median(sim_dead_fuel_10yr[:, 14])), xytext=(2036, 9),
             arrowprops=dict(arrowstyle='->', color='#444', lw=0.8), fontsize=8.5)
ax2.set_title('10-Year Dead-Fuel Footprint (FDist Equivalent)', fontsize=11.5, fontweight='bold')
ax2.set_xlabel('Year')
ax2.set_ylabel('% of Landscape in 10-Yr Dead-Fuel Window')
ax2.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax2.set_xlim(2007, 2056)
ax2.set_ylim(0, 26)
ax2.legend(fontsize=8, frameon=True, loc='upper left')

fig.suptitle('Cook County, MN — Ecological Host-Limited Fuel-Add Projection (Spruce Budworm 30–40 Yr Cycle + Stochastic Windthrow)',
             fontsize=12.5, fontweight='bold', y=1.01)
plt.tight_layout()
out_png = 'local_analysis/cook_county_dist_annual/cook_county_ecological_30yr_projection.png'
plt.savefig(out_png, bbox_inches='tight')
print(f"\nSaved ecological chart to {out_png}")
