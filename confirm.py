"""ONE confirmatory run of the pre-registered v2 study on seeds 5000-5029 (offsets calibrated on seeds 2000-2009)."""
import json
from multiprocessing import Pool
import numpy as np
from scipy import stats
import run as R
import os
SUF = os.environ.get("VARIANT", "")
NEW = list({"": range(5000, 5030), "_trace": range(8000, 8030), "_hmog": range(10000, 10030), "_net": range(12000, 12030), "_replay": range(15000, 15030), "_replayrssi": range(17000, 17030), "_v7syn": range(19000, 19030), "_v7rep": range(21000, 21030), "_v7rssi": range(23000, 23030)}[SUF])
if __name__ == "__main__":
    T = json.load(open(f"results/tuning{SUF}.json"))["best"]; V1 = json.load(open("results/results.json"))["offsets"]
    p2 = T["EL2"]["params"]; p2["weights"] = tuple(tuple(x) for x in p2["weights"]); p2["half_life"] = tuple(tuple(x) for x in p2["half_life"])
    specs = {"EviLease-2 (tuned)": lambda o: ("EL", dict(p2, offset=o)),
             "EviLease v1": lambda o: ("EL", dict(offset=o)),
             "B2 default": lambda o: ("B2", dict(offset=o)),
             "B3 default": lambda o: ("B3", dict(offset=o)),
             "B2 tuned": lambda o: ("B2", dict(offset=o, w=(tuple(T["B2"]["params"]) if T["B2"]["params"] else None))),
             "B3 tuned": lambda o: ("B3", dict(offset=o, w=(tuple(T["B3"]["params"]) if T["B3"]["params"] else None))),
             "B4 default": lambda o: ("B4", dict(offset=o))}
    V7 = SUF.startswith("_v7")
    if V7:
        def _t(k):
            q = dict(T[k]["params"]); 
            if "weights" in q: q["weights"] = tuple(tuple(x) for x in q["weights"])
            if "half_life" in q: q["half_life"] = tuple(tuple(x) for x in q["half_life"])
            return q
        p2 = _t("EL2"); p3 = _t("EL3")
        specs["EviLease-2 (tuned)"] = lambda o: ("EL", dict(p2, offset=o))
        specs["EviLease-3 (tuned)"] = lambda o: ("EL", dict(p3, offset=o))
        specs["B6 default"] = lambda o: ("B6", dict(offset=o))
        specs["B6 tuned"] = lambda o: ("B6", dict(offset=o, w=(tuple(T["B6"]["params"]) if T["B6"]["params"] else None)))
    out, rows = {"offsets": {}}, {}
    with Pool() as pool:
        for n, fn in specs.items():
            lo, hi = -0.3, 0.3
            for _ in range(11):
                mid = (lo + hi) / 2
                f = np.mean([r["FPR"] for r in R.run(pool, fn(mid), R.CAL)])
                lo, hi = (mid, hi) if f < 0.05 else (lo, mid)
            o = (lo + hi) / 2; out["offsets"][n] = o
            rows[n] = R.run(pool, fn(o), NEW)
    out["summary"] = {n: R.summary(v) for n, v in rows.items()}
    ref = "EviLease-3 (tuned)" if V7 else "EviLease-2 (tuned)"; tests = []
    for m in ("DR", "F1", "msgs", "friction"):
        fam = []
        for n in rows:
            if n == ref: continue
            a = np.array([r[m] for r in rows[ref]]); b = np.array([r[m] for r in rows[n]]); d = a - b
            p = 1.0 if np.allclose(d, 0) else float(stats.wilcoxon(a, b).pvalue)
            fam.append(dict(metric=m, versus=n, diff=float(d.mean()), ci=R.ci(d)[1], p=p))
        order = sorted(range(len(fam)), key=lambda i: fam[i]["p"]); run_ = 0.0
        for rank, i in enumerate(order):
            run_ = max(run_, min(1.0, (len(fam) - rank) * fam[i]["p"])); fam[i]["p_holm"] = run_
        tests += fam
    out["tests"] = tests; out["params_el2"] = p2
    if V7: out["params_el3"] = p3
    json.dump(out, open(f"results/confirm{SUF}.json", "w"), indent=1, default=str)
    for n, s in out["summary"].items():
        print(n, {k: round(s[k][0], 3) for k in ("DR", "FPR", "F1", "msgs", "friction", "exposure", "DR_app")})
