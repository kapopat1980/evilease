"""Builds all figures from results/results.json (no numbers typed by hand)."""
import json
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from evilease import EviLease, Config

R = json.load(open("results/results.json"))
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 200})
C = {"EviLease": "#1f4e79", "B1": "#8c8c8c", "B2": "#c0504d", "B3": "#e0a030", "B4": "#6a9f58", "B5": "#7b5ea7"}
NAME = {"EviLease": "EviLease", "B1": "B1 static", "B2": "B2 dual-threshold", "B3": "B3 weighted score",
        "B4": "B4 subjective logic", "B5": "B5 window re-auth"}

# Fig 1: worked trajectory produced by the reference implementation
m = EviLease(); ts = np.arange(0, 121, 1.0)
for t in range(0, 121, 5):
    m.observe("P", .93, t); m.observe("N", .8, t)
for t in range(0, 121):
    m.observe("B", .8 if t < 60 else .3, t)
    if t == 0: m.observe("A", 1.0, 0, 8.0)
    if t in (1, 2, 3):
        pass
# re-run with trace
m = EviLease(); tr = []; lease = []
m.observe("A", 1.0, 0, 8.0)
for t in ts:
    if t % 15 == 0: m.observe("P", .93, t)
    if t % 5 == 0: m.observe("N", .8, t)
    m.observe("B", .85 if t < 60 else .30, t)
    tr.append(m.trust(t))
    lease.append(m.lease_time(3, t))
fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.7))
ax[0].plot(ts, tr, color=C["EviLease"], lw=1.4, label="fused trust $T(t)$")
for l, th in enumerate(m.c.theta, 1): ax[0].axhline(th, color="#aaa", lw=.7, ls=":")
ax[0].axvline(60, color="#c0504d", lw=.8, ls="--"); ax[0].text(61, .93, "takeover", color="#c0504d", fontsize=7)
ax[0].set_xlabel("minutes"); ax[0].set_ylabel("trust"); ax[0].set_ylim(.45, 1.0); ax[0].legend(frameon=False, fontsize=7, loc="lower left")
ax[0].set_title("(a) trust under a mid-session takeover", fontsize=8)
# stale device: no new evidence at all after t=0
s = EviLease(); s.observe("A", 1, 0, 8.0)
for src, x in (("P", .93), ("N", .8), ("B", .85)):
    for k in range(6): s.observe(src, x, 0, 1.0)
tt = np.arange(0, 241, 1.0)
ax[1].plot(tt, [s.trust(t) for t in tt], color=C["EviLease"], lw=1.4)
for l, th in enumerate(s.c.theta, 1):
    ax[1].axhline(th, color="#aaa", lw=.7, ls=":"); ax[1].text(243, th, f"$\\theta_{l}$", fontsize=7, va="center")
ax[1].set_xlabel("minutes since last evidence"); ax[1].set_ylim(.45, 1.0); ax[1].set_xlim(0, 255)
ax[1].set_title("(b) disconnection: all evidence ageing", fontsize=8)
fig.tight_layout(); fig.savefig("figures/fig1_trajectory.png"); plt.close(fig)

# Fig 2: operating curves
fig, ax = plt.subplots(figsize=(3.6, 3.0))
for n in ("EviLease", "B2", "B3", "B4"):
    pts = sorted((f, d) for o, f, d in R["curve"][n])
    ax.plot([p[0] for p in pts], [p[1] for p in pts], "-o", ms=2.5, lw=1.1, color=C[n], label=NAME[n])
for n in ("B1", "B5"):
    d = R["default"][n]; ax.scatter(d["FPR"][0], d["DR"][0], marker="s", color=C[n], s=14, label=NAME[n] + " (fixed)", zorder=3)
ax.axvline(.05, color="#aaa", lw=.7, ls=":"); ax.set_xlim(0, .4); ax.set_ylim(0, 1)
ax.set_xlabel("false positive rate"); ax.set_ylabel("detection rate"); ax.legend(frameon=False, fontsize=6.5, loc="lower right")
fig.tight_layout(); fig.savefig("figures/fig2_operating_curves.png"); plt.close(fig)

# Fig 3: per-scenario detection at equal FPR
sc = ["stolen", "app", "credential", "spoof", "insider"]
lab = ["Stolen\ndevice", "Compromised\napp", "Credential\ntheft", "Network\nspoofing", "Insider\nmisuse"]
fig, ax = plt.subplots(figsize=(7.0, 2.7)); wd = .2
for i, n in enumerate(("EviLease", "B2", "B3", "B4")):
    mu = [R["equal_fpr"][n]["DR_" + s][0] for s in sc]; ci = [R["equal_fpr"][n]["DR_" + s][1] for s in sc]
    ax.bar(np.arange(5) + (i - 1.5) * wd, mu, wd, yerr=ci, color=C[n], label=NAME[n], capsize=1.5, error_kw={"lw": .6})
ax.set_xticks(range(5)); ax.set_xticklabels(lab); ax.set_ylabel("detection rate"); ax.set_ylim(0, 1.05)
ax.legend(frameon=False, ncol=4, fontsize=7, loc="upper center", bbox_to_anchor=(.5, 1.18))
fig.tight_layout(); fig.savefig("figures/fig3_scenarios.png"); plt.close(fig)

# Fig 4: overhead at equal FPR
fig, ax = plt.subplots(1, 4, figsize=(7.2, 2.3))
for a, (k, t) in zip(ax, (("msgs", "server messages\nper decision"), ("friction", "friction units per\n100 legit requests"),
                          ("energy", "energy per decision\n(model units, J)"), ("latency_ms", "decision latency\n(ms, modelled)"))):
    names = ["EviLease", "B2", "B3", "B4"]
    a.bar(range(4), [R["equal_fpr"][n][k][0] for n in names], yerr=[R["equal_fpr"][n][k][1] for n in names],
          color=[C[n] for n in names], capsize=1.5, error_kw={"lw": .6})
    a.set_xticks(range(4)); a.set_xticklabels(["EL", "B2", "B3", "B4"], fontsize=7); a.set_title(t, fontsize=7.5)
fig.tight_layout(); fig.savefig("figures/fig4_overhead.png"); plt.close(fig)

# Fig 5: ablation (equal FPR) change in F1 and messages
names = [n for n in R["ablation_equal"] if n != "EviLease"]
b = R["ablation_equal"]["EviLease"]
fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.6), sharey=True)
for a, k, t in zip(ax, ("F1", "msgs"), ("change in F1", "change in messages per decision")):
    d = [R["ablation_equal"][n][k][0] - b[k][0] for n in names]
    a.barh(range(len(names)), d, color=["#c0504d" if (x < 0) == (k == "F1") else "#6a9f58" for x in d])
    a.axvline(0, color="k", lw=.6); a.set_title(t + " when removed", fontsize=8); a.set_yticks(range(len(names))); a.set_yticklabels(names)
fig.tight_layout(); fig.savefig("figures/fig5_ablation.png"); plt.close(fig)

# Fig 6: sensitivity
S = R["sensitivity"]
fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.5))
ks = list(S["half_life"]); ax[0].plot([float(k) for k in ks], [S["half_life"][k]["DR"][0] for k in ks], "-o", ms=3, color=C["EviLease"], label="DR")
ax[0].plot([float(k) for k in ks], [S["half_life"][k]["FPR"][0] for k in ks], "-s", ms=3, color="#c0504d", label="FPR")
ax[0].set_xscale("log", base=2); ax[0].set_xlabel("half-life multiplier"); ax[0].legend(frameon=False, fontsize=7)
ks = list(S["kappa"]); ax[1].plot([float(k) for k in ks], [S["kappa"][k]["DR"][0] for k in ks], "-o", ms=3, color=C["EviLease"])
ax[1].plot([float(k) for k in ks], [S["kappa"][k]["FPR"][0] for k in ks], "-s", ms=3, color="#c0504d"); ax[1].set_xlabel("$\\kappa$ (negative-evidence persistence)")
ks = list(S["offline"]); xs = [float(k) for k in ks]
for n, ls in (("EviLease", "-"), ("B2", "--"), ("B3", ":")):
    ax[2].plot(xs, [S["offline"][k][n]["FPR"][0] for k in ks], ls, marker="s", ms=3, color=C[n], label=NAME[n])
ax[2].set_xscale("log", base=2); ax[2].set_xlabel("mean offline period (min)"); ax[2].set_ylabel("FPR"); ax[2].legend(frameon=False, fontsize=6.5)
fig.tight_layout(); fig.savefig("figures/fig6_sensitivity.png"); plt.close(fig)
print("figures ok")
