"""v9: short-lifetime bearer tokens (0.5, 2, 5 min) versus margin-derived lease, NEW seeds 25000-25029."""
import json
from multiprocessing import Pool
import numpy as np
from scipy import stats
import run as R

NEW = list(range(25000, 25030))
VARIANTS = {"EviLease lease (margin-derived, re-check)": {},
            "Bearer token 0.5 min (no re-check)": dict(lease_fixed=0.5, lease_recheck=False),
            "Bearer token 2 min (no re-check)": dict(lease_fixed=2.0, lease_recheck=False),
            "Bearer token 5 min (no re-check)": dict(lease_fixed=5.0, lease_recheck=False),
            "Fixed lease 2 min with re-check": dict(lease_fixed=2.0)}
def calib(pool, extra):
    lo, hi = -0.3, 0.3
    for _ in range(11):
        mid = (lo + hi) / 2
        f = np.mean([r["FPR"] for r in R.run(pool, ("EL", dict(extra, offset=mid)), R.CAL)])
        lo, hi = (mid, hi) if f < R.TARGET_FPR else (lo, mid)
    return (lo + hi) / 2
if __name__ == "__main__":
    rows, offs = {}, {}
    with Pool() as pool:
        for n, extra in VARIANTS.items():
            offs[n] = calib(pool, extra); rows[n] = R.run(pool, ("EL", dict(extra, offset=offs[n])), NEW)
    ref = list(VARIANTS)[0]; tests = []
    for m in ("DR", "F1", "msgs", "exposure"):
        for n in rows:
            if n == ref: continue
            a = np.array([r[m] for r in rows[ref]]); b = np.array([r[m] for r in rows[n]]); d = a - b
            p = 1.0 if np.allclose(d, 0) else float(stats.wilcoxon(a, b).pvalue)
            tests.append(dict(metric=m, versus=n, diff=float(d.mean()), ci=R.ci(d)[1], p=p))
    order = np.argsort([t["p"] for t in tests]); k = len(tests); run_max = 0
    for rank, i in enumerate(order):
        run_max = max(run_max, min(1.0, tests[i]["p"] * (k - rank))); tests[i]["p_holm"] = run_max
    json.dump(dict(offsets=offs, summary={n: R.summary(v) for n, v in rows.items()}, tests=tests), open("results/token_short.json", "w"), indent=1, default=str)
    for n, v in rows.items():
        s = R.summary(v); print(n, {k: round(s[k][0], 3) for k in ("DR", "FPR", "F1", "msgs", "exposure")})
