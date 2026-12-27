"""Policy server for the real-device lease pilot (ECDSA P-256 leases, Android key attestation).
Run:  python3 pilot_server.py --port 8080 [--root-pins pins.txt]
Endpoints (JSON over HTTP; pilot on a LAN only):
  GET  /pubkey               server lease-signing key (base64 SPKI DER); the app pins it on first use
  GET  /challenge            fresh nonce used as the attestation challenge
  POST /lease                {challenge, chain:[b64 DER certs, leaf first], level}  -> signed lease
  POST /renew                {dev, challenge, level, sig}  renewal by proof of possession (no new attestation)
  POST /use                  {lease, nonce, sig}  device proof of possession over (lease||nonce) -> allow/deny + reason
Every response carries server-side processing time in 'srv_us'. A counter of messages per device is kept for the report."""
import argparse, base64, json, os, secrets, time, hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding

ATT_OID = x509.ObjectIdentifier("1.3.6.1.4.1.11129.2.1.17")
TTL = {1: 1800, 2: 900, 3: 300, 4: 60}          # seconds, = the paper's lease caps (30/15/5/1 min)
b64 = lambda b: base64.b64encode(b).decode()
unb = lambda s: base64.b64decode(s)

def _der(buf, i):
    tag = buf[i]; l = buf[i + 1]; i += 2
    if l & 0x80:
        n = l & 0x7F; l = int.from_bytes(buf[i:i + n], "big"); i += n
    return tag, buf[i:i + l], i + l

def parse_key_description(ext):
    """Return (attestation_security_level, keymaster_security_level, challenge bytes) from the KeyDescription extension."""
    tag, body, _ = _der(ext, 0); assert tag == 0x30
    i = 0; vals = []
    for _ in range(5):
        t, v, i = _der(body, i); vals.append((t, v))
    return int.from_bytes(vals[1][1], "big"), int.from_bytes(vals[3][1], "big"), vals[4][1]

def _check(cert, issuer_pub):
    h = cert.signature_hash_algorithm
    if isinstance(issuer_pub, ec.EllipticCurvePublicKey): issuer_pub.verify(cert.signature, cert.tbs_certificate_bytes, ec.ECDSA(h))
    else: issuer_pub.verify(cert.signature, cert.tbs_certificate_bytes, padding.PKCS1v15(), h)

def verify_chain(chain):
    """Each certificate must be signed by the next one; the last one must be self-signed. Trust is then decided by the root pin."""
    for a, b in zip(chain, chain[1:]): _check(a, b.public_key())
    _check(chain[-1], chain[-1].public_key())

class State:
    def __init__(self, pins):
        kf = os.path.join(os.path.dirname(os.path.abspath(__file__)), "server_key.pem")   # persisted so the app's pinned key survives restarts
        if os.path.exists(kf): self.key = serialization.load_pem_private_key(open(kf, "rb").read(), None)
        else:
            self.key = ec.generate_private_key(ec.SECP256R1())
            open(kf, "wb").write(self.key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        self.chal = {}; self.nonces = set(); self.msgs = {}; self.pins = pins; self.devices = {}
    def pub(self): return self.key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)

def make_handler(S):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _send(self, obj, code=200):
            b = json.dumps(obj).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        def do_GET(self):
            t0 = time.perf_counter()
            if self.path == "/pubkey": return self._send({"pub": b64(S.pub())})
            if self.path == "/challenge":
                c = secrets.token_bytes(32); S.chal[b64(c)] = time.time() + 120
                return self._send({"challenge": b64(c)})
            if self.path == "/stats": return self._send({"msgs": S.msgs})
            self._send({"error": "not found"}, 404)
        def do_POST(self):
            t0 = time.perf_counter(); n = int(self.headers.get("Content-Length", 0)); req = json.loads(self.rfile.read(n) or b"{}")
            try:
                out = self.lease(req) if self.path == "/lease" else self.use(req) if self.path == "/use" else self.renew(req) if self.path == "/renew" else {"error": "not found"}
            except Exception as e:
                out = {"allow": False, "error": f"{type(e).__name__}: {e}"}
            out["srv_us"] = int((time.perf_counter() - t0) * 1e6); self._send(out)
        def lease(self, r):
            c = r["challenge"]; exp = S.chal.pop(c, 0)
            if exp < time.time(): return {"error": "unknown or expired challenge"}
            chain = [x509.load_der_x509_certificate(unb(x)) for x in r["chain"]]
            verify_chain(chain)
            att_lvl, km_lvl, ch = parse_key_description(chain[0].extensions.get_extension_for_oid(ATT_OID).value.value)
            if b64(ch) != c: return {"error": "attestation challenge mismatch"}
            root_fp = hashlib.sha256(chain[-1].public_bytes(serialization.Encoding.DER)).hexdigest()
            dump = [{"pos": i, "subject": c_.subject.rfc4514_string(), "issuer": c_.issuer.rfc4514_string(), "serial": hex(c_.serial_number),
                     "not_before": str(c_.not_valid_before_utc.date()), "not_after": str(c_.not_valid_after_utc.date()),
                     "sha256": hashlib.sha256(c_.public_bytes(serialization.Encoding.DER)).hexdigest()} for i, c_ in enumerate(chain)]
            try: open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "chain_dump.json"), "w").write(json.dumps(dump, indent=1))
            except Exception: pass
            try: open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "chain.pem"), "w").write("".join(c_.public_bytes(serialization.Encoding.PEM).decode() for c_ in chain))
            except Exception: pass
            print("attestation chain:", *[f"[{d['pos']}] {d['subject'][:60]} <- {d['issuer'][:60]} {d['sha256'][:16]}" for d in dump], sep="\n  ")
            pinned = bool(S.pins) and root_fp in S.pins      # True only if a pin list was supplied and the root is in it
            pub = chain[0].public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
            dev = hashlib.sha256(pub).hexdigest()[:16]; S.devices[dev] = pub
            out = self.issue(dev, int(r.get("level", 3)))
            out.update({"attestation_level": att_lvl, "keymaster_level": km_lvl, "root_sha256": root_fp, "root_pinned": pinned}); return out
        def issue(self, dev, lvl):
            body = {"dev": dev, "lvl": lvl, "iat": time.time(), "ttl": TTL[lvl], "nonce": secrets.token_hex(8)}
            raw = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
            S.msgs[dev] = S.msgs.get(dev, 0) + 2
            return {"lease": b64(raw), "sig": b64(S.key.sign(raw, ec.ECDSA(hashes.SHA256())))}
        def renew(self, r):
            """Renewal without a new attestation: the device proves possession of the attested key over (challenge || level)."""
            dev = r["dev"]; c = r["challenge"]; lvl = int(r.get("level", 3))
            if dev not in S.devices: return {"error": "unknown device"}
            if S.chal.pop(c, 0) < time.time(): return {"error": "unknown or expired challenge"}
            serialization.load_der_public_key(S.devices[dev]).verify(unb(r["sig"]), unb(c) + str(lvl).encode(), ec.ECDSA(hashes.SHA256()))
            return self.issue(dev, lvl)
        def use(self, r):
            raw = unb(r["lease"]); S.key.public_key().verify(unb(r["lease_sig"]), raw, ec.ECDSA(hashes.SHA256()))
            L = json.loads(raw); dev = L["dev"]
            if dev not in S.devices: return {"allow": False, "reason": "unknown device"}
            S.msgs[dev] = S.msgs.get(dev, 0) + 1
            if time.time() > L["iat"] + L["ttl"]: return {"allow": False, "reason": "lease expired"}
            nonce = r["nonce"]
            if nonce in S.nonces: return {"allow": False, "reason": "replayed nonce"}
            try: serialization.load_der_public_key(S.devices[dev]).verify(unb(r["sig"]), raw + nonce.encode(), ec.ECDSA(hashes.SHA256()))
            except Exception: return {"allow": False, "reason": "bad proof of possession"}
            S.nonces.add(nonce); return {"allow": True, "reason": "ok"}
    return H

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=8080); ap.add_argument("--root-pins", default=None); a = ap.parse_args()
    pins = set(open(a.root_pins).read().split()) if a.root_pins else set()
    S = State(pins); print("lease signing key (SPKI b64):", b64(S.pub())); print("listening on 0.0.0.0:%d" % a.port)
    ThreadingHTTPServer(("0.0.0.0", a.port), make_handler(S)).serve_forever()
