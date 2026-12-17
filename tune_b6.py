"""Re-tune ONLY B6 on the development seeds of a v7 variant and merge the result into results/tuning<VARIANT>.json.
Reason: the first B6 implementation had the calibration offset with the wrong sign (larger offset = more lenient), so equal-FPR
calibration failed; found on development seeds before any confirmatory result of the v7 studies had been viewed.
Other methods' tuning is untouched.  B6 candidates use their own random stream (seed 778)."""
import json
from multiprocessing import Pool
import numpy as np
import tune as T

if __name__ == "__main__":
    rng = np.random.default_rng(778)
    jobs = [("B6", 0, None)] + [("B6", i, T.cand_b6(rng)) for i in range(1, T.N)]
    with Pool() as p: out = p.map(T.work, jobs, chunksize=1)
    path = f"results/tuning{T.SUF}.json"; d = json.load(open(path))
    d["all"] = [a for a in d["all"] if a["method"] != "B6"] + [dict(method=a, idx=b, params=c, offset=dd, metrics=e) for a, b, c, dd, e in out]
    best = max(out, key=lambda o: o[4]["F1"])
    d["best"]["B6"] = dict(idx=best[1], params=best[2], offset=best[3], metrics=best[4])
    json.dump(d, open(path, "w"), indent=1, default=str)
    print("B6", best[1], {k: round(v, 3) for k, v in best[4].items()})
    print("B6 candidate0", {k: round(v, 3) for k, v in out[0][4].items()})
