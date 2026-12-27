# Pre-registration v8: bearer-token baseline (written 2026-12-23, before any run)
Question: how much of EviLease's lease benefit comes from (a) deriving the lease from the trust margin and (b) re-checking trust locally on every use?
Comparison on the SAME trust model (the default EviLease of the main experiments, no tuning, default simulator scores), differing only in the token/lease layer:
 - EviLease lease: margin-derived length, local re-check on every use (the paper's design);
 - Bearer token, fixed 5 min and fixed 15 min: honoured until expiry without re-evaluation (common practice for short-lived access tokens with refresh).
Each variant's offset is calibrated to 5% FPR by bisection on seeds 2000-2009; evaluation on NEW seeds 24000-24029 (never used). Metrics: DR, FPR, F1, msgs, exposure (as in the main experiments), paired Wilcoxon, Holm.
Expectation (stated in advance): bearer tokens save messages but lose detection for attacks that begin inside a token's lifetime; the size of the loss is not known. No parameter is tuned after seeing the results.
