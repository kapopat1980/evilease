import time
from evilease import *; from baselines import *; from simulator import *
w=build(7,World())   # development seed, not used in reported results
for n,m in [("EL",EviLease()),("B1",StaticPolicy()),("B2",DualThresholdRisk()),("B3",WeightedScore()),("B4",SubjectiveLogic()),("B5",WindowReauth())]:
    t=time.time(); r=evaluate(m,w)
    print(n,{k:round(r[k],3) for k in ("DR","FPR","F1","msgs","stepup","DR_stolen","DR_app","DR_credential","DR_spoof","DR_insider")},r["n_dec"],round(time.time()-t,1))
