import math, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from evilease import EviLease, Config
from simulator import World, build, evaluate
from baselines import WeightedScore


def fresh():
    m = EviLease(); m.observe("A", 1, 0, 8.0)
    for s in "PNB": m.observe(s, .9, 0, 3.0)
    return m


def test_stale_device_converges_below_lowest_threshold():
    m = fresh()
    assert m.trust(0) > .74
    assert m.trust(5000) < min(Config().theta)       # Proposition 3


def test_veto_floor():                                # Proposition 1
    m = EviLease()
    for s in "NBA": m.observe(s, 1.0, 0, 50.0)
    m.observe("P", 0.0, 0, 50.0)
    assert m.trust(0) < Config().theta[0]


def test_lease_bounded_and_valid():
    m = fresh()
    for lvl in (1, 2, 3, 4):
        tau = m.lease_time(lvl, 0)
        assert 0 <= tau <= Config().max_lease[lvl - 1]
        if tau > 0: assert m.trust(tau) >= m.threshold(lvl) - 1e-9


def test_negative_evidence_persists_longer():
    m = EviLease(); m.observe("B", 0.0, 0, 5.0); m.observe("B", 1.0, 0, 5.0)
    r, s = m._aged("B", 20.0)
    assert s / 5.0 > r / 5.0


def test_lease_does_not_change_decisions():
    w = build(11, World(n_legit=20, n_attack=5))
    a = evaluate(EviLease(), w); b = evaluate(EviLease(Config(leases=False)), w)
    for k in ("DR", "FPR", "F1", "friction", "exposure"): assert a[k] == b[k]
    assert a["msgs"] < b["msgs"]


def test_determinism():
    w1 = build(5, World(n_legit=10, n_attack=3)); w2 = build(5, World(n_legit=10, n_attack=3))
    assert evaluate(EviLease(), w1) == evaluate(EviLease(), w2)
    assert evaluate(WeightedScore(), w1) == evaluate(WeightedScore(), w2)
