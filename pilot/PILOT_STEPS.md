# Real-device pilot: steps (Samsung Galaxy A52s)

Status: the server and its 7 tests ran here. The Android app was written but NOT compiled or run here (no Android SDK in my workspace), so expect to fix small build errors; send me the error text and I will correct it.

## One-time setup
1. Install Android Studio (current stable). On the phone: Settings > About phone > Software information > tap "Build number" 7 times; then Settings > Developer options > turn on USB debugging.
2. Laptop and phone on the same Wi-Fi. Find the laptop's IP address (Windows: `ipconfig`, IPv4 address, e.g. 192.168.1.23). Allow Python through the Windows firewall for private networks when asked.
3. Server: `pip install cryptography`, then `python server/pilot_server.py --port 8080` (leave it running). Optional self-check: `pip install pytest` and `python -m pytest server`.
4. Open the `android` folder in Android Studio (File > Open). Accept the Gradle/SDK download prompts. Plug the phone in, choose it in the device list, press Run.

## Runs (record the order and any problems)
1. Type `http://<laptop-ip>:8080` in the app. Tap 1 (connect). Expect "attestation level 1" (TEE); the A52s probably has no StrongBox, which is fine. It should say root pinned: true only if you passed a pin file; false is expected and is reported as a limitation.
2. Tap 2 (latency, 2-4 min). Keep the screen on.
3. Tap 3 (tamper/replay). Every line should say PASS.
4. Offline test: tap 4a; immediately turn on airplane mode (Wi-Fi off); tap 4b at about 10 s, 30 s, 55 s, 70 s. Expect ok, ok, ok, expired. Then turn Wi-Fi back on. Also, as a manual clock test: after 4a, change the phone date forward by a day (Settings > Date and time, automatic off), tap 4b within 60 s (still "ok"), restore the date.
5. Battery: unplug, set fixed brightness (about 50%), charge to the same level before each run (a difference of 1-2 percentage points is fine), Wi-Fi on, Bluetooth off, minutes = 60. Tap 5a, wait one hour. Recharge, repeat with 5b. If 60 minutes is too long, 30 minutes is acceptable (state it).
6. Tap "Copy results JSON" (or Share) and send it to me as a text/JSON file.

## What the numbers will and will not show
They show hardware-key, verification and signalling costs and the enforcement behaviour on one phone model. They do not show detection accuracy, and with one device and one Android version the paper will say that.

## Option B: no Android Studio (build the APK on GitHub)
1. On GitHub create a new repository (for example `evilease-pilot-app`, private is fine).
2. Upload the CONTENTS of the `android` folder to its root, including the hidden `.github` folder (drag the folders into the web upload page; if `.github` is skipped, use Add file > Create new file, name it `.github/workflows/build-apk.yml` and paste the file's text).
3. Open the Actions tab and wait for `build-apk` to finish (about 5-10 minutes). If it fails, open the failed step and send me the error text.
4. Download the artifact `evilease-pilot-debug-apk` (a zip containing app-debug.apk) and copy the APK to the phone.
5. On the phone open the APK and allow "install unknown apps" for that file manager or browser. If Samsung Auto Blocker or Play Protect warns, choose Install anyway (it is your own debug build).
6. The server still runs on your laptop (Python 3 plus `pip install cryptography`); nothing else is needed. Continue with "Runs" above.
