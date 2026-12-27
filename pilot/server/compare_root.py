"""Compare the root certificate that the phone presented (chain.pem, last certificate) with Google's published roots:
fingerprints, public keys (SPKI) and validity.  Run in the server folder:  python compare_root.py"""
import re, hashlib, urllib.request
from cryptography import x509
from cryptography.hazmat.primitives import serialization as S
def load(txt):
    txt = txt.replace("\\r", "").replace("\\n", "\n")
    out = []
    for b in re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", txt, re.S):
        try: out.append(x509.load_pem_x509_certificate("\n".join(l.strip() for l in b.splitlines()).encode()))
        except Exception: pass
    return out
spki = lambda c: hashlib.sha256(c.public_key().public_bytes(S.Encoding.DER, S.PublicFormat.SubjectPublicKeyInfo)).hexdigest()
fp = lambda c: hashlib.sha256(c.public_bytes(S.Encoding.DER)).hexdigest()
dev = load(open("chain.pem").read()); root = dev[-1]
pub = load(urllib.request.urlopen("https://android.googleapis.com/attestation/root", timeout=30).read().decode())
print("PHONE ROOT   fp", fp(root)[:16], "spki", spki(root)[:16], root.not_valid_before_utc.date(), root.not_valid_after_utc.date())
for c in pub:
    print("GOOGLE ROOT  fp", fp(c)[:16], "spki", spki(c)[:16], c.not_valid_before_utc.date(), c.not_valid_after_utc.date(),
          "<- same public key as the phone's root" if spki(c) == spki(root) else "")
