#!/bin/sh
cd "$(dirname "$0")"
VARIANT=_v7syn python3 confirm.py > results/confirm_v7syn.log 2>&1
export EVILEASE_BEHAVIOUR_TRACE=traces/hmog_pools.npz EVILEASE_POSTURE_TRACE=traces/mh100k_pools.npz EVILEASE_NETWORK_TRACE=traces/phonelab_pools_v2.npz EVILEASE_REPLAY=1
VARIANT=_v7rep python3 tune.py > results/tune_v7rep.log 2>&1 && VARIANT=_v7rep python3 confirm.py > results/confirm_v7rep.log 2>&1
EVILEASE_NETWORK_SCORE=rssi VARIANT=_v7rssi python3 tune.py > results/tune_v7rssi.log 2>&1 && EVILEASE_NETWORK_SCORE=rssi VARIANT=_v7rssi python3 confirm.py > results/confirm_v7rssi.log 2>&1
