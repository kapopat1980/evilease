"""Screen-off energy analysis. Usage: python analyze_energy.py results/screenoff_*.json
Each file holds one run: {"battery_<A_lease|B_server|C_lease_light>_screenoff": {...}, ...} as copied from the app.
Reports per mode: n, mean, SD, 95% CI of charge used (uAh) and uAh per decision; pairwise Welch differences. With n = 2 or 3 per mode the CIs are wide: read them, do not over-read a p-value."""
import json, sys, glob, itertools
import numpy as np
from scipy import stats

runs = {}
for pat in sys.argv[1:]:
    for f in sorted(glob.glob(pat)):
        d = json.load(open(f))
        for k, v in d.items():
            if k.startswith("battery_") and k.endswith("_screenoff") and isinstance(v, dict):
                mode = k[len("battery_"):-len("_screenoff")]
                runs.setdefault(mode, []).append(dict(v, file=f))
def ci(x):
    x = np.asarray(x, float)
    return (stats.t.ppf(.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 1 else float("nan")
print("mode | n | charge used uAh mean ± 95% CI (SD) | uAh per decision | decisions | msgs | signatures")
for m, rs in sorted(runs.items()):
    u = [r["charge_used_uah"] for r in rs]; pd_ = [r["charge_used_uah"] / r["decisions"] for r in rs]
    print(f"{m} | {len(rs)} | {np.mean(u):,.0f} ± {ci(u):,.0f} ({np.std(u, ddof=1) if len(u) > 1 else float('nan'):,.0f}) | {np.mean(pd_):.1f} | {np.mean([r['decisions'] for r in rs]):.0f} | {np.mean([r['server_messages'] for r in rs]):.0f} | {np.mean([r.get('pop_signatures', float('nan')) for r in rs]):.0f}")
    for r in rs: print("   ", r["file"], r["charge_used_uah"], f"{r['pct_start']}->{r['pct_end']}%", r.get("wall_start", ""))
print("\npairwise differences in uAh per decision (first minus second), Welch t")
for a, b in itertools.combinations(sorted(runs), 2):
    x = [r["charge_used_uah"] / r["decisions"] for r in runs[a]]; y = [r["charge_used_uah"] / r["decisions"] for r in runs[b]]
    d = np.mean(x) - np.mean(y)
    if len(x) > 1 and len(y) > 1:
        t = stats.ttest_ind(x, y, equal_var=False); se = np.sqrt(np.var(x, ddof=1) / len(x) + np.var(y, ddof=1) / len(y))
        print(f"{a} - {b}: {d:+.1f} uAh/decision ({100 * d / np.mean(y):+.1f}%), p = {t.pvalue:.3f}, se {se:.1f}")
    else:
        print(f"{a} - {b}: {d:+.1f} uAh/decision ({100 * d / np.mean(y):+.1f}%), n too small for a test")
