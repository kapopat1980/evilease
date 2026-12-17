# Pre-registration of the HMOG touch-behaviour study (written 2026-12-13 BEFORE any tuning or confirmatory run below)

Change from the v3 study: behaviour scores come from REAL SMARTPHONE touch + motion data (HMOG, Sitova et al., IEEE TIFS 2016; 99 participants,
24 sessions each). Unit = block of 5 consecutive swipes; per-user logistic regression trained on sessions 1-12 against 30 other users, scored on
sessions 13-24; impostor blocks come only from users not used as training negatives (traces/hmog_scores.py, run locally by the author; only the score
pools are kept). Pooled AUC 0.842, mean per-user EER 22.5%, minimum per-user AUC 0.526 (traces/hmog_report.json). Posture = MH-100K VirusTotal
pools exactly as in v3. Network scores, sessions, connectivity, requests, step-up outcomes, latency and energy are STILL simulated.

Procedure identical to v2/v3: EviLease-2, B2 and B3 each get 40 random-search candidates (candidate 0 = default) on development seeds 9000-9007
(objective: F1 at calibrated 5% FPR); all methods calibrated on seeds 2000-2009 with the HMOG and MH-100K pools active; ONE confirmatory run on
seeds 10000-10029; no re-tuning afterwards. Same search spaces and random-search seed as v3.

"Clear win" (unchanged): at FPR ~5%, EviLease-2 has F1 and DR not significantly lower than the best tuned baseline with at least one significantly
higher (Holm-corrected Wilcoxon, alpha 0.05), AND fewer messages per decision than every baseline. Otherwise it is a partial win or a loss.
Expectation recorded in advance: HMOG behaviour is a weaker signal than KeyRecs (AUC 0.84 vs 0.90), so detection differences between methods may
widen; the v3 result (a loss on F1/DR, a win on messages and friction) is the prior. It is reported either way.
