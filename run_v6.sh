#!/bin/sh
cd "$(dirname "$0")"
export EVILEASE_BEHAVIOUR_TRACE=traces/hmog_pools.npz EVILEASE_POSTURE_TRACE=traces/mh100k_pools.npz EVILEASE_NETWORK_TRACE=traces/phonelab_pools_v2.npz EVILEASE_REPLAY=1
VARIANT=_replay python3 tune.py > results/tune_replay.log 2>&1 && VARIANT=_replay python3 confirm.py > results/confirm_replay.log 2>&1
EVILEASE_NETWORK_SCORE=rssi VARIANT=_replayrssi python3 tune.py > results/tune_replayrssi.log 2>&1 && EVILEASE_NETWORK_SCORE=rssi VARIANT=_replayrssi python3 confirm.py > results/confirm_replayrssi.log 2>&1
