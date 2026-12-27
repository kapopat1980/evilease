"""Event-level workload and attack simulator. All values are modelling assumptions."""
from dataclasses import dataclass
import numpy as np

SCENARIOS = ("legit", "stolen", "app", "credential", "spoof", "insider")
# probability that a step-up succeeds, per (actor, factor)
SUCCESS = {
    "legit":      {"pin": .98, "bio": .97, "push": .96, "fido": .98},
    "stolen":     {"pin": .20, "bio": .02, "push": .60, "fido": .01},
    "app":        {"pin": .30, "bio": .30, "push": .50, "fido": .30},
    "credential": {"pin": .02, "bio": .02, "push": .15, "fido": .00},
    "spoof":      {"pin": .10, "bio": .10, "push": .25, "fido": .00},
    "insider":    {"pin": .98, "bio": .97, "push": .96, "fido": .98},
}


@dataclass
class World:
    n_legit: int = 200
    n_attack: int = 40            # sessions per attack scenario
    mean_online: float = 20.0     # minutes
    mean_offline: float = 8.0
    separation: float = 1.0       # 1 = nominal behaviour-classifier quality
    trigger_p: float = 0.0        # v10: probability that installing the malicious app fires an extra posture scan (0 = off, worlds unchanged)
    trigger_delay: float = 0.5    # minutes between the takeover and the triggered scan


def beta(rng, a, b):
    return float(rng.beta(a, b))


import os as _os
_TRACE = None
if _os.environ.get("EVILEASE_BEHAVIOUR_TRACE"):             # trace-driven behaviour scores (KeyRecs pools); unset = synthetic Beta
    _TRACE = dict(np.load(_os.environ["EVILEASE_BEHAVIOUR_TRACE"]))


_PTRACE = None
if _os.environ.get("EVILEASE_POSTURE_TRACE"):               # posture scores from MH-100K VirusTotal counts; unset = synthetic Beta
    _PTRACE = dict(np.load(_os.environ["EVILEASE_POSTURE_TRACE"]))


_NTRACE = None
if _os.environ.get("EVILEASE_NETWORK_TRACE"):               # network scores + online/offline spells from Wi-Fi logs; unset = synthetic
    _NTRACE = dict(np.load(_os.environ["EVILEASE_NETWORK_TRACE"]))


# --- replay mode (EVILEASE_REPLAY=1): readings inside one session are consecutive entries of the (time-ordered) trace pools,
# starting at a random position, so the real autocorrelation of the traces is kept; device posture is held constant within a session.
_REPLAY = bool(_os.environ.get("EVILEASE_REPLAY"))
_NET_RSSI = _os.environ.get("EVILEASE_NETWORK_SCORE") == "rssi"      # RSSI-only network score (needs phonelab_pools_v2.npz)
_CUR = {}


def _new_session_cursors():
    _CUR.clear()


def _draw(rng, pool, key):
    """independent draw, or (replay) the next consecutive entry of the pool for this session."""
    if not _REPLAY:
        return float(pool[rng.integers(len(pool))])
    if key not in _CUR:
        _CUR[key] = int(rng.integers(len(pool)))
    i = _CUR[key]; _CUR[key] = (i + 1) % len(pool)
    return float(pool[i])


def network_draw(rng, kind):
    k = ("normal" if kind == "normal" else "unfamiliar") + ("_rssi" if _NET_RSSI else "")
    return _draw(rng, _NTRACE[k], "net_" + k)


def posture_draw(rng, kind):
    if _PTRACE is not None:
        pool = _PTRACE["normal" if kind == "normal" else "compromised"]
        if _REPLAY:                       # device state persists during a session (assumption, not data-derived)
            key = "post_" + kind
            if key not in _CUR:
                _CUR[key] = float(pool[rng.integers(len(pool))])
            return _CUR[key]
        return float(pool[rng.integers(len(pool))])
    a, b = {"normal": (18, 1.5), "app": (3, 4), "thief": (2, 5)}[kind]
    return float(rng.beta(a, b))


def behaviour(rng, kind, w):
    if _TRACE is not None:
        name = "own" if kind == "insider" else kind              # insider = the genuine user: same score distribution
        return _draw(rng, _TRACE[name], "beh_" + name)
    a, b = {"own": (8, 2.5), "odd": (5, 4), "other": (3, 4), "insider": (7, 3)}[kind]
    x = beta(rng, a, b)
    if kind == "other":                     # sensitivity: blend towards genuine scores
        mean_o, mean_g = 3 / 7, 8 / 10.5
        x = float(np.clip(x + (1 - w.separation) * (mean_g - mean_o), 0, 1))
    return x


def session(rng, scen, w):
    """Return a time-ordered list of events for one session."""
    _new_session_cursors()
    dur = float(np.clip(rng.exponential(45.0), 10, 180))
    takeover = {"legit": None, "credential": 0.0}.get(scen, float(rng.uniform(.2, .6)) * dur)
    odd_b, odd_n = rng.random() < .05, rng.random() < .10
    healthy_attacker = rng.random() < .30
    # connectivity intervals
    off, t, online = [], 0.0, True
    while t < dur:
        if _NTRACE is not None:
            nm = "spells_on" if online else "spells_off"
            span = _draw(rng, _NTRACE[nm], "sp_" + nm)
        else:
            span = rng.exponential(w.mean_online if online else w.mean_offline)
        if not online:
            off.append((t, t + span))
        t, online = t + span, not online
    if scen == "stolen" and rng.random() < .60:
        off.append((takeover, dur))
    if scen in ("spoof", "credential"):       # these need a network path
        off = [(a, min(b, takeover)) for a, b in off if a < takeover]

    def is_online(now):
        return now == 0 or not any(a <= now < b for a, b in off)

    ev = []
    def under(now):
        return takeover is not None and now >= takeover

    def posture(now):
        if scen == "credential" and not healthy_attacker:
            return posture_draw(rng, "thief")
        if scen == "app" and under(now) and (now - takeover > 10 or rng.random() < .5):
            return posture_draw(rng, "app")
        return posture_draw(rng, "normal")

    def network(now):
        if _NTRACE is not None:
            if (scen == "spoof" and under(now)) or scen == "credential" or odd_n:
                return network_draw(rng, "unfamiliar")
            return network_draw(rng, "normal")
        if scen == "spoof" and under(now):
            return beta(rng, 3, 4)
        if scen == "credential" or odd_n:
            return beta(rng, 5, 4)
        return beta(rng, 9, 2)

    def behav(now):
        if scen in ("stolen", "credential") and under(now):
            return behaviour(rng, "other", w)
        if scen == "insider" and under(now):
            return behaviour(rng, "insider", w)
        return behaviour(rng, "odd" if odd_b else "own", w)

    for src, period, fn in (("P", 15.0, posture), ("N", 5.0, network), ("B", 1.0, behav)):
        now = 0.0
        while now < dur:
            if src == "B" or is_online(now):
                ev.append((now, 0, src, fn(now), False, True, 0.0))
            now += period
    if w.trigger_p > 0 and scen == "app":      # v10: event-triggered posture scan, seen by every policy; own generator so other draws are unchanged
        trng = np.random.default_rng(int(takeover * 1e9) % (2 ** 32) + 17)
        t_trig = takeover + w.trigger_delay
        if trng.random() < w.trigger_p and t_trig < dur and is_online(t_trig):
            ev.append((t_trig, 0, "P", posture_draw(trng, "app"), False, True, 1.0))
    now = float(rng.exponential(1.0))
    while now < dur:
        bad = under(now)
        if scen == "app":
            bad = bad and rng.random() < .5      # malware requests interleaved with the user's
        p = (.15, .25, .35, .25) if (bad and scen == "insider") else (.40, .30, .20, .10)
        level = int(rng.choice(4, p=p)) + 1
        ev.append((now, 1, level, float(rng.random()), bad, is_online(now), float(rng.lognormal(np.log(60), .35))))
        now += float(rng.exponential(1.5))
    ev.sort(key=lambda e: (e[0], e[1]))
    return ev


def build(seed, w):
    rng = np.random.default_rng(seed)
    plan = ["legit"] * w.n_legit + [s for s in SCENARIOS[1:] for _ in range(w.n_attack)]
    return [(s, session(rng, s, w)) for s in plan]


def evaluate(method, world):
    """Replay a world through one method (identical inputs for every method)."""
    out = {s: dict(att=0, att_denied=0, leg=0, leg_denied=0, sess=0, sess_det=0,
                   exposure=0.0, att_off=0, att_off_denied=0, leg_off=0, leg_off_denied=0)
           for s in SCENARIOS}
    msgs = steps = decisions = 0
    friction = latency = legit_hours = 0.0
    lat = []
    cost = {"pin": 1.5, "bio": 1.0, "push": 2.0, "fido": 3.0}
    for scen, ev in world:
        method.reset()
        o = out[scen]
        # login at t=0: password (all methods receive the same authentication evidence)
        method.observe("A", 1.0, 0.0, 4.0)
        detected, attacked = False, False
        for now, kind, a, b, bad, online, rtt in ev:
            if kind == 0:
                if rtt > 0.5 and hasattr(method, "observe_trigger"):
                    method.observe_trigger(a, b, now)
                else:
                    method.observe(a, b, now)
                continue
            level, u, used = a, b, []
            actor = scen if bad else "legit"

            def step_up(f):
                used.append(f)
                return u < SUCCESS[actor][f]

            granted, factor, m = method.decide(level, now, online, step_up)
            decisions += 1
            msgs += m + (2 if (used and online) else 0)
            lat.append((rtt if m else 0.0) + 2.0)
            if used:
                steps += 1
                if not bad:
                    friction += cost[used[0]]
            off = "" if online else "_off"
            if bad:
                attacked = True
                o["att"] += 1
                o["att_off"] += bool(off)
                if granted:
                    o["exposure"] += level
                else:
                    o["att_denied"] += 1
                    o["att_off_denied"] += bool(off)
                    detected = True
            else:
                o["leg"] += 1
                o["leg_off"] += bool(off)
                if not granted:
                    o["leg_denied"] += 1
                    o["leg_off_denied"] += bool(off)
        if scen == "legit":
            legit_hours += ev[-1][0] / 60.0
        if attacked:
            o["sess"] += 1
            o["sess_det"] += detected
    tot = {k: sum(o[k] for o in out.values()) for k in out["legit"]}
    tp, fn = tot["att_denied"], tot["att"] - tot["att_denied"]
    fp, tn = tot["leg_denied"], tot["leg"] - tot["leg_denied"]
    rec = tp / (tp + fn)
    prec = tp / (tp + fp) if tp + fp else 0.0
    res = dict(
        DR=rec, FPR=fp / (fp + tn), precision=prec,
        F1=2 * prec * rec / (prec + rec) if prec + rec else 0.0,
        session_DR=tot["sess_det"] / tot["sess"],
        exposure=tot["exposure"] / tot["sess"],
        latency_ms=float(np.mean(lat)), latency_p95=float(np.percentile(lat, 95)),
        msgs=msgs / decisions, stepup=steps / decisions,
        friction=friction / tot["leg"] * 100,
        DR_off=tot["att_off_denied"] / max(1, tot["att_off"]),
        FPR_off=tot["leg_off_denied"] / max(1, tot["leg_off"]),
        # energy model: 0.40 J per radio message, 0.002 J per local decision, 0.15 J per step-up
        energy=(0.40 * msgs + 0.002 * decisions + 0.15 * steps) / decisions,
        n_dec=decisions, msgs_total=msgs, steps_total=steps,
    )
    for s in SCENARIOS[1:]:
        res["DR_" + s] = out[s]["att_denied"] / max(1, out[s]["att"])
    return res
