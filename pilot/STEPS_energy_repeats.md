# Repeated screen-off energy runs (new mode C and repeats of A and B)

Why. The first pair of screen-off runs (A lease, B server) gave 198,000 and 184,500 µAh, one run each. We do not know the run-to-run spread, and the lease run signs with the hardware key at every decision. Mode C signs only for the 30% of decisions that are sensitive (levels 3 and 4 in the simulator's mix), which is what a real client would do. This plan repeats all three modes so a spread can be estimated.

## 1. Update the app (once, about 10 minutes)
In your repository `evilease-pilot-app`, open `app/src/main/java/edu/marwadi/evilease/MainActivity.kt`, click the pencil, select all, paste the new `MainActivity.kt`, and Commit. Wait for a green tick in Actions. If it fails, send me the Error summary text. Download the new APK and install it over the old app.

## 2. Same conditions as before (all runs)
Office Wi-Fi, same spot, phone unplugged, Do not disturb on, Bluetooth and hotspot off, laptop awake with the server running (check the laptop address with `ipconfig` each time), Minutes = 60, charge to 70-80% before each run, screen off by the power button when the log shows "battery run ... start", then do not touch the phone. Tap "1. Connect" first if the app was closed. Do not charge or use the phone during a run.

## 3. Order of runs (fixed in advance, mixed so that the time of day does not favour one mode)
Full plan, 7 runs (3 of each mode in total, counting your two earlier runs):
1. 6c (C)
2. 6b (B)
3. 6a (A)
4. 6c (C)
5. 6a (A)
6. 6b (B)
7. 6c (C)
Minimum plan, 4 runs (2 of each mode): run 1, 2, 3 and 4 only. With 2 runs per mode the spread is only roughly known; with 3 it is a little better. Either way, the result may be "cannot tell".

## 4. After each run
Tap "Copy results JSON" and send it to me together with the time you started and anything unusual (a call, a notification sound, a different spot). Save nothing else. A run in which you touched the phone is not used.
