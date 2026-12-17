"""Turn the KeyRecs fixed-text keystroke data (CC BY 4.0, Dias et al. 2023, doi:10.5281/zenodo.7886743) into
behaviour-classifier SCORES for the simulator.

Protocol (no leakage between training and test):
  * one logistic-regression model per account u, trained on SESSION 1 only: genuine = u's repetitions,
    negatives = repetitions of 30 other users (set N_u);
  * test on SESSION 2: genuine scores = u's session-2 repetitions; impostor scores = session-2 repetitions of
    users that are NOT in N_u and not u (so negatives seen in training are never reused as impostors).
Score = predicted probability of 'genuine' in [0,1].  Output: traces/keyrecs_pools.npz and traces/keyrecs_report.json
Usage: python traces/keyrecs_scores.py path/to/fixed-text.csv
"""
import sys, json
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, roc_curve

rng = np.random.default_rng(2026)
df = pd.read_csv(sys.argv[1])
feat = [c for c in df.columns if c not in ("participant", "session", "repetition", "total time")]
X = df[feat].to_numpy(float); X = np.sign(X) * np.log1p(np.abs(X))          # tame pauses of up to minutes
df = df.assign(_i=np.arange(len(df)))
users = sorted(df.participant.unique())
s1 = {u: df[(df.participant == u) & (df.session == 1)]._i.to_numpy() for u in users}
s2 = {u: df[(df.participant == u) & (df.session == 2)]._i.to_numpy() for u in users}
G, I, aucs, eers, per_user = [], [], [], [], {}
for u in users:
    if len(s1[u]) < 20 or len(s2[u]) < 20: continue
    others = [v for v in users if v != u and len(s1[v]) and len(s2[v])]
    neg = list(rng.choice(others, 30, replace=False)); test_imp = [v for v in others if v not in neg]
    tr = np.concatenate([s1[u]] + [s1[v] for v in neg]); y = np.r_[np.ones(len(s1[u])), np.zeros(len(tr) - len(s1[u]))]
    sc = StandardScaler().fit(X[tr]); m = LogisticRegression(C=0.3, class_weight="balanced", max_iter=2000).fit(sc.transform(X[tr]), y)
    g = m.predict_proba(sc.transform(X[s2[u]]))[:, 1]
    ti = np.concatenate([s2[v] for v in test_imp]); i = m.predict_proba(sc.transform(X[ti]))[:, 1]
    lab = np.r_[np.ones(len(g)), np.zeros(len(i))]; scr = np.r_[g, i]
    a = roc_auc_score(lab, scr); fpr, tpr, _ = roc_curve(lab, scr); eer = float(fpr[np.argmin(np.abs(fpr - (1 - tpr)))])
    aucs.append(a); eers.append(eer); G.append(g); I.append(rng.choice(i, min(len(i), 200), replace=False))
    per_user[u] = round(float(a), 3)
G, I = np.concatenate(G), np.concatenate(I)
odd = G[G <= np.quantile(G, 1 / 3)]
np.savez("traces/keyrecs_pools.npz", own=G, other=I, odd=odd)
rep = dict(users=len(aucs), n_features=len(feat), mean_auc=float(np.mean(aucs)), median_auc=float(np.median(aucs)),
           min_auc=float(np.min(aucs)), mean_eer=float(np.mean(eers)), pooled_auc=float(roc_auc_score(np.r_[np.ones(len(G)), np.zeros(len(I))], np.r_[G, I])),
           own_mean=float(G.mean()), other_mean=float(I.mean()), n_own=int(len(G)), n_other=int(len(I)))
json.dump(rep, open("traces/keyrecs_report.json", "w"), indent=1); print(rep)
