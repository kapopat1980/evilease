import pytest
from lease_prototype import PDP, PEP, MAX_LEASE


class FakeClock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t


def mk():
    pdp = PDP(); clk = FakeClock(); return pdp, PEP(pdp.public_key, "d1", clk), clk


def test_valid_lease_then_expiry():
    pdp, pep, clk = mk()
    b, s = pdp.issue("d1", 2, 10.0)
    assert pep.accept(b, s, 0) and pep.valid(2, True)
    clk.t = 60 * 10 - 1; assert pep.valid(2, True)
    clk.t = 60 * 10 + 1; assert not pep.valid(2, True)


def test_local_recheck_overrides_lease():
    pdp, pep, clk = mk(); b, s = pdp.issue("d1", 1, 20.0)
    assert pep.accept(b, s, 0) and not pep.valid(1, False)


def test_tamper_wrong_key_and_replay_rejected():
    pdp, pep, clk = mk(); b, s = pdp.issue("d1", 3, 3.0)
    assert not pep.accept(b.replace(b'"dur":3.0', b'"dur":5.0'), s, 0)
    other = PDP(); b2, s2 = other.issue("d1", 3, 3.0); assert not pep.accept(b2, s2, 0)
    assert pep.accept(b, s, 0) and not pep.accept(b, s, 0)


def test_cap_per_level_and_device_binding():
    pdp, pep, clk = mk(); b, s = pdp.issue("d1", 4, 99.0)
    assert pep.accept(b, s, 0); clk.t = 61; assert not pep.valid(4, True)       # capped at 1 minute
    b2, s2 = pdp.issue("other", 1, 5.0); assert not pep.accept(b2, s2, 0)


def test_revocation_epoch_rejects_old_tokens():
    pdp, pep, clk = mk(); b, s = pdp.issue("d1", 1, 5.0)
    pdp.revoke("d1"); assert not pep.accept(b, s, pdp.epoch["d1"])
    b2, s2 = pdp.issue("d1", 1, 5.0); assert pep.accept(b2, s2, pdp.epoch["d1"])
