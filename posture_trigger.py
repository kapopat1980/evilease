"""v10: event-triggered posture scan. Dev seeds 26000-26009 (choose trig_mass), evaluation seeds 27000-27029, worlds p=0 and p=0.8."""
import json
from multiprocessing import Pool
import numpy as np
from scipy import stats
import run as R

DEV = list(range(26000, 26010)); NEW = list(range(27000, 27030)); P = 0.8; MASSES = (1.0, 2.0, 4.0, 8.0)
T = json.load(open("results/tuning_v7syn.json"))["best"]
def _t(k):
    q = dict(T[k]["params"])
    q["weights"] = tuple(tuple(x) for x in q["weights"]); q["half_life"] = tuple(tuple(x) for x in q["half_life"]); return q
BASES = {"EviLease v1": lambda o, m: ("EL", dict(offset=o, trig_mass=m)),
         "EviLease-3 (tuned)": lambda o, m: ("EL", dict(_t("EL3"), offset=o, trig_mass=m)),
         "B2 tuned": lambda o, m: ("B2", dict(offset=o, w=tuple(T["B2"]["params"]))),
         "B3 tuned": lambda o, m: ("B3", dict(offset=o, w=tuple(T["B3"]["params"]))),
         "B6 tuned": lambda o, m: ("B6", dict(offset=o, w=tuple(T["B6"]["params"])))}
def calib(pool, fn):
    lo, hi = -0.3, 0.3
    for _ in range(11):
        mid = (lo + hi) / 2
        f = np.mean([r["FPR"] for r in R.run(pool, fn(mid, 1.0), R.CAL)])
        lo, hi = (mid, hi) if f < R.TARGET_FPR else (lo, mid)
    return (lo + hi) / 2
if __name__ == "__main__":
    out = {"offsets": {}, "dev": {}, "chosen_mass": {}}; rows = {}
    with Pool() as pool:
        for n, fn in BASES.items():
            out["offsets"][n] = calib(pool, fn)
        for n in ("EviLease v1", "EviLease-3 (tuned)"):
            o = out["offsets"][n]; sc = {}
            for m in MASSES:
                r = R.run(pool, BASES[n](o, m), DEV, trigger_p=P)
                sc[str(m)] = dict(F1=float(np.mean([x["F1"] for x in r])), DR_app=float(np.mean([x["DR_app"] for x in r])))
            out["dev"][n] = sc
            out["chosen_mass"][n] = max(MASSES, key=lambda m: (round(sc[str(m)]["F1"], 6), -m))
        for world, p in (("p0", 0.0), ("p08", P)):
            for n, fn in BASES.items():
                o = out["offsets"][n]
                rows[(world, n)] = R.run(pool, fn(o, 1.0), NEW, trigger_p=p)
                if n.startswith("EviLease"):
                    m = out["chosen_mass"][n]
                    rows[(world, n + f" + trigger mass {m:g}")] = R.run(pool, fn(o, m), NEW, trigger_p=p)
    out["summary"] = {f"{w}|{n}": R.summary(v) for (w, n), v in rows.items()}
    tests = []
    for world in ("p0", "p08"):
        names = [n for (w, n) in rows if w == world]
        refs = [n for n in names if n.startswith("EviLease")]; others = [n for n in names if not n.startswith("EviLease")]
        for m in ("DR", "DR_app", "F1", "msgs"):
            fam = []
            for rf in refs:
                for n in others:
                    a = np.array([r[m] for r in rows[(world, rf)]]); b = np.array([r[m] for r in rows[(world, n)]]); d = a - b
                    p = 1.0 if np.allclose(d, 0) else float(stats.wilcoxon(a, b).pvalue)
                    fam.append(dict(world=world, metric=m, ref=rf, versus=n, diff=float(d.mean()), ci=R.ci(d)[1], p=p))
            order = sorted(range(len(fam)), key=lambda i: fam[i]["p"]); run_ = 0.0
            for rank, i in enumerate(order):
                run_ = max(run_, min(1.0, (len(fam) - rank) * fam[i]["p"])); fam[i]["p_holm"] = run_
            tests += fam
    # paired effect of the trigger on each method (p0 vs p08, same seeds)
    eff = []
    for (w, n), v in rows.items():
        if w != "p08": continue
        for m in ("DR_app", "DR", "F1"):
            a = np.array([r[m] for r in v]); b = np.array([r[m] for r in rows[("p0", n)]]); d = a - b
            eff.append(dict(method=n, metric=m, gain=float(d.mean()), ci=R.ci(d)[1]))
    out["tests"] = tests; out["trigger_effect"] = eff
    json.dump(out, open("results/posture_trigger.json", "w"), indent=1, default=str)
    for k, s in out["summary"].items():
        print(k, {m: round(s[m][0], 3) for m in ("DR", "FPR", "F1", "DR_app", "msgs")})
    print("chosen masses", out["chosen_mass"], "dev", out["dev"])
