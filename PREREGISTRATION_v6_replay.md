# Pre-registration of the correlated-readings and noisier-network studies (written 2026-12-16 BEFORE the order-preserving Wi-Fi pools exist and before any tuning or confirmatory run below)

Two stated limitations of the v5 study are addressed:
(1) readings of a session were drawn independently from the pools; (2) the network score separated familiar from unfamiliar access points almost by construction (probability 0.997).

Changes (simulator.py, env var EVILEASE_REPLAY=1):
 * REPLAY: inside one session, behaviour readings (HMOG pools, stored in user/session order), network readings and connectivity spells (new order-preserving
   phonelab_pools_v2.npz, first <=1000 readings and <=400 spells per device in time order) are consecutive entries of the pool starting at a random position,
   so the real autocorrelation of the traces is kept (readings that cross a user or device boundary inside a pool are an accepted imperfection).
 * Device posture is held constant within a session (one MH-100K draw per session and kind). This persistence is an ASSUMPTION, not derived from data.
 * Sessions, requests, step-up outcomes, attacks, latency and energy remain simulated.
Two studies, each with its own tuning and one confirmatory run:
 A (VARIANT=_replay, EVILEASE_REPLAY=1): full network score of v5 (0.5 RSSI + 0.5 familiarity); dev seeds 14000-14007, confirm 15000-15029.
 B (VARIANT=_replayrssi, EVILEASE_REPLAY=1 EVILEASE_NETWORK_SCORE=rssi): network score from signal strength only (familiar vs unfamiliar access points differ
   only through RSSI, so separation is expected to be weak); dev seeds 16000-16007, confirm 17000-17029.
Procedure identical to v4/v5: EviLease-2, B2, B3 get 40 random-search candidates (candidate 0 = default) on the development seeds (objective: F1 at calibrated 5% FPR);
calibration on seeds 2000-2009 with the pools active; ONE confirmatory run per study; no re-tuning afterwards.
"Clear win" (unchanged): F1 and DR of EviLease-2 not significantly lower than the best tuned baseline with at least one significantly higher (Holm, Wilcoxon, alpha 0.05)
AND fewer messages than every baseline. Otherwise partial win or loss.
Expectation recorded in advance: the trade-off of v3-v5 (tie or small loss in F1/DR, large saving in messages and friction). Replay may help or hurt either side; with
RSSI-only network scores every method may lose some detection in the credential-theft and spoofing scenarios. Reported either way, including if the message saving shrinks.
Also reported: the parameter-sensitivity study (sensitivity.py, seeds 13000-13029, synthetic inputs, one-at-a-time weight x0.7/x1.3 and half-life x0.5/x2 changes, recalibrated to 5% FPR).
