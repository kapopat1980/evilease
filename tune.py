"""Random-search tuning on DEVELOPMENT seeds 4000-4007 (EL2, B2, B3 with equal budget). Writes results/tuning.json"""
import json, functools
from multiprocessing import Pool
import numpy as np
import run as R
from simulator import build, World, evaluate
from evilease import Config

import os
SUF = os.environ.get("VARIANT", "")
DEV = {"": range(4000, 4008), "_trace": range(7000, 7008), "_hmog": range(9000, 9008), "_net": range(11000, 11008), "_replay": range(14000, 14008), "_replayrssi": range(16000, 16008), "_v7syn": range(18000, 18008), "_v7rep": range(20000, 20008), "_v7rssi": range(22000, 22008)}[SUF]; DEV = list(DEV); N = 40
@functools.lru_cache(maxsize=None)
def world(seed): return build(seed, World())

def f1_at(spec_fn, off, seeds=DEV):
    rs = [evaluate(R.make(spec_fn(off)), world(s)) for s in seeds]
    return {k: float(np.mean([r[k] for r in rs])) for k in ("DR", "FPR", "F1", "msgs")}

def calibrated(spec_fn):
    lo, hi = -0.3, 0.3
    for _ in range(7):
        mid = (lo + hi) / 2
        f = f1_at(spec_fn, mid)["FPR"]
        lo, hi = (mid, hi) if f < 0.05 else (lo, mid)
    off = (lo + hi) / 2
    return off, f1_at(spec_fn, off)

def cand_el2(rng):
    w = rng.dirichlet([3, 4, 2, 3]); mult = lambda a, b: float(np.exp(rng.uniform(np.log(a), np.log(b))))
    hl = (("P", mult(5, 90)), ("B", mult(2, 12)), ("N", mult(4, 40)), ("A", mult(10, 90)))
    return dict(weights=tuple(zip("PBNA", map(float, w))), half_life=hl, kappa=float(rng.uniform(1, 6)),
                prior_weight=float(rng.uniform(0.25, 2)), surprise_gain=float(rng.uniform(0, 12)), sensitivity_aware=False)

def cand_el3(rng):
    d = cand_el2(rng); d["forget_gain"] = float(rng.uniform(0, 12)); d["recover_gain"] = float(rng.uniform(0, 6)); return d

def cand_b6(rng):
    w = rng.dirichlet([1, 1, 1])
    return (float(rng.uniform(0, .9)), float(rng.uniform(.5, .97)), float(rng.uniform(.05, .6)), float(rng.uniform(.05, .3)),
            float(rng.uniform(0, .05)), float(w[0]), float(w[1]), float(w[2]))

def work(job):
    method, idx, params = job
    if method in ("EL2", "EL3"):
        fn = lambda o: ("EL", dict(params, offset=o))
    elif method == "B6":
        fn = lambda o: ("B6", dict(offset=o, w=params))
    elif method == "B2":
        fn = lambda o: ("B2", dict(offset=o, w=params))
    else:
        fn = lambda o: ("B3", dict(offset=o, w=params))
    off, m = calibrated(fn)
    return method, idx, params, off, m

if __name__ == "__main__":
    rng = np.random.default_rng(777)
    jobs = []
    jobs.append(("EL2", 0, dict(sensitivity_aware=False, surprise_gain=0.0)))   # candidate 0 = v1 simplified
    for i in range(1, N): jobs.append(("EL2", i, cand_el2(rng)))
    jobs.append(("B2", 0, None)); jobs.append(("B3", 0, None))
    for i in range(1, N):
        jobs.append(("B2", i, tuple(float(x) for x in rng.dirichlet([1, 1, 1, 1]))))
        w = rng.dirichlet([1, 1, 1]) * 90; jobs.append(("B3", i, tuple(float(x) for x in w)))
    if SUF.startswith("_v7"):       # EviLease-3 and B6 are added only in the v7 studies (random stream of the earlier studies unchanged)
        jobs.append(("EL3", 0, dict(sensitivity_aware=False, surprise_gain=0.0)))
        for i in range(1, N): jobs.append(("EL3", i, cand_el3(rng)))
        jobs.append(("B6", 0, None))
        for i in range(1, N): jobs.append(("B6", i, cand_b6(rng)))
    with Pool() as p: out = p.map(work, jobs, chunksize=1)
    best = {}
    for method, idx, params, off, m in out:
        if method not in best or m["F1"] > best[method]["metrics"]["F1"]:
            best[method] = dict(idx=idx, params=params, offset=off, metrics=m)
    json.dump(dict(all=[dict(method=a, idx=b, params=c, offset=d, metrics=e) for a, b, c, d, e in out], best=best),
              open(f"results/tuning{SUF}.json", "w"), indent=1, default=str)
    for k, v in best.items(): print(k, v["idx"], {a: round(b, 3) for a, b in v["metrics"].items()})
    for k in sorted({o[0] for o in out}):
        c0 = [o for o in out if o[0] == k and o[1] == 0][0]; print(k, "candidate0", {a: round(b, 3) for a, b in c0[4].items()})
