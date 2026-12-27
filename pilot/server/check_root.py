"""Compare the attestation root fingerprint stored by the pilot with Google's published Android attestation roots.
Run on your laptop (needs internet):  pip install cryptography  then  python check_root.py
Prints each published root's SHA-256 fingerprint and whether it equals the pilot's."""
import re, sys, urllib.request, hashlib
from cryptography import x509
from cryptography.hazmat.primitives import serialization
PILOT = "1ef1a04b8ba58ab94589ac498c8982a783f24ea7307e0159a0c3a73b377d87cc"
pem = urllib.request.urlopen("https://android.googleapis.com/attestation/root", timeout=30).read().decode()
pem = pem.replace("\\r", "").replace("\\n", "\n")      # the service may return the PEM text with literal backslash-n sequences
found = False
for block in re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", pem, re.S):
    block = "\n".join(l.strip() for l in block.splitlines())
    try: c = x509.load_pem_x509_certificate(block.encode())
    except Exception as e: print("could not parse one block:", e); continue
    fp = hashlib.sha256(c.public_bytes(serialization.Encoding.DER)).hexdigest()
    hit = fp == PILOT; found |= hit
    print(("MATCH  " if hit else "       ") + fp, c.subject.rfc4514_string()[:70], c.not_valid_before_utc.date(), c.not_valid_after_utc.date())
print("\nRESULT:", "pilot root is a published Google attestation root" if found else "pilot root NOT in the published list (send me this output)")
