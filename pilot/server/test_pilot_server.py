"""Mechanical tests of the pilot server with a software 'device' and a synthetic attestation chain (NOT real attestation)."""
import base64, datetime, json, threading, time, urllib.request, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from http.server import ThreadingHTTPServer
import pilot_server as P
b64 = P.b64

def _der_len(n): return bytes([n]) if n < 128 else bytes([0x81, n]) if n < 256 else bytes([0x82, n >> 8, n & 255])
def tlv(t, v): return bytes([t]) + _der_len(len(v)) + v
def keydesc(challenge):
    return tlv(0x30, tlv(2, b"\x03") + tlv(10, b"\x01") + tlv(2, b"\x04") + tlv(10, b"\x01") + tlv(4, challenge))
def cert(subj, key, issuer_key, issuer_name, ext=None):
    n = lambda c: x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, c)])
    b = x509.CertificateBuilder().subject_name(n(subj)).issuer_name(n(issuer_name)).public_key(key.public_key()).serial_number(x509.random_serial_number()) \
        .not_valid_before(datetime.datetime(2026, 1, 1)).not_valid_after(datetime.datetime(2036, 1, 1))
    if ext: b = b.add_extension(x509.UnrecognizedExtension(P.ATT_OID, ext), critical=False)
    return b.sign(issuer_key, hashes.SHA256())

S = P.State(set()); srv = ThreadingHTTPServer(("127.0.0.1", 0), P.make_handler(S)); port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
def call(path, body=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req).read())
root = ec.generate_private_key(ec.SECP256R1()); dev = ec.generate_private_key(ec.SECP256R1())
def get_lease(level=3, chal=None, bad_chain=False):
    c = chal or call("/challenge")["challenge"]
    leaf = cert("dev", dev, root, "root", keydesc(base64.b64decode(c)))
    rootc = cert("root", root, root if not bad_chain else ec.generate_private_key(ec.SECP256R1()), "root")
    chain = [b64(x.public_bytes(serialization.Encoding.DER)) for x in (leaf, rootc)]
    return call("/lease", {"challenge": c, "chain": chain, "level": level})
def use(L, nonce, tamper=False):
    raw = base64.b64decode(L["lease"]); sig = dev.sign(raw + nonce.encode(), ec.ECDSA(hashes.SHA256()))
    if tamper: raw = raw.replace(b'"lvl":3', b'"lvl":1')
    return call("/use", {"lease": b64(raw), "lease_sig": L["sig"], "nonce": nonce, "sig": b64(sig)})

def test_issue_and_use():
    L = get_lease(); assert "lease" in L and L["attestation_level"] == 1
    assert use(L, "n1")["allow"] is True
def test_replay_rejected():
    L = get_lease(); assert use(L, "r1")["allow"]; r = use(L, "r1"); assert not r["allow"] and "replay" in r["reason"]
def test_tamper_rejected():
    L = get_lease(); r = use(L, "t1", tamper=True); assert not r["allow"]
def test_expiry():
    L = get_lease(level=4); raw = json.loads(base64.b64decode(L["lease"])); assert raw["ttl"] == 60
    P.TTL[4] = -1; L2 = get_lease(level=4); P.TTL[4] = 60; assert use(L2, "e1")["reason"] == "lease expired"
def test_challenge_mismatch_and_reuse():
    c = call("/challenge")["challenge"]; other = call("/challenge")["challenge"]
    leaf = cert("dev", dev, root, "root", keydesc(base64.b64decode(other))); rootc = cert("root", root, root, "root")
    chain = [b64(x.public_bytes(serialization.Encoding.DER)) for x in (leaf, rootc)]
    assert "mismatch" in call("/lease", {"challenge": c, "chain": chain})["error"]
    assert "unknown" in call("/lease", {"challenge": c, "chain": chain})["error"]
def test_bad_chain():
    assert "error" in get_lease(bad_chain=True)

def test_renew_and_forged_renew():
    L = get_lease(); dev_id = json.loads(base64.b64decode(L["lease"]))["dev"]
    c = call("/challenge")["challenge"]; sig = dev.sign(base64.b64decode(c) + b"4", ec.ECDSA(hashes.SHA256()))
    R = call("/renew", {"dev": dev_id, "challenge": c, "level": 4, "sig": b64(sig)}); assert json.loads(base64.b64decode(R["lease"]))["ttl"] == 60
    c = call("/challenge")["challenge"]; other = ec.generate_private_key(ec.SECP256R1()); sig = other.sign(base64.b64decode(c) + b"4", ec.ECDSA(hashes.SHA256()))
    assert call("/renew", {"dev": dev_id, "challenge": c, "level": 4, "sig": b64(sig)}).get("allow") is False
