# Pre-registration of the v2 study (written 2026-12-13 before any v2 tuning or confirmatory run)

Motivation: the v1 evaluation (results.json, followup.json) showed that EviLease detects 12-13 points less than B2/B3 at equal FPR. Known weaknesses: sluggish reaction to posture drops, the uncertainty prior, tiered thresholds.

Design of EviLease-2 (EL2): (a) surprise-weighted negative evidence: a reading x below the current source trust adds negative mass multiplied by 1 + gamma*(trust - x); (b) a single decision threshold (leases stay sensitivity-bounded by L_l); (c) weights, half-lives, kappa, prior weight W and gamma are chosen by random search.

Fairness: B2 (risk weights) and B3 (score weights) get the SAME random-search budget (40 candidates, candidate 0 = published/default setting) on the same development seeds. All methods are calibrated to FPR 5% on calibration seeds 2000-2009.

Seeds: development/tuning 4000-4007; calibration 2000-2009; confirmatory 5000-5029 (never used before this study). One confirmatory run, no re-tuning afterwards.

Objective during tuning: F1 at FPR 5% on the development seeds.

Definition of "clear win" (fixed in advance): on the confirmatory seeds at FPR ~5%, EL2 has (i) F1 and DR not significantly lower than the best tuned baseline, with at least one of them significantly higher (Holm-corrected Wilcoxon, alpha 0.05), AND (ii) fewer messages per decision than every baseline. Anything else is reported as a partial win or a loss.

Whatever the outcome is will be reported. This is still a simulation with assumptions chosen by us; tuning on a simulator built by the same author limits what a win would mean.
