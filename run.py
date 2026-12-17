"""Reproduces every number in the paper. python run.py  (writes results/*.csv, *.json)"""
import json, csv, os, time, platform
from dataclasses import replace
from multiprocessing import Pool
import numpy as np
from scipy import stats
from evilease import EviLease, Config
from baselines import *
from simulator import World, build, evaluate

SEEDS = list(range(1000, 1030))      # evaluation seeds
CAL = list(range(2000, 2010))        # calibration seeds (disjoint)
TARGET_FPR = 0.05
BASE = {"B1": StaticPolicy, "B2": DualThresholdRisk, "B3": WeightedScore,
        "B4": SubjectiveLogic, "B5": WindowReauth, "B6": TrustEdgeStyle}
ABL = {"EviLease": {}, "No time ageing": dict(time_ageing=False), "Symmetric ageing": dict(kappa=1.0),
       "No uncertainty": dict(uncertainty=False), "Arithmetic fusion": dict(geometric=False),
       "Fixed authenticator": dict(adaptive_factor=False), "No lease": dict(leases=False),
       "One threshold": dict(sensitivity_aware=False)}
CALIBRATABLE = ["EviLease", "B2", "B3", "B4"]


def make(spec):
    name, kw = spec
    if name == "EL":
        return EviLease(replace(Config(), **kw))
    return BASE[name](**kw)


def one(job):
    seed, wkw, spec = job
    return evaluate(make(spec), build(seed, World(**wkw)))


def run(pool, spec, seeds=SEEDS, **wkw):
    return pool.map(one, [(s, wkw, spec) for s in seeds], chunksize=1)


def spec_of(name, offset=0.0, **extra):
    if name in ABL:
        return ("EL", dict(ABL[name], offset=offset, **extra))
    return (name, dict(offset=offset, **extra))


def calibrate(pool, name):
    lo, hi = -0.3, 0.3
    for _ in range(11):
        mid = (lo + hi) / 2
        f = np.mean([r["FPR"] for r in run(pool, spec_of(name, mid), CAL)])
        lo, hi = (mid, hi) if f < TARGET_FPR else (lo, mid)
    off = (lo + hi) / 2
    return off, float(np.mean([r["FPR"] for r in run(pool, spec_of(name, off), CAL)]))


def ci(v):
    v = np.asarray(v, float)
    return float(v.mean()), float(stats.t.ppf(.975, len(v) - 1) * v.std(ddof=1) / np.sqrt(len(v)))


def summary(rows):
    return {k: ci([r[k] for r in rows]) for k in rows[0]}


def tests(res, ref, names, metrics):
    out = []
    for m in metrics:
        fam = []
        for n in names:
            a = np.array([r[m] for r in res[ref]]); b = np.array([r[m] for r in res[n]])
            d = a - b
            p = 1.0 if np.allclose(d, 0) else float(stats.wilcoxon(a, b).pvalue)
            fam.append(dict(metric=m, versus=n, diff=float(d.mean()), ci=ci(d)[1], p=p,
                            dz=float(d.mean() / d.std(ddof=1)) if d.std(ddof=1) > 0 else 0.0))
        order = sorted(range(len(fam)), key=lambda i: fam[i]["p"]); running = 0.0
        for rank, i in enumerate(order):
            running = max(running, min(1.0, (len(fam) - rank) * fam[i]["p"])); fam[i]["p_holm"] = running
        out += fam
    return out


if __name__ == "__main__":
    os.makedirs("results", exist_ok=True)
    t0 = time.time()
    R = {}
    with Pool() as pool:
        main = ["EviLease", "B1", "B2", "B3", "B4", "B5"]
        res = {n: run(pool, spec_of(n)) for n in main}
        R["default"] = {n: summary(v) for n, v in res.items()}
        R["tests_default"] = tests(res, "EviLease", main[1:], ["DR", "FPR", "F1", "msgs", "friction", "exposure"])
        offs = {n: calibrate(pool, n) for n in CALIBRATABLE}
        R["offsets"] = offs
        cal = {n: run(pool, spec_of(n, offs[n][0])) for n in CALIBRATABLE}
        R["equal_fpr"] = {n: summary(v) for n, v in cal.items()}
        R["tests_equal"] = tests(cal, "EviLease", CALIBRATABLE[1:], ["DR", "F1", "msgs", "friction", "exposure"])
        # ablation, default and equal-FPR
        abl, ablc = {}, {}
        for n in ABL:
            abl[n] = res["EviLease"] if n == "EviLease" else run(pool, spec_of(n))
            o = offs["EviLease"][0] if n == "EviLease" else calibrate(pool, n)[0]
            ablc[n] = run(pool, spec_of(n, o))
        R["ablation"] = {n: summary(v) for n, v in abl.items()}
        R["ablation_equal"] = {n: summary(v) for n, v in ablc.items()}
        R["tests_ablation"] = tests(ablc, "EviLease", list(ABL)[1:], ["DR", "F1"])
        # cached variant and fail-closed check for B3
        R["B3_ttl5"] = summary(run(pool, ("B3", dict(ttl=5.0))))
        # operating curves
        R["curve"] = {n: [(o, *[float(np.mean([r[k] for r in run(pool, spec_of(n, o), SEEDS[:10])]))
                               for k in ("FPR", "DR")]) for o in np.linspace(-.15, .15, 11).round(3).tolist()]
                      for n in CALIBRATABLE}
        # sensitivity (EviLease and B3, nominal thresholds)
        S = {}
        base_h = dict(Config().half_life)
        S["half_life"] = {str(m): summary(run(pool, ("EL", dict(half_life=tuple((k, v * m) for k, v in base_h.items())))))
                          for m in (.25, .5, 1, 2, 4)}
        S["kappa"] = {str(k): summary(run(pool, ("EL", dict(kappa=float(k))))) for k in (1, 2, 3, 5, 8)}
        for key, field, vals in (("offline", "mean_offline", (1, 4, 8, 16, 32)),
                                 ("separation", "separation", (.6, .8, 1.0))):
            S[key] = {str(v): {n: summary(run(pool, spec_of(n), **{field: v})) for n in ("EviLease", "B2", "B3")}
                      for v in vals}
        R["sensitivity"] = S
    # measured compute time per decision (single process)
    world = build(SEEDS[0], World())
    cpu = {}
    for n in ["EviLease", "B1", "B2", "B3", "B4", "B5"]:
        m = make(spec_of(n)); best = 1e9
        for _ in range(3):
            t = time.perf_counter(); out = evaluate(m, world); best = min(best, time.perf_counter() - t)
        cpu[n] = best / out["n_dec"] * 1e6
    R["cpu_us_replay"] = cpu
    R["env"] = dict(python=platform.python_version(), numpy=np.__version__, cpus=os.cpu_count(),
                    runtime_s=round(time.time() - t0))
    json.dump(R, open("results/results.json", "w"), indent=1)
    with open("results/per_run.csv", "w", newline="") as f:
        w = csv.writer(f); keys = list(res["EviLease"][0])
        w.writerow(["setting", "method", "seed"] + keys)
        for setting, d in (("default", res), ("equal_fpr", cal)):
            for n, rows in d.items():
                for s, r in zip(SEEDS, rows):
                    w.writerow([setting, n, s] + [r[k] for k in keys])
    print("done", R["env"])
