# Pre-registration of the real-network study (written 2026-12-15 BEFORE the Wi-Fi pools exist and before any tuning or confirmatory run below)

Change from the v4 (HMOG) study: the NETWORK score and the ONLINE/OFFLINE spells come from real smartphone Wi-Fi logs (CRAWDAD buffalo/phonelab-wifi,
CC BY 4.0, 284 phones, Nov 2014 - Apr 2015) via traces/phonelab_scores.py, run locally by the author. Behaviour = HMOG pools, posture = MH-100K pools, exactly as in v4.
Still simulated: sessions, requests, step-up outcomes, attack placement, latency, energy.

Definitions fixed in advance (see the script header): connectivity = Wi-Fi associated (a proxy; offline spells are pessimistic when cellular data exists);
spells > 360 min are dropped; network score = 0.5*clip((RSSI+90)/50,0,1) + 0.5*min(1, days_seen/5); "normal" pool = access points seen on >= 3 earlier days;
"unfamiliar" pool = access points never seen before; the first 3 days of each device are skipped. Simulator mapping: legitimate sessions draw "normal" network scores;
sessions flagged odd_n (10%), credential theft and network spoofing (after takeover) draw "unfamiliar" scores; online/offline spell lengths are drawn from the empirical pools.
Simplification stated in advance: a rogue access point (spoofing) and an ordinary unfamiliar access point use the same score pool.

Procedure identical to v4: EviLease-2, B2, B3 each get 40 random-search candidates (candidate 0 = default) on development seeds 11000-11007 (objective: F1 at calibrated 5% FPR);
all methods calibrated on seeds 2000-2009 with the three trace pools active; ONE confirmatory run on seeds 12000-12029; no re-tuning afterwards.

"Clear win" (unchanged): at FPR ~5%, EviLease-2 has F1 and DR not significantly lower than the best tuned baseline with at least one significantly higher
(Holm-corrected Wilcoxon, alpha 0.05), AND fewer messages per decision than every baseline. Otherwise partial win or loss.
Expectation recorded in advance: a loss or tie on F1/DR and a win on messages and friction, as in v3 and v4. The study mainly tests whether the lease savings survive real connectivity
patterns. It is reported either way, including if real offline spells are so short or so long that the lease advantage shrinks.
