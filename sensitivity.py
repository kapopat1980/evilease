"""Parameter sensitivity of EviLease (v1 default) and EviLease-2 (tuned) to the four source weights and four half-lives.
One-at-a-time perturbations: each weight x0.7 and x1.3 (then renormalised to sum 1); each half-life x0.5 and x2.
Every configuration is recalibrated to 5% FPR on the calibration seeds 2000-2009 and evaluated on NEW seeds 13000-13029
(synthetic inputs, as in the main study).  Paired Wilcoxon tests against the unperturbed configuration, Holm-corrected within each model.
Writes results/sensitivity.json.   python sensitivity.py
"""
import json
from multiprocessing import Pool
import numpy as np
from scipy import stats
import run as R
from evilease import Config

NEW = list(range(13000, 13030))


def perturbations(base_w, base_h):
    out = {"base": ({}, )}
    out = {"base": dict(weights=tuple(base_w), half_life=tuple(base_h))}
    for i, (k, w) in enumerate(base_w):
        for f in (0.7, 1.3):
            ws = [(kk, ww * (f if kk == k else 1.0)) for kk, ww in base_w]
            tot = sum(x for _, x in ws)
            out[f"weight {k} x{f}"] = dict(weights=tuple((kk, x / tot) for kk, x in ws), half_life=tuple(base_h))
    for k, h in base_h:
        for f in (0.5, 2.0):
            out[f"half-life {k} x{f}"] = dict(weights=tuple(base_w), half_life=tuple((kk, hh * (f if kk == k else 1.0)) for kk, hh in base_h))
    return out


def calibrated_rows(pool, mk):
    lo, hi = -0.3, 0.3
    for _ in range(11):
        mid = (lo + hi) / 2
        f = np.mean([r["FPR"] for r in R.run(pool, mk(mid), R.CAL)])
        lo, hi = (mid, hi) if f < R.TARGET_FPR else (lo, mid)
    o = (lo + hi) / 2
    return o, R.run(pool, mk(o), NEW)


if __name__ == "__main__":
    T = json.load(open("results/tuning.json"))["best"]["EL2"]["params"]
    p2 = dict(T); p2["weights"] = tuple(tuple(x) for x in T["weights"]); p2["half_life"] = tuple(tuple(x) for x in T["half_life"])
    models = {"EviLease v1": ({}, tuple(Config().weights), tuple(Config().half_life)),
              "EviLease-2 (tuned)": ({k: v for k, v in p2.items() if k not in ("weights", "half_life")}, p2["weights"], p2["half_life"])}
    out = {}
    with Pool() as pool:
        for mname, (extra, bw, bh) in models.items():
            rows, offs = {}, {}
            for cname, kw in perturbations(bw, bh).items():
                mk = lambda o, kw=kw: ("EL", dict(extra, **kw, offset=o))
                offs[cname], rows[cname] = calibrated_rows(pool, mk)
                print(mname, cname, round(offs[cname], 3), {k: round(float(np.mean([r[k] for r in rows[cname]])), 3) for k in ("DR", "FPR", "F1", "msgs")}, flush=True)
            summ = {c: R.summary(v) for c, v in rows.items()}
            fam = []
            for m in ("F1", "DR", "msgs"):
                for c in rows:
                    if c == "base": continue
                    a = np.array([r[m] for r in rows[c]]); b = np.array([r[m] for r in rows["base"]]); d = a - b
                    p = 1.0 if np.allclose(d, 0) else float(stats.wilcoxon(a, b).pvalue)
                    fam.append(dict(metric=m, config=c, diff=float(d.mean()), p=p))
            for m in ("F1", "DR", "msgs"):
                sub = [x for x in fam if x["metric"] == m]; order = sorted(range(len(sub)), key=lambda i: sub[i]["p"]); run_ = 0.0
                for rank, i in enumerate(order):
                    run_ = max(run_, min(1.0, (len(sub) - rank) * sub[i]["p"])); sub[i]["p_holm"] = run_
            out[mname] = dict(offsets=offs, summary=summ, tests=fam)
    json.dump(out, open("results/sensitivity.json", "w"), indent=1, default=str)
