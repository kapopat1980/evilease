"""VERSION 2 (order-preserving, adds RSSI-only scores). Turn the CRAWDAD buffalo/phonelab-wifi logs (Shi, Qiao, Koutsonikolas, Challen; IEEE DataPort, CC BY 4.0, 284 phones,
Nov 2014 - Apr 2015) into REAL network inputs for the EviLease simulator.  Runs LOCALLY; the output is a small pool file.

Inputs (extract the .tgz files; layout is <event>/<device>/yyyy-mm-dd.json.gz, one JSON object per line):
    WifiConnectedState/   fields: timestamp (UTC epoch s), connected (bool)
    WifiRSSIChange/       fields: timestamp, BSSID, RSSI (dBm)
(WifiScanResult, 3.3 GB, is NOT needed.)

What is produced
  1. CONNECTIVITY SPELLS.  For every device, consecutive WifiConnectedState events give alternating spells of
     "Wi-Fi associated" (online) and "not associated" (offline).  Spell length in minutes.  Spells longer than MAXSPELL
     (360 min: phone off, logging gap, night) are dropped and counted.  This is a PROXY: a phone without Wi-Fi may still have
     cellular data, so the offline spells are pessimistic for an enterprise that allows cellular access.
  2. NETWORK SCORES.  Every WifiRSSIChange reading becomes
         score = 0.5 * clip((RSSI + 90) / 50, 0, 1) + 0.5 * min(1, days_seen / 5)
     where days_seen = number of EARLIER distinct days on which this device had seen this BSSID.  "normal" pool = readings of
     familiar access points (days_seen >= 3); "unfamiliar" pool = readings on access points the device has never seen before
     (days_seen == 0).  The first 3 days of each device are skipped (no history yet).  The weights 0.5/0.5 and the 90/50 dBm
     mapping are our own choices, fixed here in advance.
Output: <out>/phonelab_pools_v2.npz and <out>/phonelab_report_v2.json.  Pools are kept IN TIME ORDER per device (first K readings per device)
  so that a simulated session can replay a real consecutive run; normal_rssi / unfamiliar_rssi are the same readings scored by signal strength only.

Usage:  python phonelab_scores_v2.py "D:\\phonelab" --out out_phonelab
        ("D:\\phonelab" must contain the folders WifiConnectedState and WifiRSSIChange)
Needs:  python 3.9+, numpy.   No other packages.   Expected run time: a few minutes.
"""
import argparse, gzip, json, os
from collections import defaultdict
import numpy as np

MAXSPELL = 360.0     # minutes
SKIP_DAYS = 3
K_NET = 1000         # max readings kept per device and pool (first ones, in time order)
K_SPELL = 400        # max spells kept per device and pool (first ones, in time order)


def lines(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt", encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln:
                continue
            try:
                yield json.loads(ln)
            except ValueError:
                continue


def ts(o):
    t = o.get("timestamp")
    if t is None:
        return None
    t = float(t)
    return t / 1000.0 if t > 1e11 else t


def device_files(root, event):
    base = os.path.join(root, event)
    if not os.path.isdir(base):
        raise SystemExit(f"folder not found: {base}")
    out = defaultdict(list)
    for dp, _, fn in os.walk(base):
        for f in fn:
            if f.endswith(".json.gz") or f.endswith(".json"):
                out[os.path.relpath(dp, base).split(os.sep)[0]].append(os.path.join(dp, f))
    return out


def spells_for(files):
    ev = []
    for p in sorted(files):
        for o in lines(p):
            t, c = ts(o), o.get("connected")
            if t is not None and c is not None:
                ev.append((t, bool(c)))
    ev.sort()
    on, off, dropped = [], [], 0
    for (t0, c0), (t1, c1) in zip(ev, ev[1:]):
        if c0 == c1:
            continue
        m = (t1 - t0) / 60.0
        if m <= 0:
            continue
        if m > MAXSPELL:
            dropped += 1
            continue
        (on if c0 else off).append(m)
    return on[:K_SPELL], off[:K_SPELL], dropped


def rssi_scores(files):
    rows = []
    for p in sorted(files):
        for o in lines(p):
            t, b, r = ts(o), o.get("BSSID"), o.get("RSSI")
            if t is not None and b is not None and r is not None:
                rows.append((t, str(b), float(r)))
    rows.sort()
    if not rows:
        return [], [], [], []
    day0 = int(rows[0][0] // 86400)
    seen = defaultdict(set)
    today, today_new = None, defaultdict(set)
    nf, nr, uf, ur = [], [], [], []           # normal full score, normal RSSI-only, unfamiliar full, unfamiliar RSSI-only
    for t, b, r in rows:
        d = int(t // 86400)
        if d != today:
            for bb, ds in today_new.items():
                seen[bb] |= ds
            today_new = defaultdict(set)
            today = d
        n = len(seen[b])
        today_new[b].add(d)
        if d - day0 < SKIP_DAYS:
            continue
        rs = min(1.0, max(0.0, (r + 90.0) / 50.0))
        sc = 0.5 * rs + 0.5 * min(1.0, n / 5.0)
        if n >= 3 and len(nf) < K_NET:
            nf.append(sc); nr.append(rs)
        elif n == 0 and len(uf) < K_NET:
            uf.append(sc); ur.append(rs)
    return nf, nr, uf, ur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--out", default="out_phonelab")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    on, off, dropped, devs = [], [], 0, 0
    for dev, fl in sorted(device_files(a.root, "WifiConnectedState").items()):
        o1, o2, d = spells_for(fl)
        on += o1; off += o2; dropped += d; devs += 1
    nf, nr, uf, ur = [], [], [], []
    for dev, fl in sorted(device_files(a.root, "WifiRSSIChange").items()):
        r = rssi_scores(fl)
        nf += r[0]; nr += r[1]; uf += r[2]; ur += r[3]
    pools = dict(normal=np.asarray(nf, np.float32), unfamiliar=np.asarray(uf, np.float32),
                 normal_rssi=np.asarray(nr, np.float32), unfamiliar_rssi=np.asarray(ur, np.float32),
                 spells_on=np.asarray(on, np.float32), spells_off=np.asarray(off, np.float32))
    for k, v in pools.items():
        if len(v) < 100:
            raise SystemExit(f"pool '{k}' has only {len(v)} values: check the folder layout and field names")
    np.savez(os.path.join(a.out, "phonelab_pools_v2.npz"), **pools)
    def lag1(x):
        x = np.asarray(x, float)
        return float(np.corrcoef(x[:-1], x[1:])[0, 1])
    rep = {"devices_with_connectivity_events": devs, "spells_dropped_over_max": dropped, "max_spell_min": MAXSPELL,
           **{f"n_{k}": int(len(v)) for k, v in pools.items()},
           **{f"mean_{k}": float(np.mean(v)) for k, v in pools.items()},
           **{f"lag1_{k}": lag1(v) for k, v in pools.items()},
           "median_spells_on_min": float(np.median(pools["spells_on"])), "median_spells_off_min": float(np.median(pools["spells_off"])),
           "prob_normal_above_unfamiliar_full": float(np.mean([x > y for x in pools["normal"][::50][:2000] for y in pools["unfamiliar"][::50][:2000]])),
           "prob_normal_above_unfamiliar_rssi_only": float(np.mean([x > y for x in pools["normal_rssi"][::50][:2000] for y in pools["unfamiliar_rssi"][::50][:2000]]))}
    json.dump(rep, open(os.path.join(a.out, "phonelab_report_v2.json"), "w"), indent=1)
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
