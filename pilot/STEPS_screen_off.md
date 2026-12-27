# Screen-off battery runs: steps

## 1. Update the app on GitHub (about 10 minutes, once)
In your repository evilease-pilot-app:
1. `app/src/main/AndroidManifest.xml`: open, click the pencil, select all, paste the new file's text, Commit.
2. `app/src/main/java/edu/marwadi/evilease/MainActivity.kt`: same (replace all).
3. New file: go to the folder `app/src/main/java/edu/marwadi/evilease/`, click Add file, Create new file, name it `KeepAliveService.kt`, paste the text of the new file, Commit.
4. Open the Actions tab and wait for a green tick (5-10 minutes). If it fails, copy the "Error summary" step text and send it to me (the code was not compiled here).
5. Download the new APK artifact and install it over the old app on the phone (your results from the old app are not needed any more).

## 2. Run at home (same home Wi-Fi for both runs)
Before each run: phone unplugged, Do not disturb on, brightness about 50% (irrelevant with the screen off, but keep it), Bluetooth off, hotspot off, airplane mode off, same Wi-Fi as the laptop, laptop awake with the server running. Start both runs at a similar battery level (about 5 percentage points apart is fine; the app records microamp-hours).
1. Tap "1. Connect". Allow notifications if asked (the app shows a small "run in progress" notification, which is needed to keep it alive).
2. Minutes box: 60.
3. Tap "6a. Screen-off run A". Wait for "battery run ... start" in the log (a few seconds), then press the POWER button to turn the screen off. Do not touch the phone for an hour.
4. After 60 minutes switch the screen on. The log shows "battery-A_lease_screenoff done" with the numbers. Tap "Copy results JSON" and send it to me. If the log shows an error or the number of decisions is far below 1,700, tell me.
5. Charge the phone, repeat with "6b. Screen-off run B" the same way (tap 1 first if the app was closed).

If Samsung or OPPO kills the app with the screen off, go to Settings > Apps > EviLease Pilot > Battery and choose Unrestricted, then repeat.
