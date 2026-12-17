"""Reference implementation of the signed lease (PDP issues, PEP verifies).  Not a mobile implementation: it runs on the
host (Python, `cryptography` Ed25519) and is used for (i) unit tests of the lease protocol and (ii) a micro-benchmark of
signing and verification cost.

Token (canonical JSON, then Ed25519 signature):  {dev, level, dur, epoch, nonce}
  * dur   : validity in minutes, chosen by the PDP as the margin-derived lease (<= L[level]);
  * epoch : per-device counter, increased by the PDP on every denial or failed step-up (revocation);
  * nonce : random 16 bytes, remembered by the PEP to reject replays.
The PEP measures the lease on its OWN monotonic clock from the moment it accepted the token, so the token carries a duration,
not an absolute time, and a device clock change cannot extend it (Proposition 3 assumes a monotonic clock the attacker cannot rewind).
"""
import json, os, time
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

MAX_LEASE = (30.0, 15.0, 5.0, 1.0)      # minutes, per sensitivity level


class PDP:
    def __init__(self):
        self._sk = Ed25519PrivateKey.generate()
        self.public_key = self._sk.public_key()
        self.epoch = {}

    def revoke(self, dev):
        self.epoch[dev] = self.epoch.get(dev, 0) + 1

    def issue(self, dev, level, dur):
        dur = min(float(dur), MAX_LEASE[level - 1])
        body = json.dumps({"dev": dev, "level": level, "dur": dur, "epoch": self.epoch.get(dev, 0),
                           "nonce": os.urandom(16).hex()}, sort_keys=True, separators=(",", ":")).encode()
        return body, self._sk.sign(body)


class PEP:
    def __init__(self, pdp_public_key, dev, clock=time.monotonic):
        self.pk, self.dev, self.clock = pdp_public_key, dev, clock
        self.leases = {}                 # level -> expiry on the local monotonic clock (seconds)
        self.seen = set()
        self.epoch = 0

    def accept(self, body, sig, pdp_epoch):
        """pdp_epoch: current epoch announced by the PDP in the same signed exchange (we pass it explicitly in tests)."""
        try:
            self.pk.verify(sig, body)
        except InvalidSignature:
            return False
        t = json.loads(body)
        if t["dev"] != self.dev or not (1 <= t["level"] <= 4) or t["dur"] > MAX_LEASE[t["level"] - 1] or t["dur"] < 0:
            return False
        if t["nonce"] in self.seen or t["epoch"] < pdp_epoch:
            return False
        self.seen.add(t["nonce"]); self.epoch = pdp_epoch
        self.leases[t["level"]] = self.clock() + 60.0 * t["dur"]
        return True

    def valid(self, level, local_trust_ok):
        """A lease is used only while unexpired AND the local trust re-check still passes."""
        return local_trust_ok and self.clock() < self.leases.get(level, -1.0)

    def revoke_all(self):
        self.leases.clear()


def benchmark(n=5000):
    pdp = PDP(); pep = PEP(pdp.public_key, "d1")
    t0 = time.perf_counter()
    toks = [pdp.issue("d1", 2, 10.0) for _ in range(n)]
    t_sign = (time.perf_counter() - t0) / n
    t0 = time.perf_counter()
    for b, s in toks:
        pdp.public_key.verify(s, b)
    t_ver = (time.perf_counter() - t0) / n
    return {"sign_us": t_sign * 1e6, "verify_us": t_ver * 1e6, "token_bytes": len(toks[0][0]) + len(toks[0][1]), "n": n}


if __name__ == "__main__":
    r = benchmark(); json.dump(r, open("results/lease_prototype_bench.json", "w"), indent=1); print(r)
