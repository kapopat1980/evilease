"""Baselines. B2-B5 are APPROXIMATIONS of published methods (see README)."""
import math

ALPHA = 0.3   # all baselines receive the same exponentially smoothed inputs


class Smoothed:
    messages_per_decision = 2

    def __init__(self, offset=0.0, ttl=0.0, w=None):
        self.offset, self.ttl, self.w = offset, ttl, w
        self.reset()

    def reset(self):
        self.x = {"P": 0.5, "B": 0.5, "N": 0.5}
        self.seen = set()
        self.auth_t, self.auth_s = 0.0, 0.0
        self.cache = [-1.0] * 4

    def observe(self, i, x, now, mass=1.0):
        if i == "A":
            if x > 0.5:
                self.auth_t, self.auth_s = now, min(1.0, mass / 8.0)
            return
        self.x[i] = x if i not in self.seen else (1 - ALPHA) * self.x[i] + ALPHA * x
        self.seen.add(i)

    def _ask(self, factor, now, step_up):
        ok = step_up(factor)
        if ok:
            self.observe("A", 1.0, now, 8.0)
        return ok

    def decide(self, level, now, online, step_up):
        if self.ttl and now < self.cache[level - 1]:
            return True, None, 0
        granted, factor = self.rule(level, now, online, step_up)
        if granted and self.ttl:
            self.cache[level - 1] = now + self.ttl
        return granted, factor, 2 if online else 0


class StaticPolicy(Smoothed):
    """B1: password plus posture check at login; no re-evaluation."""
    def reset(self):
        super().reset()
        self.verdict = None

    def decide(self, level, now, online, step_up):
        first = self.verdict is None
        if first:
            self.verdict = self.x["P"] >= 0.5 + self.offset
        return self.verdict, None, 2 if (first and online) else 0


class DualThresholdRisk(Smoothed):
    """B2: weighted risk with allow/step-up/block regions (after Krishnan and Sreeja)."""
    def reset(self):
        super().reset()
        self.fails, self.fail_t = 0.0, 0.0

    def rule(self, level, now, online, step_up):
        auth = self.auth_s * 0.5 ** ((now - self.auth_t) / 30.0)
        wB, wP, wN, wA = self.w or (.35, .25, .15, .25)
        risk = (wB * (1 - self.x["B"]) + wP * (1 - self.x["P"])
                + wN * (1 - self.x["N"]) + wA * (1 - auth))
        decay = self.fails * 0.5 ** ((now - self.fail_t) / 30.0)
        risk += 0.05 * (math.exp(min(decay, 3.0)) - 1)
        low = (.40, .35, .30, .25)[level - 1] - self.offset
        if self.x["P"] < 0.35 + self.offset:            # hard admissibility rule
            return False, None
        if risk <= low:
            return True, None
        if risk <= low + 0.20:
            ok = self._ask("bio", now, step_up)
            if not ok:
                self.fails, self.fail_t = decay + 1, now
            return ok, "bio"
        return False, None


class WeightedScore(Smoothed):
    """B3: TS = .4B + .3N + .2D + .1T; >=80 allow, 60-79 MFA, <60 block (Jeong and Yang)."""
    def reset(self):
        super().reset()
        self.threat = 0.0

    def rule(self, level, now, online, step_up):
        t = max(0.0, 100 - 20 * self.threat)
        wB, wN, wP = self.w or (40, 30, 20)
        ts = wB * self.x["B"] + wN * self.x["N"] + wP * self.x["P"] + 0.1 * t
        ts -= 100 * self.offset
        if ts >= 80:
            return True, None
        if ts >= 60:
            ok = self._ask("bio", now, step_up)
            self.threat += 0 if ok else 1
            return ok, "bio"
        self.threat += 1
        return False, None


class SubjectiveLogic(Smoothed):
    """B4: user, device, channel opinions against a sensitivity risk level (after Bradatsch et al.)."""
    U = 0.2

    def rule(self, level, now, online, step_up):
        auth = 0.5 + 0.5 * self.auth_s * 0.5 ** ((now - self.auth_t) / 480.0)
        entities = ((self.x["B"] + auth) / 2, self.x["P"], self.x["N"])
        risk = (.40, .50, .60, .70)[level - 1] + self.offset
        proj = [e * (1 - self.U) + 0.5 * self.U for e in entities]
        return all(p > risk for p in proj), None


class WindowReauth(Smoothed):
    """B5: re-authentication on window, inactivity, network change, sensitive request (after Ma et al.)."""
    def reset(self):
        super().reset()
        self.last_req, self.fails, self.netchg = None, 0, False
        self.prev_n = None

    def observe(self, i, x, now, mass=1.0):
        if i == "N":
            if self.prev_n is not None and abs(x - self.prev_n) > 0.35 + self.offset:
                self.netchg = True
            self.prev_n = x
        super().observe(i, x, now, mass)

    def rule(self, level, now, online, step_up):
        if self.fails > 3:
            return False, None
        idle = self.last_req is not None and now - self.last_req > 5.0
        self.last_req = now
        trigger = (now - self.auth_t > 15.0) or idle or self.netchg or level == 4
        if not trigger:
            return True, None
        ok = self._ask("bio", now, step_up)
        self.netchg = False
        self.fails = 0 if ok else self.fails + 1
        return ok, "bio"


class TrustEdgeStyle(Smoothed):
    """B6: reliability-weighted risk, recursive trust state and hysteretic graduated policy (after Ayari et al., TrustEdge-AI).
    Per observation of source i: A_i = 1 - x; B_i = eta*B_i + (1-eta)*A_i; reliability 1-U with U the binary entropy of x;
    R_i = (1-U)*B_i + U*0.5; R = sum_i w_i R_i; T <- rho*T + (1-rho)*(1-R).  Successful step-up applies the recovery gate
    T <- min(1, T + kappa*(1-T)).  Policy per sensitivity level: allow if T >= tA, step-up if tA-width <= T < tA, deny below,
    with hysteresis margin h around the allow boundary once allowed.  Simplifications: no neighbourhood context, no human
    escalation, class-probability uncertainty replaced by the binary entropy of the score."""
    def __init__(self, offset=0.0, ttl=0.0, w=None):
        # w = (eta, rho, kappa, width, h, wB, wP, wN) or None for the defaults
        self.p = w or (0.5, 0.9, 0.3, 0.15, 0.02, .4, .3, .3)
        super().__init__(offset, ttl, None)

    def reset(self):
        super().reset()
        self.Bm = {"P": None, "B": None, "N": None}
        self.Rr = {"P": 0.5, "B": 0.5, "N": 0.5}
        self.T = 0.5
        self.allowed = [False] * 4

    def observe(self, i, x, now, mass=1.0):
        if i == "A":
            if x > 0.5:
                self.T = min(1.0, self.T + self.p[2] * (1 - self.T))
                self.auth_t, self.auth_s = now, min(1.0, mass / 8.0)
            else:
                self.T = max(0.0, self.T - 0.2)
            return
        eta, rho = self.p[0], self.p[1]
        a = 1 - x
        self.Bm[i] = a if self.Bm[i] is None else eta * self.Bm[i] + (1 - eta) * a
        xx = min(max(x, 1e-6), 1 - 1e-6)
        U = -(xx * math.log2(xx) + (1 - xx) * math.log2(1 - xx))
        self.Rr[i] = (1 - U) * self.Bm[i] + U * 0.5
        wB, wP, wN = self.p[5:8]
        R = (wB * self.Rr["B"] + wP * self.Rr["P"] + wN * self.Rr["N"]) / (wB + wP + wN)
        self.T = rho * self.T + (1 - rho) * (1 - R)
        self.seen.add(i)

    def rule(self, level, now, online, step_up):
        width, h = self.p[3], self.p[4]
        tA = (.60, .65, .70, .75)[level - 1] + self.offset      # larger offset = stricter, as for B2-B4
        k = level - 1
        allow_at = tA - (h if self.allowed[k] else -h)
        if self.T >= allow_at:
            self.allowed[k] = True
            return True, None
        self.allowed[k] = False
        if self.T >= tA - width:
            ok = self._ask("bio", now, step_up)
            return ok, "bio"
        return False, None
