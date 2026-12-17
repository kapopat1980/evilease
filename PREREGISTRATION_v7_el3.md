# Pre-registration of the EviLease-3 / B6 studies (written 2026-12-16 BEFORE any tuning or confirmatory run of EviLease-3 or B6)

Motivation (honest provenance): in the v2-v6 studies EviLease-2 trailed the best tuned baselines by 0.5-3.7 F1 points, mostly through compromised-app detection (DR_app 0.24-0.38
against 0.38-0.49). Diagnosis (by reasoning about the estimator, then one sanity run on a development seed): the Beta-type estimate averages a source's whole retained history, so a
sudden drop of one source (posture after an app is compromised) is diluted by earlier good evidence, while the baselines see an exponentially smoothed latest reading.
EviLease-3 is therefore designed AFTER seeing the weakness; this is disclosed in the paper. Parameters are selected on development seeds only; the confirmatory seeds are untouched.

EviLease-3 = EviLease-2 plus ADAPTIVE FORGETTING (evilease.py, Config.forget_gain g, Config.recover_gain c): when a reading x of source i arrives and the aged source trust is tau,
u = tau - x; if u > 0 the positive mass is scaled r <- r*exp(-g*u); if u < 0 the negative mass is scaled s <- s*exp(-c*|u|). A surprising bad reading therefore makes old good evidence
count less, and a surprising good reading lets old bad evidence fade (controlled recovery). Search space: that of EviLease-2 plus g in [0,12], c in [0,6]. Candidate 0 is the simplified default (g=c=0).

New baseline B6 (baselines.py, TrustEdgeStyle): reliability-weighted risk, recursive trust state and hysteretic graduated policy after Ayari et al. (TrustEdge-AI, full text read).
Search space (40 candidates incl. default): eta in [0,0.9], rho in [0.5,0.97], kappa in [0.05,0.6], width in [0.05,0.3], h in [0,0.05], weights Dirichlet(1,1,1).
B2 and B3: as before (40 candidates each). EviLease-2 is re-tuned in every study with the same budget. All methods get the same number of candidates (40) and the same objective (F1 at calibrated 5% FPR).

Three studies, each with its own development seeds and ONE confirmatory run (calibration on seeds 2000-2009 with the study's pools active; no re-tuning afterwards):
 7a synthetic inputs (main-study simulator):                           VARIANT=_v7syn   dev 18000-18007, confirm 19000-19029
 7b trace pools, replayed readings, full Wi-Fi network score (as 7.13): VARIANT=_v7rep   dev 20000-20007, confirm 21000-21029
 7c trace pools, replayed readings, RSSI-only network score (as 7.14): VARIANT=_v7rssi  dev 22000-22007, confirm 23000-23029
"Clear win" (unchanged, now against the best tuned baseline among B2, B3, B6): EviLease-3 has F1 and DR not significantly lower than that baseline with at least one significantly higher
(Holm-corrected Wilcoxon, alpha 0.05) AND fewer messages than every baseline. Otherwise partial win or loss. EviLease-3 vs EviLease-2 is also reported (is the forgetting worth it?).
Expectation recorded in advance: forgetting should raise compromised-app detection; it may also raise false alarms, which calibration to 5% FPR absorbs, so the net F1 effect is uncertain.
It is reported either way. If EviLease-3 does not beat the best baseline, the paper states that.

## Amendment (2026-12-16, before any confirmatory v7 result was viewed)
The first B6 implementation applied the calibration offset with the wrong sign, so B6 could not reach the 5% FPR target on development seeds
(best dev F1 0.471, FPR 0.99). Fixed on development seeds only (18000-18007); B6 alone was re-tuned (40 candidates, own rng seed 778,
tune_b6.py) and merged into tuning_v7syn.json. A confirmatory run started with the defective B6 was killed and its output deleted unseen.
Dev result after the fix: B6 tuned F1 .824 (equal to B3 .824, above B2 .815, EL2 .796, EL3 .789). Other methods' tuning is unchanged.
For _v7rep and _v7rssi, B6 is tuned in the normal chain with the fixed code.
