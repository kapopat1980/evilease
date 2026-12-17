# Steps: real network study (about 30-45 minutes of your time)

1. Make a free IEEE DataPort account (membership not needed) and open:  https://doi.org/10.15783/C7QS37   (CRAWDAD buffalo/phonelab-wifi, CC BY 4.0)
2. Download ONLY two files:  WifiConnectedState.tgz (20 MB)  and  WifiRSSIChange.tgz (103 MB).  Do NOT download WifiScanResult (3.3 GB).
3. Extract both into one folder, for example  D:\phonelab\  so that you get  D:\phonelab\WifiConnectedState\<device>\yyyy-mm-dd.json.gz  and  D:\phonelab\WifiRSSIChange\<device>\...
   (if extraction adds one extra level, e.g. D:\phonelab\WifiConnectedState\WifiConnectedState\..., move the inner folder up).
4. Open a terminal in the evilease\traces folder and run:   python phonelab_scores.py "D:\phonelab" --out out_phonelab
   (needs Python 3.9+ and numpy only; it takes a few minutes).
5. If it prints an error such as "pool ... has only N values", send me the error and the output of:  dir D:\phonelab\WifiConnectedState | more   and the first 3 lines of one .json.gz file (open with 7-Zip).
6. Upload to me the two files  out_phonelab\phonelab_pools.npz  and  out_phonelab\phonelab_report.json.
I then run the pre-registered study (PREREGISTRATION_v5_network.md) once and report the result whatever it is.
