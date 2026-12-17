"""Numerical check of Proposition 4 (closed-form safe lease), seeded.

For random evidence states with T(t) >= theta_l, the first time at which the
trust falls below theta_l (no new evidence) must not be earlier than
    delta_safe = ln(T/theta) / G,   G = (ln2/4) * sum_i w_i * theta^(-1/w_i) / h_i .
Also reports how conservative delta_safe is against the first crossing and
against the bisection lease used by EviLease.
Run:  python lease_bound_check.py
"""
import json, math, random
from evilease import EviLease, Config, SOURCES

SEED, N_STATES, GRID, HORIZON = 20261215, 12000, 0.01, 240.0   # minutes

def G(cfg, theta):
    w, h = dict(cfg.weights), dict(cfg.half_life)
    return (math.log(2) / 4) * sum(w[i] * theta ** (-1.0 / w[i]) / h[i] for i in SOURCES)

def first_crossing(m, th, t0):
    d = 0.0
    while d <= HORIZON:
        if m.trust(t0 + d) < th:
            return d
        d += GRID
    return float("inf")

def main():
    rng = random.Random(SEED)
    cfg = Config()
    viol, rows = 0, []
    for _ in range(N_STATES):
        m = EviLease(cfg)
        t0 = 100.0
        for i in SOURCES:
            style = rng.random()
            if style < .55:  m.r[i], m.s[i] = rng.uniform(2, 12), rng.uniform(0, 0.6)
            elif style < .8: m.r[i], m.s[i] = rng.uniform(0, 4), rng.uniform(0, 3)
            else:            m.r[i], m.s[i] = rng.uniform(0, 1), rng.uniform(0, 6)
            m.t[i] = t0 - rng.uniform(0, 60)
        lvl = rng.randint(1, 4)
        th = m.threshold(lvl)
        T = m.trust(t0)
        if T < th:
            continue
        g = G(cfg, th)
        safe = math.log(T / th) / g
        fc = first_crossing(m, th, t0)
        lam = m.lease_time(lvl, t0)
        L = cfg.max_lease[lvl - 1]
        if fc + GRID < safe:
            viol += 1
        rows.append((lvl, safe, fc, lam, L))
    out = {"seed": SEED, "states_tested": len(rows), "violations": viol, "G_per_level": {l: G(cfg, cfg.theta[l-1]) for l in (1,2,3,4)}}
    for l in (1, 2, 3, 4):
        r = [x for x in rows if x[0] == l]
        capped = [min(x[1], x[4]) for x in r]
        # share of states whose safe lease reaches the cap L, and mean ratio of capped safe lease to capped true first-crossing
        out[f"level{l}"] = {
            "n": len(r),
            "share_safe_lease_reaches_cap": sum(1 for x in r if x[1] >= x[4]) / max(1, len(r)),
            "share_true_lease_reaches_cap": sum(1 for x in r if x[3] >= x[4] - 1e-9) / max(1, len(r)),
            "mean_min(safe,L)_over_min(first_crossing,L)": sum(min(x[1], x[4]) / max(min(x[2], x[4]), 1e-9) for x in r) / max(1, len(r)),
            "mean_safe_min": sum(capped) / max(1, len(r)),
            "mean_bisect_lease_min": sum(x[3] for x in r) / max(1, len(r)),
        }
    json.dump(out, open("results/lease_bound_check.json", "w"), indent=1)
    print(json.dumps(out, indent=1))

if __name__ == "__main__":
    main()
