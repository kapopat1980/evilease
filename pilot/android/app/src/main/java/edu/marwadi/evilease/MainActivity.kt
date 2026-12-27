package edu.marwadi.evilease

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.os.BatteryManager
import android.os.Build
import android.os.Bundle
import android.os.SystemClock
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyInfo
import android.security.keystore.KeyProperties
import android.util.Base64
import android.view.WindowManager
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.security.KeyFactory
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.PrivateKey
import java.security.PublicKey
import java.security.Signature
import java.security.spec.ECGenParameterSpec
import java.security.spec.X509EncodedKeySpec
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * Pilot app for the EviLease signed-lease protocol. It measures what the simulator cannot:
 * hardware-backed key generation with attestation, local lease verification, proof-of-possession signing,
 * offline expiry on the monotonic clock, tamper/replay rejection, and battery use with and without leases.
 * It is a measurement tool, not a product: HTTP on a LAN, trust-on-first-use pinning of the server key.
 */
class MainActivity : Activity() {
    private val alias = "evilease_pilot_key"
    private lateinit var urlBox: EditText
    private lateinit var minutesBox: EditText
    private lateinit var logView: TextView
    private val results = JSONObject()

    @Volatile private var busy = false
    private var srvKey: PublicKey? = null
    private var privKey: PrivateKey? = null
    private var leaseRaw: ByteArray? = null
    private var leaseSig: ByteArray? = null
    private var leaseRecv = 0L
    private var devId = ""
    private val offline = JSONArray()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(24, 24, 24, 24) }
        urlBox = EditText(this).apply { hint = "Server URL"; setText(getSharedPreferences("p", MODE_PRIVATE).getString("url", "http://192.168.1.10:8080")) }
        minutesBox = EditText(this).apply { hint = "Battery run minutes"; setText("60") }
        logView = TextView(this).apply { textSize = 12f; setTextIsSelectable(true) }
        col.addView(TextView(this).apply { text = "EviLease pilot (Samsung/Android, hardware key + attestation)"; textSize = 16f })
        col.addView(urlBox)
        fun btn(label: String, f: () -> Unit) = col.addView(Button(this).apply { text = label; setOnClickListener { f() } })
        btn("1. Connect and pin server key") { task("connect") { connect() } }
        btn("2. Run latency benchmark (about 2-4 min)") { task("latency") { latency() } }
        btn("3. Tamper and replay tests") { task("tamper") { tamper() } }
        btn("4a. Offline test: get a 60 s lease (level 4)") { task("offline-get") { offlineGet() } }
        btn("4b. Offline test: check lease now") { task("offline-check") { offlineCheck() } }
        col.addView(minutesBox)
        btn("5a. Battery run A: lease, local decisions") { task("battery-A") { battery("A_lease") } }
        btn("5b. Battery run B: server on every decision") { task("battery-B") { battery("B_server") } }
        btn("6a. Screen-off run A: lease, local decisions") { screenOffStart("A_lease_screenoff") }
        btn("6b. Screen-off run B: server on every decision") { screenOffStart("B_server_screenoff") }
        btn("6c. Screen-off run C: lease, sign only sensitive requests (30%)") { screenOffStart("C_lease_light_screenoff") }
        btn("Forget pinned server key") { getSharedPreferences("p", MODE_PRIVATE).edit().remove("srvpub").apply(); srvKey = null; log("pinned key cleared") }
        btn("Copy results JSON") { copyResults() }
        btn("Share results JSON") { shareResults() }
        col.addView(logView)
        setContentView(ScrollView(this).apply { addView(col) })
    }

    // ---------- plumbing ----------
    private fun log(s: String) = runOnUiThread { logView.append(s + "\n") }
    private fun base() = urlBox.text.toString().trim().trimEnd('/')
    private fun b64(b: ByteArray) = Base64.encodeToString(b, Base64.NO_WRAP)
    private fun unb(s: String) = Base64.decode(s, Base64.DEFAULT)
    private fun task(name: String, f: () -> Unit) {
        if (busy) { log("busy, wait for the running task"); return }
        busy = true
        getSharedPreferences("p", MODE_PRIVATE).edit().putString("url", base()).apply()
        Thread {
            try { log("--- $name start"); f(); log("--- $name done") }
            catch (e: Exception) { log("ERROR in $name: ${e.javaClass.simpleName}: ${e.message}") }
            finally { busy = false }
        }.start()
    }
    private fun http(path: String, body: JSONObject? = null): Pair<JSONObject, Long> {
        val t0 = System.nanoTime()
        val c = URL(base() + path).openConnection() as HttpURLConnection
        c.connectTimeout = 5000; c.readTimeout = 10000
        if (body != null) {
            c.requestMethod = "POST"; c.doOutput = true
            c.setRequestProperty("Content-Type", "application/json")
            c.outputStream.use { it.write(body.toString().toByteArray()) }
        }
        val stream = if (c.responseCode < 400) c.inputStream else c.errorStream
        val txt = stream.bufferedReader().use { it.readText() }
        c.disconnect()
        return Pair(JSONObject(txt), System.nanoTime() - t0)
    }
    private fun stats(xs: List<Double>): JSONObject {
        val s = xs.sorted()
        fun q(p: Double) = s[minOf(s.size - 1, (p * s.size).toInt())]
        return JSONObject().put("n", s.size).put("median_ms", q(0.5)).put("p95_ms", q(0.95)).put("mean_ms", s.average())
    }
    private fun ms(ns: Long) = ns / 1e6

    // ---------- crypto ----------
    private fun loadServerKey(): PublicKey {
        srvKey?.let { return it }
        val sp = getSharedPreferences("p", MODE_PRIVATE)
        val s: String = sp.getString("srvpub", null)
            ?: http("/pubkey").first.getString("pub").also { sp.edit().putString("srvpub", it).apply() }
        val k = KeyFactory.getInstance("EC").generatePublic(X509EncodedKeySpec(unb(s)))
        srvKey = k; return k
    }
    private fun hasStrongBox() = packageManager.hasSystemFeature("android.hardware.strongbox_keystore")
    private fun genKey(challenge: ByteArray, strongBox: Boolean) {
        val ks = KeyStore.getInstance("AndroidKeyStore"); ks.load(null)
        if (ks.containsAlias(alias)) ks.deleteEntry(alias)
        val b = KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_SIGN)
            .setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1"))
            .setDigests(KeyProperties.DIGEST_SHA256)
            .setAttestationChallenge(challenge)
        if (strongBox && Build.VERSION.SDK_INT >= 28) b.setIsStrongBoxBacked(true)
        val kpg = KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, "AndroidKeyStore")
        kpg.initialize(b.build()); kpg.generateKeyPair()
        privKey = ks.getKey(alias, null) as PrivateKey
    }
    private fun pop(data: ByteArray): ByteArray {
        val s = Signature.getInstance("SHA256withECDSA"); s.initSign(privKey!!); s.update(data); return s.sign()
    }
    private fun install(r: JSONObject) {
        leaseRaw = unb(r.getString("lease")); leaseSig = unb(r.getString("sig")); leaseRecv = SystemClock.elapsedRealtime()
        devId = JSONObject(String(leaseRaw!!)).getString("dev")
    }
    /** Local policy enforcement: signature, then expiry on the monotonic clock (immune to wall-clock changes; invalid after reboot). */
    private fun checkLocal(raw: ByteArray?, sig: ByteArray?, recv: Long): String {
        if (raw == null || sig == null) return "no lease"
        val v = Signature.getInstance("SHA256withECDSA"); v.initVerify(loadServerKey()); v.update(raw)
        if (!v.verify(sig)) return "bad signature"
        val age = SystemClock.elapsedRealtime() - recv
        if (age < 0) return "device rebooted"
        if (age > JSONObject(String(raw)).getLong("ttl") * 1000) return "expired"
        return "ok"
    }
    private fun enrol(level: Int): Triple<JSONObject, Double, Double> {
        val ch = http("/challenge").first.getString("challenge")
        val t0 = System.nanoTime()
        var sb = hasStrongBox()
        try { genKey(unb(ch), sb) } catch (e: Exception) { if (sb) { sb = false; genKey(unb(ch), false) } else throw e }
        val kg = System.nanoTime() - t0
        val ks = KeyStore.getInstance("AndroidKeyStore"); ks.load(null)
        val arr = JSONArray(); for (c in ks.getCertificateChain(alias)) arr.put(b64(c.encoded))
        val (r, _) = http("/lease", JSONObject().put("challenge", ch).put("chain", arr).put("level", level))
        if (r.has("lease")) install(r)
        return Triple(r, ms(kg), ms(System.nanoTime() - t0))
    }
    private fun renew(level: Int): JSONObject {
        val ch = http("/challenge").first.getString("challenge")
        val sg = pop(unb(ch) + level.toString().toByteArray())
        val r = http("/renew", JSONObject().put("dev", devId).put("challenge", ch).put("level", level).put("sig", b64(sg))).first
        if (r.has("lease")) install(r)
        return r
    }
    private fun useServer(nonce: String): JSONObject {
        val raw = leaseRaw!!
        return http("/use", JSONObject().put("lease", b64(raw)).put("lease_sig", b64(leaseSig!!)).put("nonce", nonce).put("sig", b64(pop(raw + nonce.toByteArray())))).first
    }

    // ---------- tasks ----------
    private fun connect() {
        loadServerKey(); log("server key pinned. Enrolling once...")
        val (r, kg, tot) = enrol(3)
        log("enrol: ${if (r.has("lease")) "ok" else r.toString()} keygen ${"%.0f".format(kg)} ms, total ${"%.0f".format(tot)} ms")
        log("attestation level ${r.optInt("attestation_level", -1)} (0 software, 1 TEE, 2 StrongBox); root pinned: ${r.optBoolean("root_pinned")}")
    }
    @Suppress("DEPRECATION")
    private fun deviceInfo(): JSONObject {
        val o = JSONObject().put("model", Build.MODEL).put("manufacturer", Build.MANUFACTURER).put("android", Build.VERSION.RELEASE)
            .put("sdk", Build.VERSION.SDK_INT).put("security_patch", Build.VERSION.SECURITY_PATCH).put("strongbox_feature", hasStrongBox())
        try {
            val k = KeyFactory.getInstance(privKey!!.algorithm, "AndroidKeyStore").getKeySpec(privKey!!, KeyInfo::class.java) as KeyInfo
            o.put("key_inside_secure_hardware", k.isInsideSecureHardware)
            if (Build.VERSION.SDK_INT >= 31) o.put("key_security_level", k.securityLevel)
        } catch (e: Exception) { o.put("keyinfo_error", e.message) }
        return o
    }
    private fun latency() {
        val out = JSONObject()
        val kg = ArrayList<Double>(); val tot = ArrayList<Double>(); var first: JSONObject? = null
        for (i in 0 until 20) { val (r, k, t) = enrol(3); if (first == null) first = r; kg.add(k); tot.add(t); if (i % 5 == 4) log("enrol ${i + 1}/20") }
        out.put("enrol_keygen_with_attestation", stats(kg)).put("enrol_total_incl_server", stats(tot))
        out.put("attestation_level", first!!.optInt("attestation_level", -1)).put("keymaster_level", first.optInt("keymaster_level", -1))
        out.put("root_sha256", first.optString("root_sha256")).put("root_pinned", first.optBoolean("root_pinned"))
        out.put("device", deviceInfo())
        val raw = leaseRaw!!; val sig = leaseSig!!; val recv = leaseRecv
        val lc = ArrayList<Double>(); var res = ""
        for (i in 0 until 2000) { val t0 = System.nanoTime(); res = checkLocal(raw, sig, recv); lc.add(ms(System.nanoTime() - t0)) }
        out.put("local_lease_check", stats(lc)).put("local_check_result", res); log("local check median ${"%.3f".format(stats(lc).getDouble("median_ms"))} ms ($res)")
        val ps = ArrayList<Double>(); for (i in 0 until 300) { val t0 = System.nanoTime(); pop(raw + "n$i".toByteArray()); ps.add(ms(System.nanoTime() - t0)) }
        out.put("pop_sign_hw_key", stats(ps)); log("PoP sign median ${"%.2f".format(stats(ps).getDouble("median_ms"))} ms")
        val us = ArrayList<Double>(); val srv = ArrayList<Double>(); val tag = System.currentTimeMillis()
        for (i in 0 until 200) { val t0 = System.nanoTime(); val r = useServer("b$tag-$i"); us.add(ms(System.nanoTime() - t0)); srv.add(r.optDouble("srv_us", 0.0) / 1000.0) }
        out.put("server_use_roundtrip", stats(us)).put("server_use_processing", stats(srv))
        val rn = ArrayList<Double>(); for (i in 0 until 100) { val t0 = System.nanoTime(); renew(3); rn.add(ms(System.nanoTime() - t0)) }
        out.put("renew_roundtrip", stats(rn)).put("token_bytes", raw.size + sig.size)
        log("server /use round trip median ${"%.1f".format(stats(us).getDouble("median_ms"))} ms; renew ${"%.1f".format(stats(rn).getDouble("median_ms"))} ms")
        results.put("latency", out)
    }
    private fun flip(raw: ByteArray): ByteArray = String(raw).replace("\"lvl\":3", "\"lvl\":1").toByteArray()
    private fun tamper() {
        renew(3)
        val raw = leaseRaw!!; val sig = leaseSig!!; val t = JSONArray()
        fun rec(name: String, expected: String, got: String) { val ok = got == expected; t.put(JSONObject().put("test", name).put("expected", expected).put("got", got).put("pass", ok)); log("$name: $got (expected $expected) ${if (ok) "PASS" else "FAIL"}") }
        rec("local_check_valid_lease", "ok", checkLocal(raw, sig, leaseRecv))
        rec("local_check_modified_lease", "bad signature", checkLocal(flip(raw), sig, leaseRecv))
        val bad = http("/use", JSONObject().put("lease", b64(flip(raw))).put("lease_sig", b64(sig)).put("nonce", "tm1").put("sig", b64(pop(flip(raw) + "tm1".toByteArray())))).first
        rec("server_modified_lease", "false", bad.optBoolean("allow").toString())
        val nn = "rp${System.currentTimeMillis()}"
        rec("server_first_use", "true", useServer(nn).optBoolean("allow").toString())
        rec("server_replayed_nonce", "false", useServer(nn).optBoolean("allow").toString())
        val wrong = http("/use", JSONObject().put("lease", b64(raw)).put("lease_sig", b64(sig)).put("nonce", "tm2").put("sig", b64(ByteArray(70) { 1 }))).first
        rec("server_forged_pop_signature", "false", wrong.optBoolean("allow").toString())
        results.put("tamper_replay", t)
    }
    private fun offlineGet() {
        val r = renew(4); log("level-4 lease (60 s): ${if (r.has("lease")) "installed" else r.toString()}")
        log("Now switch on airplane mode (Wi-Fi off) and press 4b at about 10 s, 30 s, 55 s and 70 s.")
        offline.put(JSONObject().put("event", "lease_obtained").put("wall", wall()).put("elapsed_s", 0))
        results.put("offline", offline)
    }
    private fun offlineCheck() {
        val r = checkLocal(leaseRaw, leaseSig, leaseRecv); val age = (SystemClock.elapsedRealtime() - leaseRecv) / 1000.0
        log("age ${"%.1f".format(age)} s -> $r (wall clock ${wall()})")
        offline.put(JSONObject().put("event", "check").put("wall", wall()).put("age_s", age).put("result", r)); results.put("offline", offline)
    }
    private fun wall() = SimpleDateFormat("HH:mm:ss", Locale.US).format(Date())
    private var wake: android.os.PowerManager.WakeLock? = null
    private var wifi: android.net.wifi.WifiManager.WifiLock? = null
    private fun screenOffStart(mode: String) {
        if (Build.VERSION.SDK_INT >= 33) requestPermissions(arrayOf("android.permission.POST_NOTIFICATIONS"), 1)
        log("Screen-off run $mode: after the log says 'battery run ... start', press the POWER button to turn the screen off and leave the phone untouched.")
        task("battery-$mode") { battery(mode) }
    }
    private fun battery(mode: String) {
        val screenOff = mode.endsWith("_screenoff")
        if (screenOff) {
            startForegroundService(Intent(this, KeepAliveService::class.java))
            val pm = getSystemService(POWER_SERVICE) as android.os.PowerManager
            wake = pm.newWakeLock(android.os.PowerManager.PARTIAL_WAKE_LOCK, "evilease:run").also { it.acquire(4 * 60 * 60 * 1000L) }
            @Suppress("DEPRECATION")
            wifi = (applicationContext.getSystemService(WIFI_SERVICE) as android.net.wifi.WifiManager).createWifiLock(android.net.wifi.WifiManager.WIFI_MODE_FULL_HIGH_PERF, "evilease:wifi").also { it.acquire() }
        }
        try { batteryRun(mode, screenOff) } finally {
            if (screenOff) { wake?.release(); wifi?.release(); stopService(Intent(this, KeepAliveService::class.java)) }
        }
    }
    private fun batteryRun(mode: String, screenOff: Boolean) {
        val minutes = minutesBox.text.toString().toIntOrNull() ?: 60
        val bm = getSystemService(BATTERY_SERVICE) as BatteryManager
        if (!screenOff) runOnUiThread { window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) }
        renew(3)
        val cc0 = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CHARGE_COUNTER); val p0 = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
        val end = SystemClock.elapsedRealtime() + minutes * 60_000L
        var decisions = 0; var msgs = 0; var allow = 0; var i = 0; var signs = 0
        val wallStart = wall()
        log("battery run $mode for $minutes min: keep the phone unplugged, same brightness, Wi-Fi on. Start ${p0}% / ${cc0} uAh")
        while (SystemClock.elapsedRealtime() < end) {
            val nn = "bat$mode${System.currentTimeMillis()}-${i++}"
            if (mode.startsWith("A_lease") || mode.startsWith("C_lease")) {
                var c = checkLocal(leaseRaw, leaseSig, leaseRecv)
                if (c != "ok") { renew(3); msgs += 2; c = checkLocal(leaseRaw, leaseSig, leaseRecv) }
                if (!mode.startsWith("C_") || decisions % 10 < 3) { pop(leaseRaw!! + nn.toByteArray()); signs++ }
                if (c == "ok") allow++
            } else {
                var r = useServer(nn); msgs += 1; signs++
                if (r.optString("reason") == "lease expired") { renew(3); msgs += 2; r = useServer(nn + "r"); msgs += 1; signs++ }
                if (r.optBoolean("allow")) allow++
            }
            decisions++
            Thread.sleep(2000)
        }
        val cc1 = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CHARGE_COUNTER); val p1 = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
        runOnUiThread { window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) }
        val o = JSONObject().put("minutes", minutes).put("decisions", decisions).put("server_messages", msgs).put("allowed", allow)
            .put("pct_start", p0).put("pct_end", p1).put("charge_uah_start", cc0).put("charge_uah_end", cc1).put("charge_used_uah", cc0 - cc1).put("decision_interval_s", 2).put("screen_off", screenOff)
            .put("wall_start", wallStart).put("pop_signatures", signs)
        results.put("battery_$mode", o); log(o.toString())
    }
    private fun copyResults() {
        results.put("device", deviceInfo())
        (getSystemService(CLIPBOARD_SERVICE) as ClipboardManager).setPrimaryClip(ClipData.newPlainText("pilot", results.toString(2))); log("results copied (${results.toString().length} chars)")
    }
    private fun shareResults() {
        results.put("device", deviceInfo())
        startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).apply { type = "text/plain"; putExtra(Intent.EXTRA_TEXT, results.toString(2)) }, "Share pilot results"))
    }
}
