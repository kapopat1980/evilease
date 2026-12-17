"""DEV-ONLY pilot with real keystroke-behaviour scores (posture and network still synthetic). Seeds 6000-6007. Not confirmatory. Env: EVILEASE_BEHAVIOUR_TRACE, EVILEASE_POSTURE_TRACE."""
import json, functools
from multiprocessing import Pool
import numpy as np
import run as R, tune as T
from simulator import build, World, evaluate
DEV = list(range(6000, 6008))
@functools.lru_cache(maxsize=None)
def world(s): return build(s, World())
def ev(spec, seeds=DEV):
    rs = [evaluate(R.make(spec), world(s)) for s in seeds]
    return {k: float(np.mean([r[k] for r in rs])) for k in ("DR", "FPR", "F1", "msgs", "friction", "DR_app", "DR_stolen", "DR_credential", "DR_spoof", "DR_insider")}
def cal(fn):
    lo, hi = -0.3, 0.3
    for _ in range(8):
        mid = (lo + hi) / 2; lo, hi = (mid, hi) if ev(fn(mid))["FPR"] < 0.05 else (lo, mid)
    return ev(fn((lo + hi) / 2))
def job(n):
    best = json.load(open("results/tuning.json"))["best"]; p2 = best["EL2"]["params"]
    p2["weights"] = tuple(tuple(x) for x in p2["weights"]); p2["half_life"] = tuple(tuple(x) for x in p2["half_life"])
    fns = {"EviLease v1": lambda o: ("EL", dict(offset=o)), "EviLease-2": lambda o: ("EL", dict(p2, offset=o)),
           "B2": lambda o: ("B2", dict(offset=o)), "B3": lambda o: ("B3", dict(offset=o)), "B4": lambda o: ("B4", dict(offset=o))}
    return n, cal(fns[n])
if __name__ == "__main__":
    with Pool() as p: out = p.map(job, ["EviLease v1", "EviLease-2", "B2", "B3", "B4"])
    for n, m in out: print(n, {k: round(v, 3) for k, v in m.items()})
    json.dump(dict(out), open("results/pilot_trace_dev_bp.json", "w"), indent=1)
