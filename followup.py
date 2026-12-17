"""Follow-up checks on NEW seeds (3000-3029), run after the main experiments and reported as such.
 1. replication of the main equal-FPR comparison on unseen seeds, with the offsets calibrated earlier (seeds 2000-2009);
 2. control: fixed-length leases (5 and 15 min) versus the margin-derived lease (decisions identical, messages differ);
 3. simplified EviLease (no uncertainty prior, single threshold), calibrated on seeds 2000-2009."""
import json
from multiprocessing import Pool
import numpy as np
from scipy import stats
import run as R

NEW = list(range(3000, 3030))
if __name__ == "__main__":
    res = json.load(open("results/results.json"))
    off = {n: res["offsets"][n][0] for n in R.CALIBRATABLE}
    out = {}
    with Pool() as pool:
        rows = {}
        for n in R.CALIBRATABLE:
            rows[n] = R.run(pool, R.spec_of(n, off[n]), NEW)
        for L in (5.0, 15.0):
            rows[f"Fixed lease {L:g} min"] = R.run(pool, ("EL", dict(offset=off["EviLease"], lease_fixed=L)), NEW)
        simp = dict(R.ABL["No uncertainty"], **R.ABL["One threshold"])
        o_s, f_s = R.calibrate(pool, "EviLease") if False else (None, None)
        lo, hi = -0.3, 0.3
        for _ in range(11):
            mid = (lo + hi) / 2
            f = np.mean([r["FPR"] for r in R.run(pool, ("EL", dict(simp, offset=mid)), R.CAL)])
            lo, hi = (mid, hi) if f < R.TARGET_FPR else (lo, mid)
        o_s = (lo + hi) / 2
        rows["Simplified (no prior, one threshold)"] = R.run(pool, ("EL", dict(simp, offset=o_s)), NEW)
    out["offsets"] = dict(off, simplified=o_s)
    out["summary"] = {n: R.summary(v) for n, v in rows.items()}
    tests = []
    for m in ("DR", "F1", "msgs"):
        fam = []
        for n in rows:
            if n == "EviLease": continue
            a = np.array([r[m] for r in rows["EviLease"]]); b = np.array([r[m] for r in rows[n]]); d = a - b
            p = 1.0 if np.allclose(d, 0) else float(stats.wilcoxon(a, b).pvalue)
            fam.append(dict(metric=m, versus=n, diff=float(d.mean()), ci=R.ci(d)[1], p=p))
        order = sorted(range(len(fam)), key=lambda i: fam[i]["p"]); run_ = 0.0
        for rank, i in enumerate(order):
            run_ = max(run_, min(1.0, (len(fam) - rank) * fam[i]["p"])); fam[i]["p_holm"] = run_
        tests += fam
    out["tests"] = tests
    json.dump(out, open("results/followup.json", "w"), indent=1)
    for n, s in out["summary"].items():
        print(n, {k: round(s[k][0], 3) for k in ("DR", "FPR", "F1", "msgs", "friction", "exposure")})
