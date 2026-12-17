# Pre-registration of the trace-driven study (written 2026-12-13 before the tuning and confirmatory runs below)

Change from the v2 study: behaviour scores come from REAL keystroke data (KeyRecs, CC BY 4.0; per-user logistic models trained on session 1, scored on session 2; pooled AUC 0.90) and posture scores come from REAL VirusTotal detection counts of MH-100K apps (CC BY 4.0; device = 25 apps, compromised device adds 1-3 apps with CLASS=1). Network scores are STILL synthetic (no network trace was available). Sessions, connectivity, requests, step-up outcomes, latency and energy remain simulated.

Procedure identical to the v2 pre-registration: EviLease-2, B2 and B3 each get 40 random-search candidates (candidate 0 = default) on development seeds 7000-7007 (objective: F1 at calibrated 5% FPR); all methods calibrated on seeds 2000-2009 (with the trace pools active); ONE confirmatory run on seeds 8000-8029; no re-tuning afterwards.

"Clear win" (unchanged): at FPR ~5%, EviLease-2 has F1 and DR not significantly lower than the best tuned baseline with at least one significantly higher (Holm-corrected Wilcoxon, alpha 0.05), AND fewer messages per decision than every baseline. Otherwise it is reported as a partial win or loss.
The pilot on seeds 6000-6007 (not reused here) showed EviLease-2 about 1-2 F1 points below B2/B3, so a loss is the expected outcome; it will be reported either way.
