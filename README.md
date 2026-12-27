# EviLease: code for "Zero-Trust Architecture for Mobile Enterprise Ecosystems"

Simulation code for the paper by K. Popat. All results are simulation results; no real device data are used.

## Contents
- `evilease.py` reference implementation of EviLease
- `baselines.py` B1-B5 (B2-B5 are APPROXIMATIONS of published decision logic, see paper Table 6)
- `simulator.py` seeded event-level workload and attack generator (all parameters are assumptions)
- `run.py` full experiment suite (30 evaluation seeds 1000-1029, calibration seeds 2000-2009); writes `results/results.json`, `results/per_run.csv`
- `followup.py` exploratory follow-up on unseen seeds 3000-3029 (replication, fixed-lease control, simplified variant); writes `results/followup.json`
- `PREREGISTRATION_v2.md`, `tune.py`, `confirm.py` pre-registered v2 study: tuning on development seeds 4000-4007 (EviLease-2, B2, B3, equal budget), then ONE confirmatory run on seeds 5000-5029; writes `results/tuning.json`, `results/confirm.json`
- `traces/keyrecs_scores.py`, `traces/mh100k_posture.py` build behaviour and posture score pools from the public KeyRecs and MH-100K datasets (CC BY 4.0; download them from Zenodo / figshare); `PREREGISTRATION_v3_trace.md`; run `VARIANT=_trace EVILEASE_BEHAVIOUR_TRACE=traces/keyrecs_pools.npz EVILEASE_POSTURE_TRACE=traces/mh100k_pools.npz python tune.py && ... python confirm.py` for the trace-driven study
- `make_figures.py` rebuilds figures in `figures/` from the results file
- `smoke.py` quick check on development seed 7 (not used in reported results)
- `tests/` unit tests for the stated properties (`pytest`)
- `Reference_Verification_Checklist.md` status of every reference

## Reproduce
    pip install -r requirements.txt
    python run.py           # about 9 minutes on 2 CPUs
    python followup.py      # about 1 minute
    python tune.py          # about 7 minutes
    python confirm.py       # about 3 minutes
    python make_figures.py
    pytest

Environment used: Python 3.13, NumPy 2.5. Results are deterministic given the seeds.

## HMOG touch-behaviour study (Section 7.10)
`traces/hmog_scores.py` turns the HMOG zips (one per participant; obtain them from the HMOG authors) into score pools (`traces/hmog_pools.npz`, `traces/hmog_report.json`). Rerun the study with
`EVILEASE_BEHAVIOUR_TRACE=traces/hmog_pools.npz EVILEASE_POSTURE_TRACE=traces/mh100k_pools.npz VARIANT=_hmog python tune.py && ... python confirm.py` (pre-registration: PREREGISTRATION_v4_hmog.md; seeds 9000-9007 dev, 10000-10029 confirm). Raw HMOG data are not included.

## Real Wi-Fi network study (planned; pre-registration PREREGISTRATION_v5_network.md)
`traces/phonelab_scores.py` turns the CRAWDAD buffalo/phonelab-wifi logs (WifiConnectedState, WifiRSSIChange) into `phonelab_pools.npz` (network scores and online/offline spells).
Run: `EVILEASE_BEHAVIOUR_TRACE=traces/hmog_pools.npz EVILEASE_POSTURE_TRACE=traces/mh100k_pools.npz EVILEASE_NETWORK_TRACE=traces/phonelab_pools.npz VARIANT=_net python tune.py && ... python confirm.py` (seeds 11000-11007 dev, 12000-12029 confirm).

Result of the Wi-Fi study (Section 7.11, `results/confirm_net.json`, `tuning_net.json`): EviLease-2 F1 0.781 vs tuned B2 0.788 (significantly higher for B2) and B3 0.781 (tie), with 30%/36% fewer messages; pre-registered clear win not met. Logs: `results/tune_net.log`, `confirm_net.log`.

## Parameter sensitivity (Section 7.12)
`python sensitivity.py` (seeds 13000-13029; one-at-a-time weight x0.7/x1.3 and half-life x0.5/x2, each recalibrated to 5% FPR) -> `results/sensitivity.json`, log `results/sensitivity.log`.

## Planned: correlated readings and noisier network score (PREREGISTRATION_v6_replay.md)
`traces/phonelab_scores_v2.py` writes order-preserving pools (`phonelab_pools_v2.npz`). Study A: `EVILEASE_REPLAY=1 VARIANT=_replay` with the three trace pools; study B: additionally `EVILEASE_NETWORK_SCORE=rssi VARIANT=_replayrssi` (tune.py, then confirm.py).

Results (Sections 7.13/7.14): `run_v6.sh` runs both pre-registered studies (A: replayed readings, `results/confirm_replay.json`; B: replayed readings + RSSI-only network score, `results/confirm_replayrssi.json`). EviLease-2 F1 0.737 (A) and 0.724 (B) vs tuned B2 0.772 and 0.761 (significantly higher) and B3 0.737 (tie) and 0.700 (EviLease-2 higher); 44% and 39% fewer messages than B2. Pre-registered clear win not met in either.

## Third version (EviLease-3), B6 baseline and signed-lease prototype
- `PREREGISTRATION_v7_el3.md` (with the B6 amendment), `tune_b6.py`, `run_v7.sh`; results in `results/confirm_v7{syn,rep,rssi}.json`, `results/tuning_v7*.json`.
- EviLease-3 adds adaptive forgetting (`forget_gain`, `recover_gain`); on 30 unseen seeds per study it did not beat EviLease-2 or the strongest baseline (B6, re-implemented from the TrustEdge-AI text). Reported as a trade-off in the paper (Section 7.15).
- Note: for `_v7rssi`, `confirm.py` was re-run by hand after fixing a parameter-loading bug (EviLease-3 candidate 0 has no weights field); tuning results unchanged.
- `lease_prototype.py` and `tests/test_lease_prototype.py`: Ed25519 signed-lease PDP/PEP prototype (host-side only); benchmark in `results/lease_prototype_bench.json`.

## Licence and data
Code: MIT (see LICENSE). `traces/*.npz` hold derived score pools from public datasets (HMOG, KeyRecs, MH-100K, PhoneLab Wi-Fi); the raw data are not redistributed and remain under their original licences and terms.

## Bearer-token comparison (Section 7.17)
`token_baseline.py` (seeds 24000-24029), `PREREGISTRATION_v8_token.md`, `results/token_baseline.json`. `evilease.py` gained `lease_recheck` (False = bearer-token semantics).
Second device: OPPO A78 5G (Android 15) results are in `pilot/results/pilot_results.json` under `device2_oppo`. Attestation tools: `pilot/server/check_root.py`, `compare_root.py`. Screen-off runs (Samsung, office Wi-Fi, one run per mode): `pilot/results/screenoff_A_lease.json` (lease, 198,000 uAh) and `screenoff_B_server.json` (server, 184,500 uAh), also merged into `pilot_results.json` as `battery_screenoff_*`. The lease run used about 7% MORE charge than the server run; with one run each this is not a reliable difference, and the pilot supports no energy claim. Steps: `pilot/STEPS_screen_off.md`. The device id shown by the server changes at every Connect because the app makes a fresh attested key each time.


## v9 short-token study
`token_short.py` (pre-registration `PREREGISTRATION_v9_short_tokens.md`, seeds 25000-25029) compares bearer tokens of 0.5, 2 and 5 min and a fixed 2-min lease with the margin-derived lease. Result in `results/token_short.json`: detection is the same within 0.008 at all lifetimes, the lease uses 10 to 35% fewer messages.

## v10 posture-trigger study
`posture_trigger.py` (pre-registration `PREREGISTRATION_v10_posture_trigger.md`, dev seeds 26000-26009, evaluation seeds 27000-27029) adds an event-triggered posture scan to the compromised-app scenario (`World.trigger_p`, `Config.trig_mass`). Result in `results/posture_trigger.json`: the compromised-app detection of EviLease-3 rises from 0.428 to 0.525 (B3: 0.753 to 0.794), the overall F1 gap to B3 stays at about 0.03. Setting trigger_p = 0 leaves all earlier worlds unchanged.

## Repeated screen-off energy runs (done, home Wi-Fi, two runs per mode)
Charge used in uAh: A lease (sign every decision) 63,000 and 166,500; B server 238,500 and 171,000; C lease signing only sensitive decisions 31,500 and 40,500. Run-to-run spread is large, no pairwise difference is significant with two runs per mode, and the cause of C's low use is untested (see paper Section 7.16). The earlier office pair (198,000 / 184,500) was affected by its network and is kept only as `battery_screenoff_office_trial` in `pilot/results/pilot_results.json`. Run files: `pilot/results/home_*_run*.json`; summary: `python pilot/analyze_energy.py "pilot/results/home_*_run*.json"`; steps: `pilot/STEPS_energy_repeats.md`. The app with mode 6c compiled and ran on a Samsung Galaxy A52s.
