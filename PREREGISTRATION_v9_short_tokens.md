# Pre-registration v9: short-lifetime bearer tokens (written 2026-12-24, before the run)

Motivation. A 2026 access-control paper (Khashan et al., AHFE, DOI 10.54941/ahfe1007786) uses short-lived signed tokens verified locally at a gateway, with tested lifetimes of 30 s, 120 s and 300 s and no trust re-check at use. The v8 study (Section 7.17) tested bearer tokens of 5 and 15 min only. This study adds bearer lifetimes of 30 s and 120 s, so that the same three lifetimes are covered.

Design. Same simulator and trust model as v8 (token_baseline.py). Variants: EviLease margin-derived lease with re-check; bearer 0.5 min, 2 min and 5 min without re-check (lease_fixed, lease_recheck=False); fixed lease 2 min with re-check. Each variant is calibrated to 5% FPR on calibration seeds 2000-2009, then evaluated on NEW seeds 25000-25029 (not used before). Metrics DR, F1, msgs, exposure; paired Wilcoxon of each variant against EviLease, Holm-corrected over all comparisons.
Expectation, stated before the run: shorter bearer tokens will send more messages; their detection will rise towards the re-check design as the lifetime falls. We do not expect EviLease to dominate: if a 30 s bearer token matches EviLease in detection with similar messages, we report that.
The Kostiuk et al. TTL formula has unspecified coefficients (k1-k3, TTL bounds), so it is not re-implemented.
