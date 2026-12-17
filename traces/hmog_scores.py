"""Turn HMOG touch + motion data (Sitova et al., IEEE TIFS 2016; one zip per participant) into behaviour-classifier
SCORES for the EviLease simulator.  Runs LOCALLY on the raw zips; its only output is a small score file, so no raw HMOG
data is redistributed.

Unit of observation: one BLOCK of K=5 consecutive swipes/strokes inside one activity (a single swipe is too weak a
signal to act as a trust reading).  Per-swipe features: duration, start/end position, displacement, direction, speed,
end velocity, start/end pressure and contact size, plus mean and spread of accelerometer and gyroscope readings in the
window [start-100 ms, end].  Block score = sigmoid(mean per-swipe logit).

Protocol (mirrors keyrecs_scores.py; no leakage between training and test):
  * sessions of each user are ordered by session number; the FIRST half trains, the SECOND half tests;
  * one logistic-regression model per account u: genuine = u's training swipes, negatives = training swipes of 30 other
    users (set N_u);  C=0.3, class_weight=balanced;
  * test: genuine blocks = u's later-session blocks; impostor blocks = later-session blocks of users NOT in N_u.
Output: hmog_pools.npz (own, other, odd) and hmog_report.json.

Usage:  python hmog_scores.py "D:\\hmog_dataset\\public_dataset" --out out_hmog --workers 4
Needs:  python 3.9+, numpy, pandas, scikit-learn.   Resumable: per-zip features are cached in <out>/feat_<id>.npz.
"""
import argparse, io, json, os, re, sys, zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd

K = 5          # swipes per block
PAD = 100      # ms of sensor context before a stroke
NEED = ("StrokeEvent.csv", "Activity.csv", "Accelerometer.csv", "Gyroscope.csv")
# StrokeEvent columns (no header): 0 sysTime,1 eventTime(ms, session-relative),2 endTime,3 activityID,4 startAction,
# 5 sx,6 sy,7 sPress,8 sSize,9 endAction,10 ex,11 ey,12 ePress,13 eSize,14 vx,15 vy,16 orientation
# Accelerometer/Gyroscope: 0 sysTime,1 eventTime(ns),2 activityID,3 x,4 y,5 z,6 orientation


def _read(zf, name, cols):
    with zf.open(name) as fh:
        return pd.read_csv(io.BytesIO(fh.read()), header=None, usecols=cols, engine="c")


def _sensor_stats(t_ms, xyz, a, b):
    """mean(3) and std of magnitude in [a,b] for each stroke (vectorised with searchsorted)."""
    lo, hi = np.searchsorted(t_ms, a), np.searchsorted(t_ms, b)
    mag = np.linalg.norm(xyz, axis=1)
    cs = np.vstack([np.zeros(3), np.cumsum(xyz, 0)]); cm = np.r_[0, np.cumsum(mag)]; cm2 = np.r_[0, np.cumsum(mag ** 2)]
    n = np.maximum(hi - lo, 1)
    mean = (cs[hi] - cs[lo]) / n[:, None]
    var = np.maximum((cm2[hi] - cm2[lo]) / n - ((cm[hi] - cm[lo]) / n) ** 2, 0)
    ok = (hi - lo) >= 2
    return mean, np.sqrt(var), ok


def session_features(zf, folder, names):
    st = _read(zf, names["StrokeEvent.csv"], list(range(17))).to_numpy(float)
    act = pd.read_csv(io.BytesIO(zf.read(names["Activity.csv"])), header=None)
    sess_of = dict(zip(act[0].astype(np.int64), act[2].astype(int)))
    sess = int(act[2].iloc[0]) if len(act) else -1
    acc = _read(zf, names["Accelerometer.csv"], [1, 3, 4, 5]).to_numpy(float)
    gyr = _read(zf, names["Gyroscope.csv"], [1, 3, 4, 5]).to_numpy(float)
    acc = acc[np.argsort(acc[:, 0])]; gyr = gyr[np.argsort(gyr[:, 0])]
    t0, t1 = st[:, 1], st[:, 2]
    dur = t1 - t0
    keep = (dur > 0) & (dur < 5000)
    st, t0, t1, dur = st[keep], t0[keep], t1[keep], dur[keep]
    if len(st) == 0:
        return None
    am, asd, aok = _sensor_stats(acc[:, 0] / 1e6, acc[:, 1:], t0 - PAD, t1)
    gm, gsd, gok = _sensor_stats(gyr[:, 0] / 1e6, gyr[:, 1:], t0 - PAD, t1)
    dx, dy = st[:, 10] - st[:, 5], st[:, 11] - st[:, 6]
    ln = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)
    slog = lambda v: np.sign(v) * np.log1p(np.abs(v))
    F = np.column_stack([np.log(dur), st[:, 5], st[:, 6], st[:, 10], st[:, 11], dx, dy, np.log1p(ln), np.sin(ang), np.cos(ang),
                         np.log1p(ln / dur), slog(st[:, 14]), slog(st[:, 15]), st[:, 7], st[:, 12], st[:, 8], st[:, 13],
                         am, asd, gm, gsd])
    ok = aok & gok & np.isfinite(F).all(1)
    aid = st[:, 3].astype(np.int64)
    # block id: K consecutive strokes within the same activity (ordered by time)
    order = np.argsort(t0, kind="stable"); F, aid, ok = F[order], aid[order], ok[order]
    F, aid = F[ok], aid[ok]
    blk = np.zeros(len(F), int); b = 0
    for a in np.unique(aid):
        idx = np.where(aid == a)[0]
        blk[idx] = b + np.arange(len(idx)) // K
        b = blk[idx].max() + 1
    return dict(sess=sess, X=F, blk=blk)


def extract_zip(args):
    path, out = args
    uid = os.path.splitext(os.path.basename(path))[0]
    cache = os.path.join(out, f"feat_{uid}.npz")
    if os.path.exists(cache):
        return uid, cache, None
    sessions = []
    with zipfile.ZipFile(path) as zf:
        groups = defaultdict(dict)
        for n in zf.namelist():
            base = n.replace("\\", "/").split("/")
            if base[-1] in NEED and "__MACOSX" not in n:
                groups["/".join(base[:-1])][base[-1]] = n
        for folder, names in groups.items():
            if all(k in names for k in NEED):
                try:
                    r = session_features(zf, folder, names)
                except Exception as e:                       # one broken session must not stop the run
                    print(f"  [warn] {uid} {folder}: {e}", file=sys.stderr); r = None
                if r is not None:
                    sessions.append(r)
    if not sessions:
        return uid, None, "no usable sessions"
    X = np.vstack([s["X"] for s in sessions]); S = np.concatenate([np.full(len(s["X"]), s["sess"]) for s in sessions])
    off = np.cumsum([0] + [s["blk"].max() + 1 for s in sessions[:-1]])
    B = np.concatenate([s["blk"] + o for s, o in zip(sessions, off)])
    np.savez(cache, X=X, S=S, B=B)
    return uid, cache, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder"); ap.add_argument("--out", default="out_hmog"); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--max-users", type=int, default=0); ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import roc_auc_score, roc_curve
    os.makedirs(a.out, exist_ok=True)
    zips = sorted(os.path.join(a.folder, f) for f in os.listdir(a.folder) if f.lower().endswith(".zip"))
    if a.max_users: zips = zips[:a.max_users]
    print(f"{len(zips)} zips; extracting features with {a.workers} workers (cached in {a.out})")
    data = {}
    with ProcessPoolExecutor(a.workers) as ex:
        for i, (uid, cache, err) in enumerate(ex.map(extract_zip, [(z, a.out) for z in zips]), 1):
            print(f"[{i}/{len(zips)}] {uid}: {'ERR ' + err if err else 'ok'}", flush=True)
            if cache: data[uid] = dict(np.load(cache))
    rng = np.random.default_rng(a.seed)
    users = sorted(data)
    split = {}
    for u in users:
        ss = sorted(np.unique(data[u]["S"]));
        if len(ss) < 4: continue
        half = len(ss) // 2
        d = data[u]; tr = np.isin(d["S"], ss[:half]); te = ~tr
        split[u] = (tr, te)
    users = sorted(split)
    print(f"{len(users)} users with >=4 sessions")

    def blocks(u, mask):                                   # list of row-index arrays, one per block
        d = data[u]; idx = np.where(mask)[0]; b = d["B"][idx]
        return [idx[b == k] for k in np.unique(b) if (b == k).sum() >= K]

    G, I, aucs, eers, auc_sw = [], [], [], [], []
    for n_u, u in enumerate(users, 1):
        others = [v for v in users if v != u]
        neg = list(rng.choice(others, min(30, len(others) // 2), replace=False)); test_imp = [v for v in others if v not in neg]
        Xtr = np.vstack([data[u]["X"][split[u][0]]] + [data[v]["X"][split[v][0]] for v in neg])
        ytr = np.r_[np.ones(split[u][0].sum()), np.zeros(len(Xtr) - split[u][0].sum())]
        sc = StandardScaler().fit(Xtr)
        m = LogisticRegression(C=0.3, class_weight="balanced", max_iter=2000).fit(sc.transform(Xtr), ytr)

        def blk_scores(v):
            lg = m.decision_function(sc.transform(data[v]["X"]))
            return np.array([1 / (1 + np.exp(-lg[b].mean())) for b in blocks(v, split[v][1])])
        g = blk_scores(u)
        i = np.concatenate([blk_scores(v) for v in test_imp])
        if len(g) < 10 or len(i) < 10: continue
        lab = np.r_[np.ones(len(g)), np.zeros(len(i))]; scr = np.r_[g, i]
        fpr, tpr, _ = roc_curve(lab, scr)
        aucs.append(roc_auc_score(lab, scr)); eers.append(float(fpr[np.argmin(np.abs(fpr - (1 - tpr)))]))
        G.append(g); I.append(rng.choice(i, min(len(i), 200), replace=False))
        print(f"  user {u} ({n_u}/{len(users)}): blocks genuine={len(g)} impostor={len(i)} AUC={aucs[-1]:.3f}", flush=True)
    G, I = np.concatenate(G), np.concatenate(I)
    odd = G[G <= np.quantile(G, 1 / 3)]
    np.savez("hmog_pools.npz", own=G, other=I, odd=odd)
    rep = dict(users=len(aucs), block_size=K, mean_auc=float(np.mean(aucs)), median_auc=float(np.median(aucs)),
               min_auc=float(np.min(aucs)), mean_eer=float(np.mean(eers)),
               pooled_auc=float(roc_auc_score(np.r_[np.ones(len(G)), np.zeros(len(I))], np.r_[G, I])),
               own_mean=float(G.mean()), other_mean=float(I.mean()), n_own=int(len(G)), n_other=int(len(I)))
    json.dump(rep, open("hmog_report.json", "w"), indent=1); print(rep)
    print("\nDone. Send me hmog_pools.npz and hmog_report.json (both small; they contain scores only).")


if __name__ == "__main__":
    main()
