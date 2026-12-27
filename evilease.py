"""EviLease: evidence-ageing trust leases (reference implementation)."""
import math
from dataclasses import dataclass, field, replace

SOURCES = ("P", "B", "N", "A")          # posture, behaviour, network, authentication
# Authenticators: friction cost, evidence mass added on success, usable offline
FACTORS = {"pin": (1.5, 4.0, True), "bio": (1.0, 8.0, True),
           "push": (2.0, 6.0, False), "fido": (3.0, 12.0, True)}


@dataclass(frozen=True)
class Config:
    weights: tuple = (("P", .25), ("B", .35), ("N", .15), ("A", .25))
    half_life: tuple = (("P", 60.0), ("B", 5.0), ("N", 15.0), ("A", 30.0))  # minutes
    kappa: float = 3.0                  # negative evidence ages kappa times slower
    prior_weight: float = 2.0           # W
    base_rate: float = 0.5              # a
    theta: tuple = (.55, .62, .68, .74)  # threshold per sensitivity level 1..4
    max_lease: tuple = (30.0, 15.0, 5.0, 1.0)  # minutes
    offset: float = 0.0                 # calibration shift applied to theta
    surprise_gain: float = 0.0          # v2: extra negative mass for readings below the current source trust
    forget_gain: float = 0.0            # v3: surprising LOW reading forgets positive evidence, r <- r*exp(-g*u), u = trust - reading
    recover_gain: float = 0.0           # v3: surprising HIGH reading forgets negative evidence, s <- s*exp(-c*u), u = reading - trust
    trig_mass: float = 1.0              # v10: evidence mass of an event-triggered posture reading (1 = same as a scheduled one)
    lease_fixed: float = 0.0            # >0: fixed lease length in minutes instead of the margin-derived one (control)
    absolution: float = 0.5             # share of negative B evidence kept after strong step-up
    # ablation switches
    time_ageing: bool = True
    uncertainty: bool = True
    geometric: bool = True
    adaptive_factor: bool = True
    leases: bool = True
    lease_recheck: bool = True          # False: bearer-token semantics, a valid token is honoured without re-evaluating trust until it expires
    sensitivity_aware: bool = True


class EviLease:
    def __init__(self, cfg=Config()):
        self.c = cfg
        self.w = dict(cfg.weights)
        self.h = dict(cfg.half_life)
        self.reset()

    def reset(self):
        self.r = dict.fromkeys(SOURCES, 0.0)
        self.s = dict.fromkeys(SOURCES, 0.0)
        self.t = dict.fromkeys(SOURCES, 0.0)
        self.lease = [-1.0] * 4

    # ---- evidence ----
    def _aged(self, i, now):
        r, s = self.r[i], self.s[i]
        if self.c.time_ageing:
            dt = max(0.0, now - self.t[i])
            r *= 0.5 ** (dt / self.h[i])
            s *= 0.5 ** (dt / (self.h[i] * self.c.kappa))
        return r, s

    def observe(self, i, x, now, mass=1.0):
        neg = 1.0
        if self.c.surprise_gain > 0 and i != "A":
            neg += self.c.surprise_gain * max(0.0, self.source_trust(i, now) - x)
        r, s = self._aged(i, now)
        if not self.c.time_ageing:       # count-based forgetting only
            r, s = r * 0.85, s * 0.85
        if (self.c.forget_gain > 0 or self.c.recover_gain > 0) and i != "A":
            tau = (r + self.c.base_rate * self.c.prior_weight) / (r + s + self.c.prior_weight)
            u = tau - x
            if u > 0:
                r *= math.exp(-self.c.forget_gain * u)
            else:
                s *= math.exp(-self.c.recover_gain * (-u))
        self.r[i], self.s[i], self.t[i] = r + mass * x, s + mass * (1 - x) * neg, now

    def observe_trigger(self, i, x, now):
        self.observe(i, x, now, self.c.trig_mass)

    # ---- trust ----
    def source_trust(self, i, now):
        r, s = self._aged(i, now)
        if not self.c.uncertainty:
            return r / (r + s) if r + s > 1e-9 else self.c.base_rate
        W = self.c.prior_weight
        return (r + self.c.base_rate * W) / (r + s + W)

    def trust(self, now):
        if self.c.geometric:
            return math.exp(sum(self.w[i] * math.log(max(self.source_trust(i, now), 1e-6)) for i in SOURCES))
        return sum(self.w[i] * self.source_trust(i, now) for i in SOURCES)

    def threshold(self, level):
        base = self.c.theta[level - 1] if self.c.sensitivity_aware else self.c.theta[1]
        return base + self.c.offset

    def lease_time(self, level, now, tol=0.05):
        """Longest tau <= max_lease with trust(now+tau) >= threshold (bisection)."""
        th, hi = self.threshold(level), self.c.max_lease[level - 1]
        if self.trust(now) < th:
            return 0.0
        if self.c.lease_fixed > 0:
            return self.c.lease_fixed
        if self.trust(now + hi) >= th:
            return hi
        lo = 0.0
        while hi - lo > tol:
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if self.trust(now + mid) >= th else (lo, mid)
        return lo

    # ---- step-up ----
    def _apply_success(self, name, now):
        self.observe("A", 1.0, now, FACTORS[name][1])
        if name in ("bio", "fido"):
            r, s = self._aged("B", now)
            self.r["B"], self.s["B"], self.t["B"] = r, s * self.c.absolution, now

    def choose_factor(self, level, now, online):
        """Cheapest available authenticator whose success would close the trust deficit."""
        if not self.c.adaptive_factor:
            return "bio"
        saved = (dict(self.r), dict(self.s), dict(self.t))
        for name in sorted(FACTORS, key=lambda n: FACTORS[n][0]):
            if not online and not FACTORS[name][2]:
                continue
            self._apply_success(name, now)
            ok = self.trust(now) >= self.threshold(level)
            self.r, self.s, self.t = (dict(d) for d in saved)
            if ok:
                return name
        return None

    # ---- decision ----
    def decide(self, level, now, online, step_up):
        """step_up(factor)->bool. Returns (granted, factor_used, server_messages)."""
        k = level - 1
        th = self.threshold(level)
        if self.c.leases and now < self.lease[k] and (not self.c.lease_recheck or self.trust(now) >= th):
            return True, None, 0
        if self.trust(now) >= th:
            self.lease[k] = now + self.lease_time(level, now)
            return True, None, 2 if online else 0
        factor = self.choose_factor(level, now, online)
        if factor is None:
            self.lease = [-1.0] * 4
            return False, None, 2 if online else 0
        if step_up(factor):
            self._apply_success(factor, now)
            self.lease[k] = now + self.lease_time(level, now)
            return self.trust(now) >= th, factor, 2 if online else 0
        self.observe("A", 0.0, now, FACTORS[factor][1])
        self.lease = [-1.0] * 4
        return False, factor, 2 if online else 0
