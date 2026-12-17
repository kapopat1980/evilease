"""Device-posture score pools from REAL VirusTotal detection counts in MH-100K (CC BY 4.0, Rocha et al. 2023,
doi:10.6084/m9.figshare.24328885; 101,934 apps, 2010-2022 AndroZoo samples).
Assumptions (ours): a device holds 25 apps; each app is clean (vt_detection = 0) except that with probability 0.01 it is a
'grey' app (labelled benign by the dataset's CLASS column but flagged by >= 1 engine); a compromised device additionally
holds 1-3 apps with CLASS = 1 (malware).
Device posture = exp(-max_vt / 8), in (0,1]. Only the per-app detection counts are real; the device composition and the
mapping to a score are modelling choices.   Usage: python traces/mh100k_posture.py path/to/mh_100k_labels.npy"""
import sys, json
import numpy as np
rng = np.random.default_rng(2027)
a = np.load(sys.argv[1], allow_pickle=True); vt = a[:, 5].astype(float); cls = a[:, 6].astype(int)
grey, mal = vt[(cls == 0) & (vt >= 1)], vt[cls == 1]      # the dataset's own CLASS label decides; no threshold of ours
def device(compromised):
    apps = [rng.choice(grey) if rng.random() < .01 else 0.0 for _ in range(25)]
    if compromised: apps += list(rng.choice(mal, rng.integers(1, 4)))
    return float(np.exp(-max(apps) / 8.0))
H = np.array([device(False) for _ in range(6000)]); C = np.array([device(True) for _ in range(6000)])
np.savez("traces/mh100k_pools.npz", normal=H, compromised=C)
rep = dict(apps=len(vt), share_clean=float((vt == 0).mean()), share_grey=float(((cls == 0) & (vt >= 1)).mean()), share_malware_class=float((cls == 1).mean()),
           normal_mean=float(H.mean()), normal_p10=float(np.quantile(H, .1)), compromised_mean=float(C.mean()), compromised_p90=float(np.quantile(C, .9)),
           auc=float(np.mean([h > c for h in H[:500] for c in C[:500]])))
json.dump(rep, open("traces/mh100k_report.json", "w"), indent=1); print(rep)
