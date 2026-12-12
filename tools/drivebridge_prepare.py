#!/usr/bin/env python3
"""Apply a minimal, isolated DriveBridge identity to the pinned receiver."""
import argparse
import re
from pathlib import Path
OLD_ID = "com.andrerinas.headunitrevived"
NEW_ID = "it.mdovideo.drivebridge"

def replace_one(text, pattern, replacement):
    result, count = re.subn(pattern, replacement, text, count=1, flags=re.M)
    if count != 1:
        raise ValueError(f"Expected setting not found: {pattern}")
    return result

def prepare(root):
    gradle = root / "app/build.gradle.kts"
    source = gradle.read_text(encoding="utf-8")
    source = replace_one(source, r'^([ \t]*applicationId\s*=\s*)"(?:com\.andrerinas\.headunitrevived|it\.mdovideo\.drivebridge)"', rf'\g<1>"{NEW_ID}"')
    source = replace_one(source, r'^([ \t]*minSdk\s*=\s*)\d+', r'\g<1>26')
    source = re.sub(r'^([ \t]*minSdk\s*=\s*)(?:16|21)\b', r'\g<1>26', source, flags=re.M)
    source = replace_one(source, r'^([ \t]*versionName\s*=\s*)"[^"\n]+"', r'\g<1>"0.16.8-alpha01"')
    source = replace_one(source, r'^([ \t]*versionCode\s*=\s*)\d+', r'\g<1>31')
    gradle.write_text(source, encoding="utf-8")
    for path in (root / "app/src/main/res").glob("values*/strings.xml"):
        original = path.read_text(encoding="utf-8")
        updated = re.sub(r'(<string\s+name="(?:title|app_name)"[^>]*>)[^<]*(</string>)', r'\g<1>DriveBridge\2', original)
        if updated != original:
            path.write_text(updated, encoding="utf-8")
    for path in (root / "app/src").rglob("*"):
        if path.is_file() and path.suffix in {".xml", ".kt", ".java"}:
            original = path.read_text(encoding="utf-8")
            updated = original.replace(OLD_ID + ".permission.", NEW_ID + ".permission.")
            if updated != original:
                path.write_text(updated, encoding="utf-8")
    add_diagnostics(root)
    add_ota(root)
    add_connection_profile(root)
    add_new_home(root)
    add_simple_settings(root)
    add_power_diagnostics(root)
    add_compatibility_guidance(root)
    add_listener_diagnostics(root)
    add_wireless_recovery(root)
    add_device_mode(root)
    polish_tablet_ui(root)
    add_video_telemetry(root)
    add_dedicated_startup(root)
    add_power_return_intro(root)
    improve_power_intro_trigger(root)
    add_delayed_power_wake(root)
    repair_api26_display_wake(root)
    add_timed_power_sequence(root)
    isolate_power_intro_wireless(root)
    hide_home_after_intro(root)
    from drivebridge_visual import apply_visual_handoff
    apply_visual_handoff(root)
    assert NEW_ID in gradle.read_text(encoding="utf-8")
    print("DriveBridge identity applied; original receiver protocol preserved.")

DIAGNOSTICS = r"""package com.andrerinas.openheadunit.connection

import android.Manifest
import android.bluetooth.BluetoothManager
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.pm.PackageManager
import android.location.LocationManager
import android.net.wifi.WifiManager
import android.os.Build
import android.os.SystemClock
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.core.content.ContextCompat
import com.andrerinas.openheadunit.utils.Settings
import java.util.ArrayDeque

/** Local, bounded diagnostic milestones; deliberately never stores SSIDs, MACs, or secrets. */
object DriveBridgeDiagnostics {
    private val events = ArrayDeque<String>()
    private val videoSamples = ArrayDeque<String>()

    @Synchronized
    fun recordVideo(sample: String) {
        if (videoSamples.size >= 12) videoSamples.removeFirst()
        videoSamples.addLast("+" + ((SystemClock.elapsedRealtime() - start) / 1000) + "s  " + sample)
    }

    @Synchronized
    private fun videoHistory(): String = videoSamples.joinToString("\n").ifEmpty { "No samples yet; run projection with moving content." }
    private val start = SystemClock.elapsedRealtime()

    @Synchronized
    fun record(event: String) {
        val elapsed = (SystemClock.elapsedRealtime() - start) / 1000
        if (events.size >= 100) events.removeFirst()
        events.addLast("+" + elapsed + "s  " + event)
    }

    @Synchronized
    private fun history(): String = events.joinToString("\n").ifEmpty { "—" }

    @Synchronized
    private fun clear() { events.clear(); videoSamples.clear() }

    private fun check(ctx: Context, permission: String): Boolean =
        ContextCompat.checkSelfPermission(ctx, permission) == PackageManager.PERMISSION_GRANTED

    private fun status(read: () -> Boolean?): String = try {
        when (read()) {
            true -> "OK"
            false -> "OFF / missing"
            null -> "Unknown"
        }
    } catch (_: Exception) { "Unavailable / permission" }

    private fun report(ctx: Context): String = buildString {
        val settings = Settings(ctx)
        appendLine("DriveBridge " + com.andrerinas.openheadunit.BuildConfig.VERSION_NAME + " — Wireless diagnostics")
        appendLine("Android " + Build.VERSION.RELEASE + " / API " + Build.VERSION.SDK_INT)
        appendLine("Supported ABIs: " + Build.SUPPORTED_ABIS.joinToString())
        appendLine("Process architecture: " + (if (android.os.Process.is64Bit()) "64-bit" else "32-bit"))
        appendLine("Process uptime: " + ((SystemClock.elapsedRealtime() - android.os.Process.getStartElapsedRealtime()) / 1000L) + "s")
        appendLine("Video settings: resolution ID " + settings.resolutionId + ", " + settings.fpsLimit + " fps")
        appendLine("VIDEO TELEMETRY (recent windows, not end-to-end latency)")
        appendLine(videoHistory())
        appendLine("Note: static content can legitimately produce fewer frames.")

        appendLine("Installed APK: " + (java.io.File(ctx.applicationInfo.sourceDir).length() / 1048576.0).let { String.format(java.util.Locale.US, "%.2f MiB", it) })
        val runtime = Runtime.getRuntime()
        appendLine("Java heap used: " + ((runtime.totalMemory() - runtime.freeMemory()) / 1048576L) + " MiB")
        appendLine("Java heap limit: " + (runtime.maxMemory() / 1048576L) + " MiB")
        val memory = android.os.Debug.MemoryInfo()
        android.os.Debug.getMemoryInfo(memory)
        appendLine("Process PSS: " + (memory.totalPss / 1024L) + " MiB")
        appendLine("Build: " + (if (com.andrerinas.openheadunit.BuildConfig.DEBUG) "debug" else "release"))

        appendLine("Car power mode: " + settings.externalPowerDisconnect)
        appendLine("Power delay: " + settings.externalPowerDisconnectDelaySeconds + "s")
        appendLine("Screen off enabled: " + settings.externalPowerScreenOff)
        appendLine("Screen lock grant: " + com.andrerinas.openheadunit.utils.ScreenPower.hasLockGrant(ctx))
        appendLine("Wi-Fi: " + status { (ctx.applicationContext.getSystemService(Context.WIFI_SERVICE) as? WifiManager)?.isWifiEnabled })
        appendLine("Wi-Fi Direct: " + status { ctx.packageManager.hasSystemFeature(PackageManager.FEATURE_WIFI_DIRECT) })
        appendLine("Bluetooth: " + status { (ctx.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager)?.adapter?.isEnabled })
        appendLine("Paired Bluetooth devices: " + try {
            (ctx.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager)?.adapter?.bondedDevices?.size?.toString() ?: "Unknown"
        } catch (_: Exception) { "Unavailable / permission" })
        appendLine("5 GHz support: " + (if (com.andrerinas.openheadunit.drivebridge.ConnectionProfile.wifiEnabled(ctx) == false)
            "Unknown (Wi-Fi disabled)" else status { (ctx.applicationContext.getSystemService(Context.WIFI_SERVICE) as? WifiManager)?.is5GHzBandSupported }))
        if (Build.VERSION.SDK_INT >= 31) {
            appendLine("Bluetooth connect permission: " + status { check(ctx, Manifest.permission.BLUETOOTH_CONNECT) })
            appendLine("Bluetooth scan permission: " + status { check(ctx, Manifest.permission.BLUETOOTH_SCAN) })
        }
        if (Build.VERSION.SDK_INT >= 33)
            appendLine("Nearby Wi-Fi permission: " + status { check(ctx, Manifest.permission.NEARBY_WIFI_DEVICES) })
        appendLine("Location permission: " + status { check(ctx, Manifest.permission.ACCESS_FINE_LOCATION) })
        appendLine("Location service: " + status {
            val lm = ctx.getSystemService(Context.LOCATION_SERVICE) as? LocationManager
            lm?.let { it.isProviderEnabled(LocationManager.GPS_PROVIDER) || it.isProviderEnabled(LocationManager.NETWORK_PROVIDER) }
        })
        appendLine("Enabled connections: " + settings.connectionModes)
        appendLine("Wireless mode: " + settings.wifiConnectionMode)
        appendLine("Native network: " + settings.nativeApStrategy)
        appendLine("Recommended native network: " + com.andrerinas.openheadunit.drivebridge.ConnectionProfile.recommended(ctx))
        appendLine("Wireless recovery enabled: " + com.andrerinas.openheadunit.drivebridge.ConnectionProfile.recoveryEnabled(ctx))
        val state = com.andrerinas.openheadunit.App.provide(ctx).commManager.connectionState.value
        appendLine("Connection state: " + when (state) {
            is CommManager.ConnectionState.Disconnected -> "DISCONNECTED (" + state.reason.name + ", ended by " + state.endedBy.name + ")"
            is CommManager.ConnectionState.Connecting -> "CONNECTING"
            is CommManager.ConnectionState.Connected -> "CONNECTED"
            is CommManager.ConnectionState.StartingTransport -> "STARTING_TRANSPORT"
            is CommManager.ConnectionState.HandshakeComplete -> "HANDSHAKE_COMPLETE"
            is CommManager.ConnectionState.TransportStarted -> "TRANSPORT_STARTED"
            else -> "OTHER"
        })
        appendLine("Last native projection transport: " + (com.andrerinas.openheadunit.drivebridge.ConnectionProfile.lastNative(ctx)?.name ?: "not recorded"))
        appendLine("Bluetooth driver selection: " + settings.nativeDriverSelectionMode)
        appendLine("Current stage: " + (ConnectionStageTracker.stage.value?.name ?: "IDLE"))
        appendLine("Network: " + (ConnectionStageTracker.network.value?.let { it.frequencyMhz.toString() + " MHz / " + it.note.name } ?: "not reported"))
        appendLine()
        appendLine("EVENTS (current app process)")
        append(history())
    }

    fun show(ctx: Context) {
        val pad = (20 * ctx.resources.displayMetrics.density).toInt()
        val content = TextView(ctx).apply {
            setPadding(pad, pad, pad, pad)
            textSize = 14f
            setTextIsSelectable(true)
            text = report(ctx)
        }
        val scroll = ScrollView(ctx).apply { addView(content) }
        val dialog = AlertDialog.Builder(ctx)
            .setTitle("DriveBridge · Diagnostica")
            .setView(scroll)
            .setPositiveButton("Copia rapporto", null)
            .setNeutralButton("Azzera", null)
            .setNegativeButton("Chiudi", null)
            .create()
        dialog.setOnShowListener {
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
                content.text = report(ctx)
                (ctx.getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager)
                    ?.setPrimaryClip(ClipData.newPlainText("DriveBridge diagnostics", content.text))
                Toast.makeText(ctx, "Rapporto copiato", Toast.LENGTH_SHORT).show()
            }
            dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener {
                clear()
                content.text = report(ctx)
            }
        }
        dialog.show()
    }
}
"""

def add_diagnostics(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    (base / "connection/DriveBridgeDiagnostics.kt").write_text(DIAGNOSTICS, encoding="utf-8")
    tracker = base / "connection/ConnectionStageTracker.kt"
    source = tracker.read_text(encoding="utf-8")
    hooks = {
        "fun report(candidate: ConnectionStage) {": 'DriveBridgeDiagnostics.record("Stage reported: " + candidate.name)',
        "fun beginAttempt(opening: ConnectionStage) {": 'DriveBridgeDiagnostics.record("Attempt: " + opening.name)',
        "fun networkAbandoned() {": 'DriveBridgeDiagnostics.record("Network abandoned")',
        "fun endAttempt() {": 'DriveBridgeDiagnostics.record("Attempt ended")',
        "fun retreat(from: ConnectionStage, to: ConnectionStage) {": 'DriveBridgeDiagnostics.record("Retreat requested: " + from.name + " -> " + to.name)',
        "fun reportWirelessWaiting() {": 'DriveBridgeDiagnostics.record("Wireless waiting reported")',
        "fun reportWirelessHandoffEnded() {": 'DriveBridgeDiagnostics.record("Wireless handoff ended")',
        "fun reportNetwork(detail: ConnectionNetworkDetail?) {": 'DriveBridgeDiagnostics.record("Network: " + (detail?.let { it.frequencyMhz.toString() + " MHz / " + it.note.name } ?: "down"))',
        "fun clear() {": 'DriveBridgeDiagnostics.record("Connection tracker cleared")',
    }
    for anchor, line in hooks.items():
        if source.count(anchor) != 1:
            raise ValueError("Tracker anchor changed: " + anchor)
        source = source.replace(anchor, anchor + "\n        " + line, 1)
    tracker.write_text(source, encoding="utf-8")

    native = base / "connection/wifi/modes/nativeaa/NativeAaHandshakeManager.kt"
    source = native.read_text(encoding="utf-8")
    diag = "com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record"
    hooks = [
        ('private fun noteWakeOutcome(mac: String, outcome: BluetoothWakePolicy.WakeOutcome) {',
         '    ' + diag + '("Wake outcome: " + outcome.name)'),
        ('private fun noteHandsFreePokeSkip(device: BluetoothDevice, reason: BluetoothWakePolicy.WakeReason) {',
         '    ' + diag + '("Wake guard: " + reason.name)'),
        ('private suspend fun pokeDevice(device: BluetoothDevice, holdMs: Long): BluetoothWakePolicy.WakeOutcome {',
         '    ' + diag + '("Bluetooth wake started")'),
        ('if (!BluetoothWakePolicy.mayPoke(bondReadingFor(device))) {',
         '    ' + diag + '("Wake refused: phone not paired")'),
        ('val profile = BluetoothWakePolicy.profileName(uuid)',
         diag + '("RFCOMM target profile: " + profile)'),
        ('AppLog.i("NativeAA: Successfully poked ${device.name} via $profile. Holding ${holdMs}ms...")',
         diag + '("RFCOMM connected: " + profile)'),
        ('noteDeadLinkFailure(device.address)',
         diag + '("RFCOMM failure: " + e.javaClass.simpleName)'),
        ('if (line != wakePlanLogged) {',
         '    ' + diag + '("Wake plan: " + plan.order.size + " target(s), " + candidates.connectedOffered.size + " linked")'),
        ('AppLog.e("NativeAA: radio [$radio] would not publish a Hands-Free record in $attempt attempts (${e.message}). Android Auto will not start wireless setup against a head unit with no hands-free profile.", e)',
         diag + '("Hands-Free service registration failed")'),
    ]
    for anchor, line in hooks:
        if source.count(anchor) != 1:
            raise ValueError("Native diagnostic anchor changed: " + anchor)
        source = source.replace(anchor, anchor + "\n        " + line, 1)
    source = source.replace('return adapter.listenUsingRfcommWithServiceRecord("Hands-Free Unit", HFP_UUID)',
        'return adapter.listenUsingRfcommWithServiceRecord("Hands-Free Unit", HFP_UUID).also { ' + diag + '("Hands-Free service registered") }', 1)
    native.write_text(source, encoding="utf-8")

    home = base / "main/HomeFragment.kt"
    source = home.read_text(encoding="utf-8")
    anchor = "        setupListeners()\n"
    if source.count(anchor) != 1:
        raise ValueError("Home listener anchor changed")
    source = source.replace(anchor, anchor + """
        container.findViewById<View>(R.id.drivebridge_diagnostics)?.setOnClickListener {
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.show(requireContext())
        }
        settingsTile.setOnLongClickListener {
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.show(requireContext())
            true
        }
""", 1)
    for name in ("onWifiClicked", "onUsbClicked"):
        pattern = r"(?m)^([ \t]*private fun " + name + r"\([^)]*\)(?:\s*:\s*Unit)?\s*\{)"
        source = re.sub(pattern, lambda m: m.group(1) + '\n        com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("' + name + '")', source, count=1)
    home.write_text(source, encoding="utf-8")
    res = root / "app/src/main/res"
    tile = """
                <LinearLayout
                    android:id="@+id/drivebridge_diagnostics"
                    style="@style/HomeTile">
                    <ImageView
                        style="@style/HomeTileIcon"
                        app:srcCompat="@drawable/ic_drivebridge_diagnostics" />
                    <com.andrerinas.openheadunit.view.WordFitTextView
                        style="@style/HomeTileLabel.Wrap"
                        android:text="@string/drivebridge_diagnostics" />
                </LinearLayout>
"""
    layout = res / "layout/fragment_home.xml"
    source = layout.read_text(encoding="utf-8")
    pattern = r'(<LinearLayout\s+android:id="@\+id/settings_button"[\s\S]*?</LinearLayout>)'
    source, count = re.subn(pattern, lambda m: m.group(1) + tile, source, count=1)
    if count != 1:
        raise ValueError("Home diagnostics tile anchor changed")
    layout.write_text(source, encoding="utf-8")
    (res / "drawable/ic_drivebridge_diagnostics.xml").write_text("""<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24">
    <path android:fillColor="#FFFFFFFF" android:pathData="M3,3h18v18H3zM5,5v14h14V5zM6,12h3l2,-4 3,7 1,-3h3v2h-2l-2,5 -3,-7 -1,2H6z" android:fillType="evenOdd"/>
</vector>""", encoding="utf-8")
    for folder, label in (("values", "Diagnostics"), ("values-it", "Diagnostica")):
        target = res / folder
        target.mkdir(exist_ok=True)
        (target / "drivebridge_strings.xml").write_text('<resources><string name="drivebridge_diagnostics">' + label + '</string></resources>', encoding="utf-8")

UPDATER = r"""package com.andrerinas.openheadunit.utils

import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import androidx.core.content.FileProvider
import com.andrerinas.openheadunit.BuildConfig
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.ensureActive
import java.io.File
import java.net.URL
import javax.net.ssl.HttpsURLConnection
import kotlin.coroutines.coroutineContext

object DriveBridgeUpdater {
    fun permissionGranted(ctx: Context): Boolean = ctx.packageManager.canRequestPackageInstalls()

    fun requestPermission(ctx: Context) {
        ctx.startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + ctx.packageName)))
    }

    @Suppress("DEPRECATION")
    suspend fun download(ctx: Context, link: String): File = withContext(Dispatchers.IO) {
        val url = URL(link)
        require(url.protocol == "https" && url.host == "github.com" &&
            url.path.startsWith("/mdo-video/DriveBridge/releases/download/") &&
            (url.path.endsWith(".apk") || url.path.endsWith(".apk.zip"))) { "URL aggiornamento non valido" }
        val dir = File(ctx.cacheDir, "drivebridge_updates").apply { mkdirs() }
        val apk = File(dir, "DriveBridge-update.apk")
        val tmp = File(dir, "download.part.apk")
        tmp.delete()
        val conn = url.openConnection() as HttpsURLConnection
        conn.connectTimeout = 15000
        conn.readTimeout = 30000
        try {
            check(conn.responseCode == 200) { "HTTP " + conn.responseCode }
            val maxBytes = 150L * 1024 * 1024
            var total = 0L
            conn.inputStream.use { raw ->
                val zipped = url.path.endsWith(".apk.zip")
                val zip = if (zipped) java.util.zip.ZipInputStream(raw) else null
                val input = zip ?: raw
                try {
                    if (zip != null) {
                        val entry = zip.nextEntry ?: error("Archivio vuoto")
                        check(!entry.isDirectory && entry.name.endsWith(".apk") && !entry.name.contains('/') && !entry.name.contains('\\')) { "Archivio non valido" }
                    }
                    tmp.outputStream().use { output ->
                        val buffer = ByteArray(32768)
                        while (true) {
                            coroutineContext.ensureActive()
                            val size = input.read(buffer)
                            if (size < 0) break
                            total += size
                            check(total <= maxBytes) { "APK troppo grande" }
                            output.write(buffer, 0, size)
                        }
                    }
                    if (zip != null) {
                        zip.closeEntry()
                        check(zip.nextEntry == null) { "Archivio con più file" }
                    }
                } finally { zip?.close() }
            }
            val pm = ctx.packageManager
            val archive = pm.getPackageArchiveInfo(tmp.absolutePath, PackageManager.GET_SIGNATURES)
                ?: error("APK non valido")
            val installed = pm.getPackageInfo(ctx.packageName, PackageManager.GET_SIGNATURES)
            check(archive.packageName == ctx.packageName) { "Pacchetto non corrispondente" }
            check(archive.versionCode > installed.versionCode) { "Versione non più recente" }
            val oldSignatures = installed.signatures?.toSet().orEmpty()
            val newSignatures = archive.signatures?.toSet().orEmpty()
            check(oldSignatures.isNotEmpty() && oldSignatures == newSignatures) { "Firma APK non corrispondente" }
            apk.delete()
            check(tmp.renameTo(apk)) { "Impossibile salvare aggiornamento" }
            apk
        } finally {
            conn.disconnect()
            tmp.delete()
        }
    }

    fun install(ctx: Context, apk: File) {
        val uri = FileProvider.getUriForFile(ctx, ctx.packageName + ".fileprovider", apk)
        ctx.startActivity(Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, "application/vnd.android.package-archive")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        })
    }
}
"""

def add_ota(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    (base / "utils/DriveBridgeUpdater.kt").write_text(UPDATER, encoding="utf-8")
    checker = base / "utils/UpdateChecker.kt"
    source = checker.read_text(encoding="utf-8")
    source = source.replace("andreknieriem/open-headunit", "mdo-video/DriveBridge").replace("OpenHeadunit-App", "DriveBridge-App")
    # Keep version parsing based on the canonical APK name, but choose the Lite payload
    # matching the device's supported ABI when available.
    anchor = "assets = assetPairs(rel.optJSONArray(\"assets\"))"
    if source.count(anchor) != 1:
        raise ValueError("OTA asset selection anchor changed")
    source = source.replace(anchor, "assets = driveBridgeAssets(rel.optJSONArray(\"assets\"))", 1)
    anchor = "    private fun assetPairs(assets: JSONArray?): List<Pair<String, String>> {"
    source = source.replace(anchor, '''    private fun driveBridgeAssets(assets: JSONArray?): List<Pair<String, String>> {
        val pairs = assetPairs(assets)
        val universal = pairs.firstOrNull { (name, url) ->
            name.startsWith("DriveBridge_") && name.endsWith(".apk") && url.isNotBlank()
        } ?: return pairs.filter { it.first.endsWith(".apk") }
        val version = universal.first.removePrefix("DriveBridge_").removeSuffix(".apk")
        val preferred = Build.SUPPORTED_ABIS.firstNotNullOfOrNull { abi ->
            if (abi == "arm64-v8a" || abi == "armeabi-v7a")
                pairs.firstOrNull { it.first == "DriveBridge-" + abi + "-" + version + ".apk.zip" && it.second.isNotBlank() }
            else null
        }
        // Expose the canonical filename to the existing version policy, with the selected URL.
        return listOf(universal.first to (preferred?.second ?: universal.second))
    }

''' + anchor, 1)
    checker.write_text(source, encoding="utf-8")
    manifest = root / "app/src/main/AndroidManifest.xml"
    source = manifest.read_text(encoding="utf-8")
    if "android.permission.REQUEST_INSTALL_PACKAGES" not in source:
        anchor = '    <uses-permission android:name="android.permission.INTERNET" />'
        if source.count(anchor) != 1:
            raise ValueError("Manifest Internet permission anchor missing")
        source = source.replace(anchor, anchor + '\n    <uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" />')
    manifest.write_text(source, encoding="utf-8")
    settings = base / "main/SettingsFragment.kt"
    source = settings.read_text(encoding="utf-8")
    anchor = "                                UpdateChecker.openGitHubReleases(ctx, link)"
    if source.count(anchor) != 1:
        raise ValueError("Update action anchor changed")
    source = source.replace(anchor, """                                if (apk) downloadDriveBridgeUpdate(link)
                                else UpdateChecker.openGitHubReleases(ctx, link)""", 1)
    anchor = "    private fun handleCheckForUpdates() {"
    if source.count(anchor) != 1:
        raise ValueError("Update method anchor changed")
    source = source.replace(anchor, """    private fun downloadDriveBridgeUpdate(link: String) {
        val ctx = context ?: return
        val updater = com.andrerinas.openheadunit.utils.DriveBridgeUpdater
        if (!updater.permissionGranted(ctx)) {
            MaterialAlertDialogBuilder(ctx, R.style.DarkAlertDialog)
                .setTitle("Autorizzazione aggiornamenti")
                .setMessage("Consenti l’installazione di app da DriveBridge, quindi torna qui e controlla di nuovo gli aggiornamenti.")
                .setPositiveButton("Impostazioni") { _, _ -> updater.requestPermission(ctx) }
                .setNegativeButton(R.string.cancel, null)
                .show()
            return
        }
        val progress = MaterialAlertDialogBuilder(ctx, R.style.DarkAlertDialog)
            .setTitle("Aggiornamento DriveBridge")
            .setMessage("Download e verifica della firma in corso…")
            .setCancelable(false)
            .create()
        progress.show()
        viewLifecycleOwner.lifecycleScope.launch {
            try {
                val file = updater.download(ctx, link)
                if (isAdded) updater.install(ctx, file)
            } catch (e: kotlinx.coroutines.CancellationException) {
                throw e
            } catch (e: Exception) {
                if (isAdded) MaterialAlertDialogBuilder(ctx, R.style.DarkAlertDialog)
                    .setTitle("Aggiornamento non riuscito")
                    .setMessage(e.message ?: "Errore durante il download")
                    .setPositiveButton(android.R.string.ok, null).show()
            } finally {
                progress.dismiss()
            }
        }
    }

""" + anchor, 1)
    settings.write_text(source, encoding="utf-8")

CONNECTION_PROFILE = r"""package com.andrerinas.openheadunit.drivebridge

import android.content.Context
import com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics
import com.andrerinas.openheadunit.connection.wifi.WifiLauncherMode
import com.andrerinas.openheadunit.connection.wifi.modes.nativeaa.NativeStrategy
import com.andrerinas.openheadunit.utils.Settings

/** DriveBridge-owned policy; does not change the receiver's handshake or a saved user choice. */
object ConnectionProfile {
    private const val PREFS = "drivebridge_connection_profile"
    private const val LAST_NATIVE = "last_native_transport"
    private const val RECOVERY = "wireless_recovery"
    private var recoveryUsed = false

    fun recoveryEnabled(context: Context): Boolean =
        context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .getBoolean(RECOVERY, android.os.Build.VERSION.SDK_INT <= 28)

    fun setRecoveryEnabled(context: Context, enabled: Boolean) {
        context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().putBoolean(RECOVERY, enabled).apply()
    }

    @Synchronized fun claimRecovery(): Boolean {
        if (recoveryUsed) return false
        recoveryUsed = true
        return true
    }

    @Synchronized fun resetRecovery() { recoveryUsed = false }


    fun lastNative(context: Context): NativeStrategy? {
        val id = context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .getInt(LAST_NATIVE, -1)
        return NativeStrategy.entries.firstOrNull { it.id == id }
    }

    fun resolve(context: Context, storedId: Int): NativeStrategy =
        NativeStrategy.entries.firstOrNull { it.id == storedId }
            ?: lastNative(context)
            ?: recommended(context)

    fun recommended(context: Context): NativeStrategy =
        lastNative(context) ?: if (android.os.Build.VERSION.SDK_INT <= 28 &&
            context.packageManager.hasSystemFeature(android.content.pm.PackageManager.FEATURE_WIFI_DIRECT))
            NativeStrategy.WIFI_DIRECT else NativeStrategy.HOTSPOT

    fun wifiEnabled(context: Context): Boolean? = try {
        (context.applicationContext.getSystemService(Context.WIFI_SERVICE) as? android.net.wifi.WifiManager)?.isWifiEnabled
    } catch (_: Exception) { null }

    fun transportStarted(context: Context, settings: Settings, usb: Boolean, loopback: Boolean) {
        if (usb || loopback || settings.wifiConnectionMode != WifiLauncherMode.NATIVE) {
            DriveBridgeDiagnostics.record("Projection transport started")
            return
        }
        val mode = settings.nativeApStrategy
        resetRecovery()
        context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().putInt(LAST_NATIVE, mode.id).apply()
        DriveBridgeDiagnostics.record("Native projection transport started: " + mode.name)
    }
}
"""

def add_connection_profile(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    dest = base / "drivebridge"
    dest.mkdir(exist_ok=True)
    (dest / "ConnectionProfile.kt").write_text(CONNECTION_PROFILE, encoding="utf-8")
    settings = base / "utils/Settings.kt"
    source = settings.read_text(encoding="utf-8")
    anchor = 'get() = NativeStrategy.byIdOrDefault(prefs.getInt("native-ap-transport", -1))'
    if source.count(anchor) != 1:
        raise ValueError("Native transport setting anchor changed")
    # Settings uses its own Context property, confirmed in the pinned source.
    source = source.replace(anchor, 'get() = com.andrerinas.openheadunit.drivebridge.ConnectionProfile.resolve(context, prefs.getInt("native-ap-transport", -1))', 1)
    settings.write_text(source, encoding="utf-8")
    comm = base / "connection/CommManager.kt"
    source = comm.read_text(encoding="utf-8")
    anchor = "_connectionState.value = ConnectionState.TransportStarted"
    if source.count(anchor) != 1:
        raise ValueError("Projection transport start anchor changed")
    source = source.replace(anchor, anchor + '''
                try {
                    com.andrerinas.openheadunit.drivebridge.ConnectionProfile.transportStarted(
                        context, settings, isUsbSession, isLoopbackSession)
                } catch (_: Exception) {
                    // Recording a preference must never break a working projection.
                }''', 1)
    comm.write_text(source, encoding="utf-8")

NEW_HOME = r"""package com.andrerinas.openheadunit.drivebridge

import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import com.google.android.material.button.MaterialButton
import com.andrerinas.openheadunit.BuildConfig
import com.andrerinas.openheadunit.R
import com.andrerinas.openheadunit.main.HomePrimaryPolicy
import com.andrerinas.openheadunit.connection.ConnectionStage
import com.andrerinas.openheadunit.utils.Settings
import com.andrerinas.openheadunit.connection.wifi.modes.nativeaa.NativeStrategy

/** Dedicated tablet home. All transport operations are delegated to the existing receiver. */
class DriveBridgeHome(
    context: Context,
    onWifi: () -> Unit,
    onUsb: () -> Unit,
    onCancel: () -> Unit,
    onProjection: () -> Unit,
    onSettings: () -> Unit,
    onDiagnostics: () -> Unit,
    onUpdates: () -> Unit,
    onExit: () -> Unit
) : ScrollView(context) {
    private val bg = Color.rgb(12, 19, 32)
    private val surface = Color.rgb(24, 39, 61)
    private val textMain = Color.rgb(241, 245, 251)
    private val muted = Color.rgb(180, 193, 214)
    private val accent = Color.rgb(145, 180, 255)
    private val green = Color.rgb(149, 216, 179)
    private val ink = Color.rgb(17, 35, 65)
    private val title: TextView
    private val detail: TextView
    private val network: TextView
    private val status: TextView
    private val progress: ProgressBar
    private val wifi: MaterialButton
    private val usb: MaterialButton
    private val cancel: MaterialButton
    private val projection: MaterialButton
    private lateinit var centerContent: LinearLayout

    // Width caps are based on the actual available viewport, not panel resolution.
    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val available = (View.MeasureSpec.getSize(widthMeasureSpec) - paddingLeft - paddingRight).coerceAtLeast(1)
        getChildAt(0)?.layoutParams?.width = minOf(available, dp(800))
        if (::centerContent.isInitialized) {
            centerContent.layoutParams.width = minOf((available - dp(40)).coerceAtLeast(1), dp(480))
        }
        super.onMeasure(widthMeasureSpec, heightMeasureSpec)
    }
    private lateinit var troubleshooting: TextView
    private var timedStage: ConnectionStage? = null
    private var lastHint: String = ""
    private val showSlowHint = Runnable {
        troubleshooting.text = lastHint
        troubleshooting.visibility = View.VISIBLE
    }

    override fun onDetachedFromWindow() {
        removeCallbacks(showSlowHint)
        timedStage = null
        super.onDetachedFromWindow()
    }
    private fun dp(value: Int): Int = (value * resources.displayMetrics.density + 0.5f).toInt()
    private fun shape(color: Int, radius: Int): GradientDrawable = GradientDrawable().apply {
        setColor(color); cornerRadius = dp(radius).toFloat()
    }
    private fun label(value: String, size: Float, color: Int, bold: Boolean = false) =
        TextView(context).apply {
            text = value; textSize = size; setTextColor(color)
            if (bold) setTypeface(Typeface.DEFAULT, Typeface.BOLD)
            gravity = Gravity.CENTER
        }
    private fun action(value: String, primary: Boolean = false, callback: () -> Unit) =
        MaterialButton(context).apply {
            text = value; isAllCaps = false; textSize = 15f
            minHeight = dp(56); minimumHeight = dp(56)
            cornerRadius = dp(20)
            backgroundTintList = ColorStateList.valueOf(if (primary) accent else surface)
            setTextColor(if (primary) ink else textMain)
            if (!primary) {
                strokeColor = ColorStateList.valueOf(Color.rgb(54, 75, 106))
                strokeWidth = dp(1)
            }
            setOnClickListener { callback() }
        }
    private fun LinearLayout.addFull(view: View, top: Int = 0) {
        addView(view, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(top) })
    }

    init {
        isFillViewport = true
        isVerticalScrollBarEnabled = false
        setBackgroundColor(bg)
        isClickable = true
        val root = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(dp(20), dp(16), dp(20), dp(12))
        }
        addView(root, LayoutParams(-1, -2, Gravity.CENTER_HORIZONTAL))
        val top = LinearLayout(context).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        top.addView(label("DriveBridge", 22f, textMain, true).apply { gravity = Gravity.START or Gravity.CENTER_VERTICAL },
            LinearLayout.LayoutParams(0, -2, 1f))
        status = label("PRONTO", 13f, accent, true).apply {
            background = shape(surface, 18)
            setPadding(dp(12), dp(7), dp(12), dp(7))
        }
        top.addView(status, LinearLayout.LayoutParams(-2, -2))
        root.addFull(top)

        val content = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(dp(12), dp(12), dp(12), dp(12))
        }
        centerContent = content
        root.addView(content, LinearLayout.LayoutParams(-1, 0, 1f).apply { gravity = Gravity.CENTER_HORIZONTAL })
        val mark = ImageView(context).apply {
            setImageResource(R.drawable.ic_drivebridge_mark)
            scaleType = ImageView.ScaleType.FIT_CENTER
            contentDescription = null
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }
        content.addView(mark, LinearLayout.LayoutParams(dp(72), dp(72)))
        title = label("In attesa del telefono", 26f, textMain, true)
        content.addFull(title, 14)
        detail = label("Connetti il telefono per avviare Android Auto", 15f, muted)
        content.addFull(detail, 6)
        network = label("", 14f, muted)
        content.addFull(network, 5)
        troubleshooting = label("", 13f, accent).apply { visibility = View.GONE }
        content.addFull(troubleshooting, 8)
        progress = ProgressBar(context, null, android.R.attr.progressBarStyleHorizontal).apply {
            isIndeterminate = true
            indeterminateTintList = ColorStateList.valueOf(accent)
            visibility = View.GONE
        }
        content.addView(progress, LinearLayout.LayoutParams(dp(200), dp(4)).apply { topMargin = dp(12) })
        val controls = LinearLayout(context).apply {
            orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER
        }
        wifi = action("Connetti wireless", true, onWifi)
        usb = action("USB", false, onUsb)
        controls.addView(wifi, LinearLayout.LayoutParams(0, -2, 1.65f).apply { marginEnd = dp(8) })
        controls.addView(usb, LinearLayout.LayoutParams(0, -2, 1f))
        content.addView(controls, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(18); width = -1 })
        cancel = action("Annulla tentativo", false, onCancel).apply { visibility = View.GONE }
        projection = action("Torna ad Android Auto", true, onProjection).apply { visibility = View.GONE }
        content.addFull(cancel, 4)
        content.addFull(projection, 4)

        val divider = View(context).apply { setBackgroundColor(Color.rgb(48, 65, 92)) }
        root.addView(divider, LinearLayout.LayoutParams(-1, dp(1)))
        val footer = LinearLayout(context).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER; background = shape(surface, 24); setPadding(dp(6),dp(4),dp(6),dp(4)) }
        val items = listOf("Impostazioni" to onSettings, "Diagnostica" to onDiagnostics, "Aggiornamenti" to onUpdates, "Esci" to onExit)
        val footerIcons = intArrayOf(R.drawable.ic_db_settings, R.drawable.ic_db_diagnostics, R.drawable.ic_db_update, R.drawable.ic_db_apps)
        items.forEachIndexed { index, item ->
            val button = action(item.first, false, item.second).apply {
                textSize = 14f; minWidth = 0; minimumWidth = 0
                minHeight = dp(64); minimumHeight = dp(64)
                setPadding(dp(3), dp(6), dp(3), dp(6))
                setIconResource(footerIcons[index])
                iconGravity = MaterialButton.ICON_GRAVITY_TEXT_TOP
                iconSize = dp(24)
                iconPadding = dp(5)
                iconTint = ColorStateList.valueOf(accent)
                maxLines = 2
                gravity = Gravity.CENTER
                strokeWidth = 0
                backgroundTintList = ColorStateList.valueOf(surface)
                setTextColor(textMain)
            }
            footer.addView(button, LinearLayout.LayoutParams(0, -2, 1f).apply { if (index < items.lastIndex) marginEnd = dp(2) })
        }
        root.addFull(footer, 4)
        root.addFull(label("v" + BuildConfig.VERSION_NAME, 12f, muted), 4)
    }

    fun render(decision: HomePrimaryPolicy.Decision, settings: Settings, countdown: Int?, networkLine: String?, waitingHotspot: Boolean) {
        val active = decision.status == HomePrimaryPolicy.Status.ACTIVE_SESSION
        val busy = decision.status == HomePrimaryPolicy.Status.CONNECTING ||
            decision.status == HomePrimaryPolicy.Status.RECONNECTING ||
            decision.status == HomePrimaryPolicy.Status.SEARCHING || waitingHotspot
        val waiting = decision.status == HomePrimaryPolicy.Status.WAITING
        status.text = when { active -> "CONNESSO"; busy -> "CONNESSIONE"; else -> "PRONTO" }
        status.setTextColor(if (active) green else accent)
        title.text = when {
            active -> "Android Auto connesso"
            waitingHotspot -> "In attesa della rete"
            decision.status == HomePrimaryPolicy.Status.RECONNECTING -> "Connessione automatica"
            busy -> "Connessione in corso"
            decision.status == HomePrimaryPolicy.Status.PHONE_DETECTED -> "Telefono rilevato"
            else -> "In attesa del telefono"
        }
        detail.text = when {
            active -> if (decision.primary == HomePrimaryPolicy.Connection.USB) "Connessione USB attiva" else "Connessione wireless attiva"
            decision.status == HomePrimaryPolicy.Status.RECONNECTING -> "Riconnessione tra " + (countdown ?: 0) + " s"
            decision.stage != null -> context.getString(decision.stage.label)
            waitingHotspot -> "Attiva l’hotspot del telefono"
            busy -> "Ricerca del dispositivo"
            else -> "Connetti il telefono per avviare Android Auto"
        }
        network.text = if (settings.showsWifi()) {
            val mode = if (settings.nativeApStrategy == NativeStrategy.HOTSPOT) "Hotspot" else "Wi-Fi Direct"
            "Wireless · " + (networkLine ?: mode)
        } else "USB"
        val direct = settings.nativeApStrategy == NativeStrategy.WIFI_DIRECT
        val nativeWifi = settings.showsWifi() &&
            settings.wifiConnectionMode == com.andrerinas.openheadunit.connection.wifi.WifiLauncherMode.NATIVE
        val wifiOff = nativeWifi && direct && ConnectionProfile.wifiEnabled(context) == false
        val phase = decision.stage?.takeIf { nativeWifi && !active && decision.primary == HomePrimaryPolicy.Connection.WIFI &&
            it in setOf(ConnectionStage.CREATING_NETWORK, ConnectionStage.WAKING_PHONE, ConnectionStage.PHONE_ANSWERED, ConnectionStage.SENDING_CREDENTIALS, ConnectionStage.PHONE_JOINING) }
        lastHint = if (phase == ConnectionStage.WAKING_PHONE)
            "Il telefono non ha ancora aperto il canale Android Auto. Controlla che il wireless sia abilitato sul telefono e che non sia collegato a un’altra auto."
            else if (direct)
            "Connessione lenta? Verifica il Wi-Fi del telefono e del tablet. Se non riesce, annulla e prova Hotspot nelle impostazioni."
            else "Connessione lenta? Se non riesce, annulla e prova Wi-Fi Direct nelle impostazioni."
        if (phase != timedStage) {
            removeCallbacks(showSlowHint)
            timedStage = phase
            troubleshooting.visibility = View.GONE
            if (phase != null && !wifiOff) postDelayed(showSlowHint, 35_000L)
        }
        if (wifiOff && !active) {
            removeCallbacks(showSlowHint)
            troubleshooting.text = "Wi-Fi spento: attivalo prima di usare Wi-Fi Direct."
            troubleshooting.visibility = View.VISIBLE
        } else if (phase == null) troubleshooting.visibility = View.GONE
        progress.visibility = if (busy) View.VISIBLE else View.GONE
        wifi.visibility = if (!active && settings.showsWifi()) View.VISIBLE else View.GONE
        usb.visibility = if (!active && settings.showsUsb()) View.VISIBLE else View.GONE
        wifi.isEnabled = !busy
        usb.isEnabled = !busy
        cancel.visibility = if (!active && (busy || waiting)) View.VISIBLE else View.GONE
        projection.visibility = if (active) View.VISIBLE else View.GONE
    }
}
"""
HOME_UPDATES = r"""package com.andrerinas.openheadunit.drivebridge

import android.content.Context
import androidx.appcompat.app.AlertDialog
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.lifecycleScope
import com.andrerinas.openheadunit.utils.UpdateChecker
import com.andrerinas.openheadunit.utils.DriveBridgeUpdater
import kotlinx.coroutines.launch
import kotlinx.coroutines.CancellationException

object HomeUpdates {
    fun check(context: Context, owner: LifecycleOwner) {
        val checking = AlertDialog.Builder(context).setTitle("Aggiornamenti")
            .setMessage("Controllo nuove versioni…").setCancelable(false).create()
        checking.show()
        owner.lifecycleScope.launch {
            try {
                val info = UpdateChecker.check(context).getOrThrow()
                checking.dismiss()
                if (!info.isUpdateAvailable || info.apkUrl == null) {
                    AlertDialog.Builder(context).setTitle("DriveBridge")
                        .setMessage("Versione installata: " + info.currentVersionName + "\nNessun aggiornamento disponibile.")
                        .setPositiveButton("OK", null).show()
                    return@launch
                }
                val url = info.apkUrl ?: return@launch
                AlertDialog.Builder(context).setTitle("Aggiornamento disponibile")
                    .setMessage("DriveBridge " + info.latestVersionName)
                    .setNegativeButton("Annulla", null)
                    .setPositiveButton("Scarica e installa") { _, _ ->
                        if (!DriveBridgeUpdater.permissionGranted(context)) {
                            AlertDialog.Builder(context).setTitle("Autorizzazione necessaria")
                                .setMessage("Consenti l’installazione da DriveBridge, poi ripeti il controllo.")
                                .setNegativeButton("Annulla", null)
                                .setPositiveButton("Impostazioni") { _, _ -> DriveBridgeUpdater.requestPermission(context) }.show()
                        } else {
                            val download = AlertDialog.Builder(context).setTitle("Aggiornamento")
                                .setMessage("Download e verifica della firma…").setCancelable(false).create()
                            download.show()
                            owner.lifecycleScope.launch {
                                try {
                                    val apk = DriveBridgeUpdater.download(context, url)
                                    DriveBridgeUpdater.install(context, apk)
                                } catch (e: CancellationException) { throw e }
                                catch (e: Exception) {
                                    AlertDialog.Builder(context).setTitle("Aggiornamento non riuscito")
                                        .setMessage(e.message ?: "Errore").setPositiveButton("OK", null).show()
                                } finally { download.dismiss() }
                            }
                        }
                    }.show()
            } catch (e: CancellationException) { throw e }
            catch (e: Exception) {
                checking.dismiss()
                AlertDialog.Builder(context).setTitle("Controllo non riuscito")
                    .setMessage(e.message ?: "Errore").setPositiveButton("OK", null).show()
            } finally { checking.dismiss() }
        }
    }
}
"""

def add_new_home(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    dest = base / "drivebridge"
    dest.mkdir(exist_ok=True)
    (dest / "DriveBridgeHome.kt").write_text(NEW_HOME, encoding="utf-8")
    (dest / "HomeUpdates.kt").write_text(HOME_UPDATES, encoding="utf-8")
    home = base / "main/HomeFragment.kt"
    source = home.read_text(encoding="utf-8")
    anchor = "    private val commManager get() = App.provide(requireContext()).commManager"
    if source.count(anchor) != 1:
        raise ValueError("Home field anchor changed")
    source = source.replace(anchor, anchor + '''
    private var driveBridgeHome: com.andrerinas.openheadunit.drivebridge.DriveBridgeHome? = null
''', 1)
    anchor = "        setupListeners()\n"
    if source.count(anchor) != 1:
        raise ValueError("Home listener anchor changed")
    source = source.replace(anchor, anchor + '''
        // Retain the old layout as an invisible compatibility bridge while the UI is migrated.
        container.getChildAt(0)?.apply {
            visibility = View.INVISIBLE
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        }
        val freshHome = com.andrerinas.openheadunit.drivebridge.DriveBridgeHome(
            container.context,
            onWifi = { onWifiClicked() },
            onUsb = { onUsbClicked() },
            onCancel = { onPrimaryCancelClicked() },
            onProjection = { openProjection() },
            onSettings = { startActivity(Intent(requireContext(), SettingsActivity::class.java)) },
            onDiagnostics = { com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.show(requireContext()) },
            onUpdates = { com.andrerinas.openheadunit.drivebridge.HomeUpdates.check(requireContext(), viewLifecycleOwner) },
            onExit = { exitApp() }
        )
        driveBridgeHome = freshHome
        container.addView(freshHome, FrameLayout.LayoutParams(-1, -1))
''', 1)
    anchor = "        renderedHotspotWait = waiting\n"
    if source.count(anchor) != 1:
        raise ValueError("Home rendering anchor changed")
    source = source.replace(anchor, anchor + '''
        driveBridgeHome?.render(decision, appSettings, reconnectSecondsLeft,
            ConnectionStageTracker.network.value?.let { networkText(it) }, waiting)
        driveBridgeHome?.bringToFront()
''', 1)
    anchor = "        super.onDestroyView()\n"
    if source.count(anchor) != 1:
        raise ValueError("Home lifecycle anchor changed")
    source = source.replace(anchor, anchor + "        driveBridgeHome = null\n", 1)
    home.write_text(source, encoding="utf-8")
    res = root / "app/src/main/res"
    icon = res / "drawable/ic_drivebridge_app.xml"
    icon.write_text("""<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">
    <path android:fillColor="#17272E" android:pathData="M0,0h108v108h-108z"/>
    <path android:fillColor="#A9D6E1" android:pathData="M22,30h22c17,0 27,9 27,24s-10,24 -27,24h-22zM34,41v26h10c9,0 15,-4 15,-13s-6,-13 -15,-13z" android:fillType="evenOdd"/>
    <path android:strokeColor="#95D8B3" android:strokeWidth="6" android:strokeLineCap="round" android:fillColor="#00000000" android:pathData="M71,39 Q87,54 71,69 M81,29 Q108,54 81,79"/>
</vector>""", encoding="utf-8")
    manifest = root / "app/src/main/AndroidManifest.xml"
    source = manifest.read_text(encoding="utf-8")
    anchor = 'android:icon="@mipmap/ic_launcher"'
    if anchor not in source:
        raise ValueError("Launcher icon anchor changed")
    source = source.replace(anchor, 'android:icon="@drawable/ic_drivebridge_app"')
    manifest.write_text(source, encoding="utf-8")

SIMPLE_SETTINGS = r"""package com.andrerinas.openheadunit.drivebridge

import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import com.google.android.material.button.MaterialButton
import com.google.android.material.switchmaterial.SwitchMaterial
import com.andrerinas.openheadunit.App
import com.andrerinas.openheadunit.BuildConfig
import com.andrerinas.openheadunit.aap.AapService
import com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics
import com.andrerinas.openheadunit.connection.wifi.WifiLauncherMode
import com.andrerinas.openheadunit.connection.wifi.modes.nativeaa.NativeStrategy
import com.andrerinas.openheadunit.main.SettingsActivity

/** Essential settings, using the receiver's existing preference store and settings hold. */
class DriveBridgeSettings(
    private val host: SettingsActivity,
    private val advanced: () -> Unit
) : ScrollView(host) {
    private val settings = App.provide(host).settings
    private val bg = Color.rgb(12, 19, 32)
    private val surface = Color.rgb(24, 39, 61)
    private val fg = Color.rgb(241, 245, 251)
    private val muted = Color.rgb(180, 193, 214)
    private val accent = Color.rgb(145, 180, 255)
    private val panel: LinearLayout
    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val width = (View.MeasureSpec.getSize(widthMeasureSpec) - paddingLeft - paddingRight).coerceAtLeast(1)
        getChildAt(0)?.layoutParams?.width = minOf(width, dp(720))
        super.onMeasure(widthMeasureSpec, heightMeasureSpec)
    }
    private fun dp(value: Int): Int = (value * resources.displayMetrics.density + 0.5f).toInt()
    private fun rounded(color: Int, radius: Int) = GradientDrawable().apply {
        setColor(color); cornerRadius = dp(radius).toFloat()
    }
    private fun text(value: String, size: Float, color: Int, bold: Boolean = false) =
        TextView(host).apply {
            text = value; textSize = size; setTextColor(color)
            if (bold) setTypeface(Typeface.DEFAULT, Typeface.BOLD)
        }
    private fun LinearLayout.full(view: View, top: Int = 0) {
        addView(view, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(top) })
    }
    private fun section(name: String): LinearLayout {
        panel.full(text(name, 13f, accent, true), 20)
        return LinearLayout(host).apply {
            orientation = LinearLayout.VERTICAL
            background = rounded(surface, 22).apply { setStroke(dp(1), Color.rgb(48, 65, 92)) }
            setPadding(dp(16), dp(6), dp(16), dp(6))
            panel.full(this, 8)
        }
    }
    private fun row(parent: LinearLayout, title: String, description: String, click: () -> Unit): TextView {
        val box = LinearLayout(host).apply {
            orientation = LinearLayout.VERTICAL
            minimumHeight = dp(64)
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(10), 0, dp(10))
            isClickable = true
            isFocusable = true
            val ripple = android.util.TypedValue()
            if (host.theme.resolveAttribute(android.R.attr.selectableItemBackground, ripple, true))
                setBackgroundResource(ripple.resourceId)
            setOnClickListener { click() }
        }
        box.full(text(title, 16f, fg, true))
        val subtitle = text(description, 13f, muted)
        box.full(subtitle, 4)
        parent.full(box)
        return subtitle
    }
    private fun toggle(parent: LinearLayout, title: String, description: String, initial: Boolean, change: (Boolean) -> Unit) {
        val box = LinearLayout(host).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(68)
            setPadding(0, dp(10), 0, dp(10))
        }
        val copy = LinearLayout(host).apply { orientation = LinearLayout.VERTICAL }
        copy.full(text(title, 16f, fg, true))
        copy.full(text(description, 13f, muted), 4)
        box.addView(copy, LinearLayout.LayoutParams(0, -2, 1f))
        val switch = SwitchMaterial(host).apply {
            isChecked = initial
            contentDescription = title
            setOnCheckedChangeListener { _, checked -> change(checked) }
        }
        box.addView(switch, LinearLayout.LayoutParams(-2, -2).apply { marginStart = dp(12) })
        parent.full(box)
    }
    private fun networkLabel(): String = when {
        settings.wifiConnectionMode != WifiLauncherMode.NATIVE -> "Modalità avanzata attiva"
        else -> networkName(settings.nativeApStrategy) +
            if (settings.nativeApStrategy == ConnectionProfile.recommended(host)) " · consigliato" else ""
    }

    private fun networkName(mode: NativeStrategy): String =
        if (mode == NativeStrategy.HOTSPOT) "Hotspot del tablet" else "Wi-Fi Direct"

    private fun networkOption(mode: NativeStrategy): String =
        networkName(mode) + if (mode == ConnectionProfile.recommended(host)) " (consigliato)" else ""

    private fun selectNetwork(refresh: () -> Unit) {
        if (settings.wifiConnectionMode != WifiLauncherMode.NATIVE) {
            AlertDialog.Builder(host).setTitle("Modalità avanzata")
                .setMessage("La connessione attuale non usa il wireless nativo. Modificala nelle impostazioni avanzate.")
                .setPositiveButton("Avanzate") { _, _ -> advanced() }.setNegativeButton("Annulla", null).show()
            return
        }
        if (App.provide(host).commManager.isConnected) {
            AlertDialog.Builder(host).setTitle("Android Auto connesso")
                .setMessage("Disconnetti Android Auto prima di cambiare il tipo di rete.")
                .setPositiveButton("OK", null).show()
            return
        }
        var selected = if (settings.nativeApStrategy == NativeStrategy.HOTSPOT) 0 else 1
        AlertDialog.Builder(host).setTitle("Rete wireless")
            .setSingleChoiceItems(arrayOf(networkOption(NativeStrategy.HOTSPOT), networkOption(NativeStrategy.WIFI_DIRECT)), selected) { _, which -> selected = which }
            .setNegativeButton("Annulla", null)
            .setPositiveButton("Applica") { _, _ ->
                if (App.provide(host).commManager.isConnected) {
                    android.widget.Toast.makeText(host, "Disconnetti prima Android Auto", android.widget.Toast.LENGTH_SHORT).show()
                } else {
                    val mode = if (selected == 0) NativeStrategy.HOTSPOT else NativeStrategy.WIFI_DIRECT
                    if (mode != settings.nativeApStrategy) {
                        settings.nativeApStrategy = mode
                        AapService.applyWirelessSettings(host, startWireless = settings.showsWifi())
                    }
                    refresh()
                }
            }.show()
    }

    private var grantStatus: TextView? = null
    private var powerStatus: TextView? = null

    private fun powerLabel(): String {
        val battery = host.registerReceiver(null, android.content.IntentFilter(android.content.Intent.ACTION_BATTERY_CHANGED))
        val plugged = (battery?.getIntExtra(android.os.BatteryManager.EXTRA_PLUGGED, -1) ?: -1)
        val level = battery?.getIntExtra(android.os.BatteryManager.EXTRA_LEVEL, -1) ?: -1
        val scale = battery?.getIntExtra(android.os.BatteryManager.EXTRA_SCALE, -1) ?: -1
        val percent = if (level >= 0 && scale > 0) " · Batteria " + (100 * level / scale) + "%" else ""
        return (if (plugged > 0) "Alimentazione collegata" else if (plugged == 0) "Alimentazione scollegata" else "Alimentazione non rilevata") + percent
    }

    private fun lockGrantLabel(): String =
        if (com.andrerinas.openheadunit.utils.ScreenPower.hasLockGrant(host))
            "Autorizzato · tocca per gestire"
        else "Non autorizzato · richiesto per spegnere lo schermo"

    private fun requestLockGrant() {
        val screenPower = com.andrerinas.openheadunit.utils.ScreenPower
        if (screenPower.hasLockGrant(host)) {
            AlertDialog.Builder(host).setTitle("Autorizzazione blocco schermo")
                .setMessage("Puoi revocarla nelle impostazioni di Android. Disattivala anche prima di disinstallare DriveBridge.")
                .setPositiveButton("Impostazioni Android") { _, _ ->
                    host.openSetup {
                        try {
                            host.startActivity(android.content.Intent(android.provider.Settings.ACTION_SECURITY_SETTINGS))
                            true
                        } catch (_: Exception) { false }
                    }
                }.setNegativeButton("Chiudi", null).show()
            return
        }
        AlertDialog.Builder(host).setTitle("Spegnimento dello schermo")
            .setMessage("Android richiede il permesso di amministratore dispositivo per bloccare lo schermo. DriveBridge lo usa per lo standby; non aggira PIN o password. Puoi revocarlo nelle impostazioni di sicurezza.")
            .setNegativeButton("Annulla", null)
            .setPositiveButton("Continua") { _, _ ->
                host.openSetup {
                    try {
                        host.startActivity(android.content.Intent(android.app.admin.DevicePolicyManager.ACTION_ADD_DEVICE_ADMIN)
                            .putExtra(android.app.admin.DevicePolicyManager.EXTRA_DEVICE_ADMIN, screenPower.adminComponent(host))
                            .putExtra(android.app.admin.DevicePolicyManager.EXTRA_ADD_EXPLANATION, "Blocca lo schermo dopo la perdita dell’alimentazione."))
                        true
                    } catch (_: Exception) { false }
                }
            }.show()
    }

    override fun onWindowFocusChanged(hasWindowFocus: Boolean) {
        super.onWindowFocusChanged(hasWindowFocus)
        if (hasWindowFocus) {
            grantStatus?.text = lockGrantLabel()
            powerStatus?.text = powerLabel()
        }
    }

    private fun selectPowerDelay(refresh: () -> Unit) {
        val seconds = intArrayOf(5, 15, 30, 60, 120, 300)
        val labels = arrayOf("5 secondi", "15 secondi", "30 secondi", "1 minuto", "2 minuti", "5 minuti")
        var selected = seconds.indexOf(settings.externalPowerDisconnectDelaySeconds)
        AlertDialog.Builder(host).setTitle("Ritardo standby")
            .setSingleChoiceItems(labels, selected) { _, which -> selected = which }
            .setNegativeButton("Annulla", null)
            .setPositiveButton("Applica") { _, _ ->
                if (selected in seconds.indices) settings.externalPowerDisconnectDelaySeconds = seconds[selected]
                refresh()
            }.show()
    }

    init {
        isFillViewport = true
        setBackgroundColor(bg)
        panel = LinearLayout(host).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(24), dp(24), dp(24), dp(24))
        }
        addView(panel, LayoutParams(-1, -2, Gravity.CENTER_HORIZONTAL))
        val header = LinearLayout(host).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        val back = MaterialButton(host).apply {
            text = "‹"; textSize = 28f; isAllCaps = false
            contentDescription = "Indietro"
            minimumWidth = 0; minWidth = 0
            cornerRadius = dp(24)
            backgroundTintList = ColorStateList.valueOf(surface)
            setTextColor(fg)
            setOnClickListener { host.finish() }
        }
        header.addView(back, LinearLayout.LayoutParams(dp(54), dp(52)).apply { marginEnd = dp(12) })
        header.addView(text("Impostazioni", 25f, fg, true), LinearLayout.LayoutParams(0, -2, 1f))
        panel.full(header)
        panel.full(text("DriveBridge · Configurazione essenziale", 14f, muted), 8)
        val connection = section("CONNESSIONE")
        lateinit var current: TextView
        current = row(connection, "Rete wireless", networkLabel()) {
            selectNetwork { current.text = networkLabel() }
        }
        connection.full(text("Modalità consigliata: " + networkName(ConnectionProfile.recommended(host)) +
            ". Si basa sull’ultima proiezione avviata o sulla versione di Android. La tua scelta manuale resta invariata.", 12f, muted), 6)
        row(connection, "Verifica Wi-Fi", if (ConnectionProfile.wifiEnabled(host) == true) "Wi-Fi attivo" else "Controlla lo stato del Wi-Fi") {
            host.openSetup {
                try {
                    host.startActivity(android.content.Intent(android.provider.Settings.ACTION_WIFI_SETTINGS))
                    true
                } catch (_: Exception) { false }
            }
        }
        toggle(connection, "Recupero wireless", "Su Wi-Fi Direct, consente un solo ripristino automatico dopo ripetuti tentativi Bluetooth senza risposta Android Auto. Non interrompe una proiezione attiva.", ConnectionProfile.recoveryEnabled(host)) {
            ConnectionProfile.setRecoveryEnabled(host, it)
        }
        toggle(connection, "Riconnessione all’apertura", "Prova a riprendere l’ultima connessione", settings.autoConnectLastSession) {
            settings.autoConnectLastSession = it
        }
        toggle(connection, "Connessione USB automatica", "Avvia la connessione con un solo dispositivo USB compatibile", settings.autoConnectSingleUsbDevice) {
            settings.autoConnectSingleUsbDevice = it
        }
        val performance = section("PRESTAZIONI VIDEO")
        lateinit var videoValue: TextView
        fun videoSummary(): String {
            val resolution = com.andrerinas.openheadunit.utils.Settings.Resolution.fromId(settings.resolutionId)?.resName ?: "Auto"
            return resolution + " · " + settings.fpsLimit + " fps"
        }
        videoValue = row(performance, "Profilo video", videoSummary()) {
            val manager = host.getSystemService(android.content.Context.ACTIVITY_SERVICE) as android.app.ActivityManager
            val conservative = android.os.Build.VERSION.SDK_INT <= 28 || manager.isLowRamDevice
            val recommended = if (conservative) "480p / 30 fps" else "720p / 30 fps"
            val labels = arrayOf("Lite · 480p / 30 fps", "Bilanciato · 720p / 30 fps", "Fluido · Auto / 60 fps", "Consigliato per il dispositivo · " + recommended)
            val current = when {
                settings.resolutionId == 1 && settings.fpsLimit == 30 -> 0
                settings.resolutionId == 2 && settings.fpsLimit == 30 -> 1
                settings.resolutionId == 0 && settings.fpsLimit == 60 -> 2
                else -> -1
            }
            var selected = current
            AlertDialog.Builder(host).setTitle("Profilo video")
                .setSingleChoiceItems(labels, current) { _, which -> selected = which }
                .setNegativeButton("Annulla", null)
                .setPositiveButton("Applica") { _, _ ->
                    if (selected in labels.indices) {
                        settings.resolutionId = intArrayOf(1, 2, 0, if (conservative) 1 else 2)[selected]
                        settings.fpsLimit = if (selected == 2) 60 else 30
                        videoValue.text = videoSummary()
                        android.widget.Toast.makeText(host, "Profilo salvato: valido dalla prossima connessione", android.widget.Toast.LENGTH_LONG).show()
                    }
                }.show()
        }
        performance.full(text("Il profilo consigliato usa una stima prudente basata su versione Android e memoria ridotta. Non cambia automaticamente la qualità durante la guida. Per confrontare i profili, usa Diagnostica dopo almeno 30 secondi di navigazione con mappa in movimento.", 12f, muted), 8)
        val power = section("ALIMENTAZIONE AUTO")
        powerStatus = text(powerLabel(), 13f, accent, true)
        power.full(powerStatus!!, 8)
        toggle(power, "Modalità auto sotto chiave", "Termina la proiezione quando manca alimentazione; ripristina la connessione terminata da questa funzione al ritorno della corrente.", settings.externalPowerDisconnect) {
            settings.externalPowerDisconnect = it
        }
        lateinit var delayValue: TextView
        delayValue = row(power, "Ritardo standby", settings.externalPowerDisconnectDelaySeconds.toString() + " secondi") {
            selectPowerDelay { delayValue.text = settings.externalPowerDisconnectDelaySeconds.toString() + " secondi" }
        }
        toggle(power, "Spegni e blocca lo schermo", "Dopo il ritardo, se la modalità auto è attiva. Richiede autorizzazione Android.", settings.externalPowerScreenOff) {
            settings.externalPowerScreenOff = it
            if (it && !com.andrerinas.openheadunit.utils.ScreenPower.hasLockGrant(host)) requestLockGrant()
        }
        grantStatus = row(power, "Autorizzazione blocco schermo", lockGrantLabel()) { requestLockGrant() }
        toggle(power, "Avvio dopo il riavvio del tablet", "Android può limitare l’avvio automatico; non accende un dispositivo spento.", settings.autoStartOnBoot) {
            settings.autoStartOnBoot = it
        }
        toggle(power, "Avvio al risveglio dello schermo", "Consente al ricevitore di provare a ripartire quando il tablet si risveglia.", settings.autoStartOnScreenOn) {
            settings.autoStartOnScreenOn = it
        }
        power.full(text("Usa una presa che perde corrente con il quadro spento. Un blocco con PIN può richiedere lo sblocco manuale. Testa la funzione da fermo.", 12f, muted), 8)
        val support = section("MANUTENZIONE")
        row(support, "Diagnostica", "Stato dei permessi e registro delle connessioni") {
            DriveBridgeDiagnostics.show(host)
        }
        row(support, "Impostazioni avanzate", "Audio, video, compatibilità e configurazione del ricevitore") {
            advanced()
        }
        val about = section("INFORMAZIONI")
        about.full(text("DriveBridge " + BuildConfig.VERSION_NAME, 15f, fg, true), 8)
        about.full(text("Ricevitore Android Auto basato su Open Headunit · AGPL-3.0", 13f, muted), 6)
        row(about, "Codice sorgente", "GitHub · mdo-video/DriveBridge") {
            val intent = android.content.Intent(android.content.Intent.ACTION_VIEW,
                android.net.Uri.parse("https://github.com/mdo-video/DriveBridge"))
            try { host.startActivity(intent) } catch (_: android.content.ActivityNotFoundException) {
                android.widget.Toast.makeText(host, "Nessun browser disponibile", android.widget.Toast.LENGTH_SHORT).show()
            }
        }
    }
}
"""

def add_simple_settings(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    (base / "drivebridge/DriveBridgeSettings.kt").write_text(SIMPLE_SETTINGS, encoding="utf-8")
    activity = base / "main/SettingsActivity.kt"
    source = activity.read_text(encoding="utf-8")
    anchor = "        setContentView(R.layout.activity_settings)"
    if source.count(anchor) != 1:
        raise ValueError("Settings content anchor changed")
    source = source.replace(anchor, '''        if (intent.getBooleanExtra("drivebridge_simple_settings", false)) {
            val simple = com.andrerinas.openheadunit.drivebridge.DriveBridgeSettings(this) {
                intent.removeExtra("drivebridge_simple_settings")
                recreate()
            }
            simple.id = R.id.settings_nav_host
            setContentView(simple)
            SystemUI.apply(window, simple, appSettings.fullscreenMode, notesCanvas = false)
            SystemUI.keepLegacyBarsHidden(window, appSettings.fullscreenMode)
            return
        }

''' + anchor, 1)
    activity.write_text(source, encoding="utf-8")
    home = base / "main/HomeFragment.kt"
    source = home.read_text(encoding="utf-8")
    anchor = "onSettings = { startActivity(Intent(requireContext(), SettingsActivity::class.java)) },"
    if source.count(anchor) != 1:
        raise ValueError("DriveBridge settings action changed")
    source = source.replace(anchor, '''onSettings = { startActivity(Intent(requireContext(), SettingsActivity::class.java)
                .putExtra("drivebridge_simple_settings", true)) },''', 1)
    # Disable only legacy visual work; leave connection observers, permission flows and
    # service state handling unchanged.
    source = source.replace("        HomeWidgets.startListening(requireContext())", "        // DriveBridge has no home widgets.")
    source = source.replace("        HomeWidgets.stopListening()", "        // No widget host started.")
    source = source.replace("        HomeWidgets.releaseViews()", "        // No widget views created.")
    anchor = "        updateLauncherViews()\n        renderHome()\n        startHomeInfo()\n"
    if source.count(anchor) != 1:
        raise ValueError("Legacy home resume anchor changed")
    source = source.replace(anchor, "        renderHome()\n", 1)
    start = source.index("        val palette = homePalette(ctx)\n", source.index("    private fun renderHome() {"))
    end = source.index("        scheduleCardFit(root)\n", start) + len("        scheduleCardFit(root)\n")
    source = source[:start] + '''        val waiting = homeWifiStatus?.isWaitingForHotspot == true
        renderedHotspotWait = waiting
        driveBridgeHome?.render(decision, appSettings, reconnectSecondsLeft,
            ConnectionStageTracker.network.value?.let { networkText(it) }, waiting)
        driveBridgeHome?.bringToFront()
        renderWifiStatus()
        reportBringUpOwner()
''' + source[end:]
    source = source.replace("private val pagesHintCheck = Runnable { maybeShowPagesHint() }",
        "private val pagesHintCheck = Runnable { /* Legacy widget hint disabled. */ }")
    home.write_text(source, encoding="utf-8")


def add_power_diagnostics(root):
    path = root / "app/src/main/java/com/andrerinas/openheadunit/aap/AapService.kt"
    source = path.read_text(encoding="utf-8")
    diag = "com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record"
    anchors = {
        '                    AppLog.i("WakeDetect: POWER_CONNECTED")': 'External power connected',
        '                    AppLog.i("WakeDetect: POWER_DISCONNECTED")': 'External power disconnected',
        '    private fun fireExternalPowerDisconnect() {': 'Power disconnect timer elapsed',
        '    private fun fireExternalPowerScreenOnly() {': 'Power screen-only timer elapsed',
        '                    AppLog.i("AapService: external-power disconnect: power is back; re-arming the wireless bring-up.")': 'Power restored: wireless rearm',
    }
    for anchor, event in anchors.items():
        if source.count(anchor) != 1:
            raise ValueError("Power diagnostic anchor changed: " + anchor)
        source = source.replace(anchor, anchor + '\n        ' + diag + '("' + event + '")', 1)
    path.write_text(source, encoding="utf-8")


def add_compatibility_guidance(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    path = base / "main/HomeFragment.kt"
    source = path.read_text(encoding="utf-8")
    anchor = '        com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("onWifiClicked")'
    if source.count(anchor) != 1:
        raise ValueError("Manual wireless anchor changed")
    source = source.replace(anchor, anchor + '''
        val dbSettings = App.provide(requireContext()).settings
        if (!commManager.isConnected && dbSettings.wifiConnectionMode == WifiLauncherMode.NATIVE &&
            dbSettings.nativeApStrategy == com.andrerinas.openheadunit.connection.wifi.modes.nativeaa.NativeStrategy.WIFI_DIRECT &&
            com.andrerinas.openheadunit.drivebridge.ConnectionProfile.wifiEnabled(requireContext()) == false) {
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Wi-Fi Direct preflight: Wi-Fi disabled")
            androidx.appcompat.app.AlertDialog.Builder(requireContext())
                .setTitle("Attiva il Wi-Fi")
                .setMessage("Wi-Fi Direct richiede il Wi-Fi attivo sul tablet. Attivalo e riprova.")
                .setNegativeButton("Annulla", null)
                .setPositiveButton("Impostazioni Wi-Fi") { _, _ ->
                    try { startActivity(Intent(android.provider.Settings.ACTION_WIFI_SETTINGS)) }
                    catch (_: Exception) {}
                }.show()
            return
        }
''', 1)
    path.write_text(source, encoding="utf-8")


def add_listener_diagnostics(root):
    path = root / "app/src/main/java/com/andrerinas/openheadunit/connection/wifi/modes/nativeaa/NativeAaHandshakeManager.kt"
    source = path.read_text(encoding="utf-8")
    diag = "com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record"
    # Restrict modifications to the Android RFCOMM accept loop; no changes to gate or retry policy.
    start = source.index("    private fun launchAaAcceptLoop(")
    end = source.index("    private fun registerBtStateReceiver()", start)
    loop = source[start:end]
    hooks = {
        "                val server = listenOnAaUuid(adapter)": 'AA RFCOMM listener ready',
        "                            if (serviceName == null) {": 'AA RFCOMM incoming (new peer attempt)',
        "                        val link = BluetoothSocketLink(socket, radioName)": 'AA RFCOMM gate accepted',
        "                        if (refuseWhileBackedOff(link)) continue": 'AA RFCOMM handshake allowed',
        "                        AppLog.e(\"NativeAA: $label error$suffix: ${e.message}\", e)": 'AA RFCOMM listener failed',
    }
    # Log the new peer event inside the existing anti-spam gate, not on every repeated dial.
    for anchor, event in hooks.items():
        if anchor == "                            if (serviceName == null) {":
            insertion = "                            " + diag + '("' + event + '")\n'
            if loop.count(anchor) != 1:
                raise ValueError("AA diagnostic anchor changed: " + anchor)
            loop = loop.replace(anchor, insertion + anchor, 1)
        else:
            if loop.count(anchor) != 1:
                raise ValueError("AA diagnostic anchor changed: " + anchor)
            loop = loop.replace(anchor, anchor + "\n                        " + diag + '("' + event + '")', 1)
    source = source[:start] + loop + source[end:]
    path.write_text(source, encoding="utf-8")


def add_wireless_recovery(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    path = base / "connection/wifi/modes/WifiLauncherNative.kt"
    source = path.read_text(encoding="utf-8")
    anchor = "    private var softApCredentialsProvider: SoftApCredentialsProvider? = null"
    if source.count(anchor) != 1:
        raise ValueError("Recovery launcher anchor changed")
    source = source.replace(anchor, anchor + '''
    private var dbRecoveryJob: kotlinx.coroutines.Job? = null

    /** A single bounded recovery per process or successful wireless session. Never resets a
     * live handoff, changes the transport, cycles Bluetooth or lifts a user cancellation. */
    private fun scheduleDriveBridgeRecovery() {
        dbRecoveryJob?.cancel()
        if (strategy != NativeStrategy.WIFI_DIRECT) return
        val profile = com.andrerinas.openheadunit.drivebridge.ConnectionProfile
        if (!profile.recoveryEnabled(service) ||
            profile.lastNative(service) != NativeStrategy.WIFI_DIRECT) return
        val owner = handshakeManager ?: return
        dbRecoveryJob = service.serviceScope.launch {
            kotlinx.coroutines.delay(100_000L)
            val comm = App.provide(service).commManager
            repeat(8) {
                if (manager.active !== this@WifiLauncherNative || !manager.activeIsStarted ||
                    handshakeManager !== owner || comm.isConnected || comm.isBusy ||
                    owner.hasPhoneOpenedAaChannelThisArming() || manager.cancelledByUser ||
                    service.userExitedAA || service.wirelessPausedForSettings ||
                    SettingsActivity.isForeground || !profile.recoveryEnabled(service) ||
                    profile.wifiEnabled(service) != true ||
                    com.andrerinas.openheadunit.utils.ScreenPower.isInteractive(service) != true ||
                    NativeAaHandshakeManager.transportRoute(service) != ExternalBtTransportPolicy.Route.NORMAL) return@launch
                if (!owner.isAttemptInFlight() && !owner.isMeasuringDaemon() &&
                    owner.unansweredPokeCount() >= 2 &&
                    ConnectionStageTracker.stage.value == ConnectionStage.WAKING_PHONE) {
                    if (!profile.claimRecovery()) return@launch
                    com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Wireless recovery: one guarded Wi-Fi Direct rearm")
                    dbRecoveryJob = null
                    manager.setActiveFromSettings(force = true, userRequested = false)
                    return@launch
                }
                kotlinx.coroutines.delay(5_000L)
            }
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Wireless recovery: no safe idle window")
        }
    }
''', 1)
    anchor = "            handshakeManager?.triggerEarlyWake(service.userExitedAA)"
    if source.count(anchor) != 1:
        raise ValueError("Recovery startup anchor changed")
    source = source.replace(anchor, anchor + "\n            scheduleDriveBridgeRecovery()", 1)
    anchor = "    override fun stop(seq: WifiLauncherStopSequence) {"
    if source.count(anchor) != 1:
        raise ValueError("Recovery cleanup anchor changed")
    source = source.replace(anchor, anchor + "\n        dbRecoveryJob?.cancel()\n        dbRecoveryJob = null", 1)
    path.write_text(source, encoding="utf-8")
    # Keep manual connection gestures from immediately restarting a wake just sent.
    path = base / "main/HomeFragment.kt"
    source = path.read_text(encoding="utf-8")
    anchor = "    private fun onWifiClicked() {"
    if source.count(anchor) != 1:
        raise ValueError("Recovery manual button anchor changed")
    source = source.replace(anchor, "    private var dbLastManualWifiTap = -10_000L\n\n" + anchor, 1)
    anchor = "        if (showsBringUp(HomePrimaryPolicy.Connection.WIFI)) return"
    if source.count(anchor) != 1:
        raise ValueError("Recovery duplicate tap anchor changed")
    source = source.replace(anchor, anchor + '''
        if (!commManager.isConnected && App.provide(requireContext()).settings.wifiConnectionMode == WifiLauncherMode.NATIVE) {
            val now = android.os.SystemClock.elapsedRealtime()
            if (now - dbLastManualWifiTap < 3_000L) {
                com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Wireless: duplicate manual request ignored")
                return
            }
            dbLastManualWifiTap = now
        }
''', 1)
    path.write_text(source, encoding="utf-8")


DEVICE_MODE = r"""package com.andrerinas.openheadunit.drivebridge

import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import com.andrerinas.openheadunit.utils.CarLauncherManager
import com.andrerinas.openheadunit.utils.Settings

/** Optional Home role, not device-owner kiosk mode. Never disables the stock launcher. */
object DriveBridgeDeviceMode {
    fun active(context: Context): Boolean =
        Settings(context).enableCarLauncher || CarLauncherManager.isDefaultLauncher(context)

    fun label(context: Context): String = when {
        CarLauncherManager.isDefaultLauncher(context) -> "Attiva · DriveBridge è la Home"
        CarLauncherManager.isLauncherEnabled(context) -> "Pronta · seleziona DriveBridge come Home"
        else -> "Disattivata · usa Android normalmente"
    }

    private fun toast(context: Context, text: String) {
        Toast.makeText(context, text, Toast.LENGTH_LONG).show()
    }

    private fun launch(context: Context, intent: Intent): Boolean = try {
        context.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        true
    } catch (_: Exception) { false }

    fun openAndroidSettings(context: Context): Boolean {
        if (launch(context, Intent(android.provider.Settings.ACTION_SETTINGS))) return true
        // EMUI 8 may not resolve ACTION_SETTINGS.
        if (launch(context, Intent().setComponent(ComponentName("com.android.settings",
                "com.android.settings.HWSettings")))) return true
        toast(context, "Apri Impostazioni dal menu applicazioni o dalla barra di stato.")
        return false
    }

    fun openHomeSettings(context: Context): Boolean {
        if (launch(context, Intent(android.provider.Settings.ACTION_HOME_SETTINGS))) return true
        toast(context, "Cerca App predefinite → Launcher / Home nelle impostazioni Android.")
        return openAndroidSettings(context)
    }

    fun enable(context: Context): Boolean {
        val settings = Settings(context)
        CarLauncherManager.setLauncherEnabled(context, true)
        if (!CarLauncherManager.isLauncherEnabled(context)) {
            toast(context, "Android non ha consentito l'attivazione del launcher.")
            return false
        }
        settings.enableCarLauncher = true
        settings.commit()
        return true
    }

    fun disable(context: Context): Boolean {
        // Removing the optional alias releases Home; the other launchers are untouched.
        val settings = Settings(context)
        settings.enableCarLauncher = false
        settings.commit()
        CarLauncherManager.setLauncherEnabled(context, false)
        if (CarLauncherManager.isLauncherEnabled(context)) {
            settings.enableCarLauncher = true
            settings.commit()
            toast(context, "Disattivazione non riuscita: cambia Home nelle impostazioni Android.")
            return false
        }
        toast(context, "Modalità dedicata disattivata. Premi Home per scegliere il launcher Android.")
        return true
    }

    fun showApps(context: Context) {
        val pm = context.packageManager
        val query = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        val apps = pm.queryIntentActivities(query, 0)
            .filter { it.activityInfo.exported && it.activityInfo.enabled &&
                it.activityInfo.packageName != context.packageName }
            .distinctBy { it.activityInfo.packageName + "/" + it.activityInfo.name }
            .sortedBy { it.loadLabel(pm).toString().lowercase(java.util.Locale.getDefault()) }
        if (apps.isEmpty()) {
            toast(context, "Nessuna altra applicazione disponibile.")
            return
        }
        val labels = apps.map { it.loadLabel(pm).toString() }.toTypedArray()
        AlertDialog.Builder(context)
            .setTitle("Applicazioni Android · solo da fermo")
            .setItems(labels) { _, index ->
                val info = apps[index].activityInfo
                val intent = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
                    .setComponent(ComponentName(info.packageName, info.name))
                if (!launch(context, intent)) toast(context, "Impossibile aprire l'applicazione.")
            }.setNegativeButton("Chiudi", null).show()
    }
}
"""

def add_device_mode(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    dest = base / "drivebridge"
    (dest / "DriveBridgeDeviceMode.kt").write_text(DEVICE_MODE, encoding="utf-8")
    settings = dest / "DriveBridgeSettings.kt"
    source = settings.read_text(encoding="utf-8")
    anchor = "    private var grantStatus: TextView? = null"
    if source.count(anchor) != 1:
        raise ValueError("Device mode status anchor changed")
    source = source.replace(anchor, "    private var homeModeStatus: TextView? = null\n" + anchor, 1)
    anchor = "            grantStatus?.text = lockGrantLabel()"
    if source.count(anchor) != 1:
        raise ValueError("Device mode focus anchor changed")
    source = source.replace(anchor, "            homeModeStatus?.text = DriveBridgeDeviceMode.label(host)\n" + anchor, 1)
    anchor = '        val connection = section("CONNESSIONE")'
    if source.count(anchor) != 1:
        raise ValueError("Device mode section anchor changed")
    source = source.replace(anchor, '''        val device = section("DRIVEBRIDGE OS")
        homeModeStatus = row(device, "Modalità dispositivo dedicato", DriveBridgeDeviceMode.label(host)) {
            val enabled = DriveBridgeDeviceMode.active(host)
            val dialog = AlertDialog.Builder(host)
                .setTitle("DriveBridge OS")
                .setMessage(if (enabled)
                    "DriveBridge può essere la schermata Home del tablet. Le altre app e il launcher originale restano installati."
                    else "Attiva DriveBridge come candidato Home, poi selezionalo nelle impostazioni di Android. Il firmware non viene modificato.")
                .setNegativeButton("Annulla", null)
                .setPositiveButton(if (enabled) "Scegli Home" else "Attiva e scegli Home") { _, _ ->
                    if (DriveBridgeDeviceMode.enable(host)) {
                        homeModeStatus?.text = DriveBridgeDeviceMode.label(host)
                        host.openSetup { DriveBridgeDeviceMode.openHomeSettings(host) }
                    }
                }
            if (enabled) dialog.setNeutralButton("Disattiva") { _, _ ->
                AlertDialog.Builder(host).setTitle("Torna ad Android")
                    .setMessage("Disattiva la Home di DriveBridge. Nessuna app o impostazione di connessione verrà cancellata.")
                    .setNegativeButton("Annulla", null)
                    .setPositiveButton("Disattiva") { _, _ ->
                        if (DriveBridgeDeviceMode.disable(host)) {
                            homeModeStatus?.text = DriveBridgeDeviceMode.label(host)
                            host.openSetup { DriveBridgeDeviceMode.openHomeSettings(host) }
                        }
                    }.show()
            }
            dialog.show()
        }
        toggle(device, "Schermo intero", "Nasconde le barre Android; scorri dal bordo per mostrarle.",
            settings.fullscreenMode == com.andrerinas.openheadunit.utils.Settings.FullscreenMode.IMMERSIVE) {
            settings.fullscreenMode = if (it) com.andrerinas.openheadunit.utils.Settings.FullscreenMode.IMMERSIVE
                else com.andrerinas.openheadunit.utils.Settings.FullscreenMode.NONE
            host.recreate()
        }
        row(device, "Impostazioni Android", "Wi-Fi, Bluetooth, luminosità, app predefinite") {
            host.openSetup { DriveBridgeDeviceMode.openAndroidSettings(host) }
        }
        device.full(text("Non è una modalità kiosk: le altre app restano accessibili. Dopo un riavvio può essere necessario sbloccare il tablet.", 12f, muted), 8)
''' + anchor, 1)
    # The boot receiver reads device-protected preferences, not only the ordinary store.
    for prop, sync in (("autoStartOnBoot", "syncAutoStartOnBootToDeviceStorage"),
                       ("autoStartOnScreenOn", "syncAutoStartOnScreenOnToDeviceStorage")):
        anchor = "            settings." + prop + " = it"
        if source.count(anchor) != 1:
            raise ValueError("Boot preference anchor changed: " + prop)
        source = source.replace(anchor, anchor + "\n            com.andrerinas.openheadunit.utils.Settings." + sync + "(host, it)", 1)
    settings.write_text(source, encoding="utf-8")
    home = dest / "DriveBridgeHome.kt"
    source = home.read_text(encoding="utf-8")
    anchor = "    private val projection: MaterialButton"
    if source.count(anchor) != 1:
        raise ValueError("Device home field anchor changed")
    source = source.replace(anchor, anchor + "\n    private var deviceAction: MaterialButton? = null", 1)
    anchor = "            footer.addView(button, LinearLayout.LayoutParams(0, -2, 1f)"
    if source.count(anchor) != 1:
        raise ValueError("Device home footer anchor changed")
    source = source.replace(anchor, '''            if (index == items.lastIndex) {
                deviceAction = button
                button.text = if (DriveBridgeDeviceMode.active(context)) "App" else "Esci"
                button.setOnClickListener {
                    if (DriveBridgeDeviceMode.active(context)) DriveBridgeDeviceMode.showApps(context)
                    else onExit()
                }
            }
''' + anchor, 1)
    anchor = "        val active = decision.status == HomePrimaryPolicy.Status.ACTIVE_SESSION"
    if source.count(anchor) != 1:
        raise ValueError("Device home render anchor changed")
    source = source.replace(anchor, '        deviceAction?.text = if (settings.isCarLauncherActive) "App" else "Esci"\n' + anchor, 1)
    home.write_text(source, encoding="utf-8")



def polish_tablet_ui(root):
    res = root / "app/src/main/res"
    icons = {
        "ic_db_settings": "M12,8a4,4 0,1 0,0 8a4,4 0,1 0,0 -8M10,2h4l0.7,2.7 2,1.1 2.7,-0.8 2,3.5 -2,2v2.9l2,2 -2,3.5 -2.7,-0.8 -2,1.1L14,22h-4l-0.7,-2.8 -2,-1.1 -2.7,0.8 -2,-3.5 2,-2v-2.9l-2,-2 2,-3.5 2.7,0.8 2,-1.1z",
        "ic_db_diagnostics": "M3,12h4l3,-7 4,14 3,-7h4",
        "ic_db_update": "M12,3v12M7,10l5,5 5,-5M4,16v4h16v-4",
        "ic_db_apps": "M3,3h7v7H3zM14,3h7v7h-7zM3,14h7v7H3zM14,14h7v7h-7z",
    }
    for name, path in icons.items():
        (res / "drawable" / (name + ".xml")).write_text(
            '<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24">'
            '<path android:fillColor="#00000000" android:strokeColor="#FFA9D6E1" android:strokeWidth="1.7" android:strokeLineCap="round" android:strokeLineJoin="round" android:pathData="' + path + '"/></vector>', encoding="utf-8")
    (res / "drawable/ic_drivebridge_mark.xml").write_text(
        '<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">'
        '<path android:fillColor="#17272E" android:pathData="M24,4h60Q104,4 104,24v60Q104,104 84,104H24Q4,104 4,84V24Q4,4 24,4z"/>'
        '<path android:fillColor="#A9D6E1" android:pathData="M20,30h22c17,0 27,9 27,24s-10,24 -27,24h-22zM32,41v26h10c9,0 15,-4 15,-13s-6,-13 -15,-13z" android:fillType="evenOdd"/>'
        '<path android:strokeColor="#95D8B3" android:strokeWidth="5" android:strokeLineCap="round" android:fillColor="#00000000" android:pathData="M71,39 Q87,54 71,69 M80,29 Q101,54 80,79"/>'
        '</vector>', encoding="utf-8")
    layout = res / "layout/activity_main.xml"
    source = layout.read_text(encoding="utf-8")
    start = source.index('android:id="@+id/splash_overlay"')
    before, splash = source[:start], source[start:]
    for old, new in (('@drawable/splash_logo', '@drawable/ic_drivebridge_mark'),
                     ('android:text="OPEN"', 'android:text="DriveBridge"'),
                     ('android:text="Headunit"', 'android:text="Android Auto"'),
                     ('android:layout_width="160dp"', 'android:layout_width="112dp"'),
                     ('android:layout_height="160dp"', 'android:layout_height="112dp"'),
                     ('android:textAllCaps="true"', 'android:textAllCaps="false"'),
                     ('android:textColor="@color/splash_text_revived"', 'android:textColor="#A9D6E1"')):
        if splash.count(old) != 1:
            raise ValueError("Splash anchor changed: " + old)
        splash = splash.replace(old, new, 1)
    splash = splash.replace('android:layout_marginTop="-4dp"', 'android:layout_marginTop="4dp"', 1)
    # Smaller subtitle only; leave the primary title in place.
    subtitle = splash.index('android:text="Android Auto"')
    splash = splash[:subtitle] + splash[subtitle:].replace('android:textSize="35sp"', 'android:textSize="16sp"', 1)
    layout.write_text(before + splash, encoding="utf-8")



def add_video_telemetry(root):
    # Reuse the decoder's existing five-second throughput window, including its
    # panel-presentation estimate and local decode-latency monitor. No per-frame
    # allocation, polling thread, new codec configuration, or transport changes.
    path = root / "app/src/main/java/com/andrerinas/openheadunit/decoder/video/VideoDecoder.kt"
    source = path.read_text(encoding="utf-8")
    anchor = "        val latency = decodeLatency.report()"
    if source.count(anchor) != 1:
        raise ValueError("Video telemetry anchor changed")
    source = source.replace(anchor, anchor + '''
        com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.recordVideo(
            "${videoSize.width}x${videoSize.height} target=${streamFps}fps " +
                "presented~${presentedFps}fps fed=${fedFps}fps dropped=$dropped skipped=$skipped " +
                "inputWait=${inputWait}ms queueWait=${enqueueWait}ms window=${elapsed}ms " +
                "codec=$currentCodecName backend=" +
                (if (usingBundledSoftwareVideo) "bundled software" else "MediaCodec") +
                (if (latency == null) "" else " $latency")
        )
''', 1)
    path.write_text(source, encoding="utf-8")


STARTUP = r"""package com.andrerinas.openheadunit.drivebridge

import android.app.Activity
import android.app.KeyguardManager
import android.content.Context
import android.view.WindowManager
import com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics
import com.andrerinas.openheadunit.utils.CarLauncherManager

/** Only the chosen Home may request dismissal, and only of a non-secure keyguard.
 * Never changes the device credential, disables keyguard, wakes the panel or uses root. */
class DriveBridgeStartup(private val activity: Activity) {
    private val flag = WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED
    private var ownsFlag = false
    private var generation = 0
    private var pending = false
    private var resumed = false

    private fun manager(): KeyguardManager? = try {
        activity.getSystemService(Context.KEYGUARD_SERVICE) as? KeyguardManager
    } catch (_: Exception) { null }

    private fun eligible(km: KeyguardManager): Boolean = try {
        DriveBridgeDeviceMode.autoDismiss(activity) &&
            CarLauncherManager.isDefaultLauncher(activity) &&
            !km.isKeyguardSecure && !km.isDeviceSecure && !km.isDeviceLocked &&
            km.isKeyguardLocked && !activity.isFinishing && !activity.isDestroyed
    } catch (_: Exception) { false }

    fun prepare() {
        val km = manager() ?: return
        if (!eligible(km)) return
        if ((activity.window.attributes.flags and flag) == 0) {
            activity.window.addFlags(flag)
            ownsFlag = true
        }
    }

    fun resume() {
        resumed = true
        val km = manager() ?: return
        if (!eligible(km)) { clearFlag(); return }
        prepare()
        if (pending) return
        pending = true
        val token = ++generation
        val decor = activity.window.decorView
        fun attempt(retry: Boolean) {
            if (token != generation || !resumed || !eligible(km)) {
                if (token == generation) finish()
                return
            }
            try {
                km.requestDismissKeyguard(activity, object : KeyguardManager.KeyguardDismissCallback() {
                    override fun onDismissSucceeded() {
                        if (token != generation) return
                        DriveBridgeDiagnostics.record("Startup keyguard: dismissed")
                        finish()
                    }
                    override fun onDismissCancelled() {
                        if (token != generation) return
                        DriveBridgeDiagnostics.record("Startup keyguard: cancelled")
                        finish()
                    }
                    override fun onDismissError() {
                        if (token != generation) return
                        if (retry) decor.postDelayed({ attempt(false) }, 450L)
                        else {
                            DriveBridgeDiagnostics.record("Startup keyguard: refused by Android")
                            finish()
                        }
                    }
                })
            } catch (_: Exception) {
                if (token == generation) finish()
            }
        }
        decor.post { attempt(true) }
        decor.postDelayed({ if (token == generation) finish() }, 2500L)
    }

    private fun clearFlag() {
        if (ownsFlag) activity.window.clearFlags(flag)
        ownsFlag = false
    }

    private fun finish() {
        generation++
        pending = false
        clearFlag()
    }

    fun pause() {
        resumed = false
        finish()
    }
}
"""

def add_dedicated_startup(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    dest = base / "drivebridge"
    (dest / "DriveBridgeStartup.kt").write_text(STARTUP, encoding="utf-8")

    def once(source, old, new):
        if source.count(old) != 1:
            raise ValueError("Dedicated startup anchor changed: " + old)
        return source.replace(old, new, 1)

    p = dest / "DriveBridgeDeviceMode.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, "object DriveBridgeDeviceMode {", '''object DriveBridgeDeviceMode {
    fun autoDismiss(context: Context): Boolean =
        context.getSharedPreferences("drivebridge_startup", Context.MODE_PRIVATE)
            .getBoolean("dismiss_swipe", true)

    fun setAutoDismiss(context: Context, enabled: Boolean) {
        context.getSharedPreferences("drivebridge_startup", Context.MODE_PRIVATE)
            .edit().putBoolean("dismiss_swipe", enabled).apply()
    }
''')
    p.write_text(source, encoding="utf-8")
    p = dest / "DriveBridgeSettings.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, '        toggle(device, "Schermo intero",', '''        toggle(device, "Avvio senza scorrimento", "Solo se DriveBridge è la Home e il blocco non ha PIN, sequenza o password. EMUI può rifiutare.", DriveBridgeDeviceMode.autoDismiss(host)) {
            DriveBridgeDeviceMode.setAutoDismiss(host, it)
        }
        toggle(device, "Schermo intero",''')
    source = once(source, '        val performance = section("PRESTAZIONI VIDEO")', '''        val navigation = section("NAVIGAZIONE")
        lateinit var gpsValue: TextView
        fun gpsSummary(): String = if (settings.useGpsForNavigation) "Tablet" else "Smartphone"
        gpsValue = row(navigation, "Sorgente GPS", gpsSummary()) {
            var selected = if (settings.useGpsForNavigation) 1 else 0
            AlertDialog.Builder(host).setTitle("Sorgente GPS")
                .setSingleChoiceItems(arrayOf("Smartphone (consigliato per Huawei T5)", "Tablet"), selected) { _, which -> selected = which }
                .setNegativeButton("Annulla", null)
                .setPositiveButton("Applica") { _, _ ->
                    settings.useGpsForNavigation = selected == 1
                    gpsValue.text = gpsSummary()
                    android.widget.Toast.makeText(host, "GPS salvato: valido dalla prossima connessione", android.widget.Toast.LENGTH_LONG).show()
                }.show()
        }
        navigation.full(text("Se Waze o Maps non trovano il GPS, prova lo smartphone. Non modifica i permessi di localizzazione.", 12f, muted), 8)
        val performance = section("PRESTAZIONI VIDEO")''')
    p.write_text(source, encoding="utf-8")

    for relative, create, resume in (
        ("main/MainActivity.kt", "        applyTurnScreenOn(intent)\n        logLaunchSource()", "        super.onResume()\n        SettingsActivity.onMainScreenResumed()"),
        ("aap/AapProjectionActivity.kt", "        applyShowOverLockScreen()\n        applyTurnScreenOn(intent)", "        applyShowOverLockScreen()\n        refreshLockedInput(\"resume\")"),
    ):
        p = base / relative
        source = p.read_text(encoding="utf-8")
        source = once(source, "    override fun onCreate(savedInstanceState: Bundle?) {", '''    private val dbStartup by lazy {
        com.andrerinas.openheadunit.drivebridge.DriveBridgeStartup(this)
    }

    override fun onCreate(savedInstanceState: Bundle?) {''')
        if relative.startswith("main/"):
            source = once(source, create, "        dbStartup.prepare()\n" + create)
            source = once(source, resume, resume + "\n        dbStartup.resume()")
        else:
            source = once(source, create, "        applyShowOverLockScreen()\n        dbStartup.prepare()\n        applyTurnScreenOn(intent)")
            source = once(source, resume, "        applyShowOverLockScreen()\n        dbStartup.resume()\n        refreshLockedInput(\"resume\")")
        source = once(source, "    override fun onPause() {", "    override fun onPause() {\n        dbStartup.pause()")
        # A reordered projection may receive a new intent without a new Activity.
        anchor = "        super.onNewIntent(intent)"
        source = once(source, anchor, anchor + "\n        dbStartup.prepare()")
        p.write_text(source, encoding="utf-8")

    p = base / "main/MainActivity.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, "            val targetTotalDuration = 1200L", "            val targetTotalDuration = 1800L")
    source = once(source, "            val actualDelay = (targetTotalDuration - elapsedSinceStart).coerceAtLeast(0L)",
        "            val actualDelay = (targetTotalDuration - elapsedSinceStart).coerceAtLeast(0L)")
    source = once(source, "        lifecycleScope.launch(Dispatchers.Main) {\n            if (delayMs > 0) {", '''        val group = overlay as? android.view.ViewGroup
        val content = group?.getChildAt(0) as? android.view.ViewGroup
        if (delayMs >= 450L && overlay.visibility == View.VISIBLE) {
            content?.getChildAt(0)?.let { logo ->
                logo.alpha = 0.45f
                logo.scaleX = 0.86f
                logo.scaleY = 0.86f
                logo.animate().alpha(1f).scaleX(1f).scaleY(1f).setDuration(380L).start()
                ((logo as? android.widget.ImageView)?.drawable as? android.graphics.drawable.Animatable)?.start()
            }
            for (i in 1..2) content?.getChildAt(i)?.let { label ->
                label.alpha = 0f
                label.translationY = 8f * resources.displayMetrics.density
                label.animate().alpha(1f).translationY(0f).setStartDelay(i * 90L).setDuration(280L).start()
            }
        }
        lifecycleScope.launch(Dispatchers.Main) {
            if (delayMs > 0) {''')
    # Preserve the no-splash path when projection is already connected.
    source = once(source, '        } else if (savedInstanceState == null) {\n            val elapsedSinceStart', '        } else if (savedInstanceState == null && !App.provide(this).commManager.isConnected) {\n            val elapsedSinceStart')
    p.write_text(source, encoding="utf-8")

    res = root / "app/src/main/res"
    logo = (res / "drawable/ic_drivebridge_mark.xml").read_text(encoding="utf-8")
    logo = once(logo, '<path android:strokeColor="#95D8B3"', '<path android:name="wireless" android:strokeColor="#95D8B3"')
    (res / "drawable/ic_drivebridge_mark.xml").write_text(logo, encoding="utf-8")
    (res / "animator").mkdir(exist_ok=True)
    (res / "animator/db_wireless_reveal.xml").write_text(
        '<objectAnimator xmlns:android="http://schemas.android.com/apk/res/android" android:propertyName="trimPathEnd" android:valueFrom="0" android:valueTo="1" android:valueType="floatType" android:duration="550" android:startOffset="100"/>', encoding="utf-8")
    (res / "drawable/ic_db_startup_animated.xml").write_text(
        '<animated-vector xmlns:android="http://schemas.android.com/apk/res/android" android:drawable="@drawable/ic_drivebridge_mark"><target android:name="wireless" android:animation="@animator/db_wireless_reveal"/></animated-vector>', encoding="utf-8")
    p = res / "layout/activity_main.xml"
    source = p.read_text(encoding="utf-8")
    source = once(source, 'android:src="@drawable/ic_drivebridge_mark"', 'android:src="@drawable/ic_db_startup_animated"')
    p.write_text(source, encoding="utf-8")
    p = base / "aap/AapService.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, '.setContentTitle("Open Headunit")', '.setContentTitle(getString(R.string.app_name))')
    p.write_text(source, encoding="utf-8")


def add_power_return_intro(root):
    # Reuse the user's existing custom loading video, never bundle their personal file.
    # Only the dedicated Home with car-power mode enabled can raise this optional intro.
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    def once(source, old, new):
        if source.count(old) != 1:
            raise ValueError("Power intro anchor changed: " + old)
        return source.replace(old, new, 1)

    p = base / "drivebridge/DriveBridgeDeviceMode.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, "    fun autoDismiss(context: Context): Boolean =", '''    fun powerIntro(context: Context): Boolean =
        context.getSharedPreferences("drivebridge_startup", Context.MODE_PRIVATE)
            .getBoolean("power_intro", true)

    fun setPowerIntro(context: Context, enabled: Boolean) {
        context.getSharedPreferences("drivebridge_startup", Context.MODE_PRIVATE)
            .edit().putBoolean("power_intro", enabled).apply()
    }

    /** Do not raise a branded activity over a device protected by credentials. */
    fun shouldPlayPowerIntro(context: Context): Boolean = try {
        val settings = Settings(context)
        val km = context.getSystemService(Context.KEYGUARD_SERVICE) as android.app.KeyguardManager
        powerIntro(context) && CarLauncherManager.isDefaultLauncher(context) &&
            settings.externalPowerDisconnect && !km.isKeyguardSecure && !km.isDeviceSecure &&
            !km.isDeviceLocked && settings.loadingScreenMediaType == "video" &&
            settings.loadingScreenMediaPath.isNotEmpty() &&
            java.io.File(settings.loadingScreenMediaPath).isFile
    } catch (_: Exception) { false }

    fun autoDismiss(context: Context): Boolean =''')
    p.write_text(source, encoding="utf-8")

    p = base / "drivebridge/DriveBridgeSettings.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, '        lateinit var delayValue: TextView\n        delayValue = row(power, "Ritardo standby"', '''        toggle(power, "Animazione al ritorno della corrente", "Riproduce una volta il video già scelto nella schermata di caricamento. Android Auto non aspetta la fine del filmato.", DriveBridgeDeviceMode.powerIntro(host)) {
            DriveBridgeDeviceMode.setPowerIntro(host, it)
        }
        lateinit var delayValue: TextView
        delayValue = row(power, "Ritardo standby"''')
    p.write_text(source, encoding="utf-8")

    p = base / "aap/AapService.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, '        val raise = ScreenOnRaisePolicy.decide(\n            Build.VERSION.SDK_INT, ScreenPower.isInteractive(this), keyguard, commManager.isConnected\n        )', '''        val dbPowerIntro = source == "external power back" && !commManager.isConnected &&
            com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.shouldPlayPowerIntro(this)
        val raise = if (dbPowerIntro) ScreenOnRaise.HOME else ScreenOnRaisePolicy.decide(
            Build.VERSION.SDK_INT, ScreenPower.isInteractive(this), keyguard, commManager.isConnected
        )''')
    source = once(source, "                putExtra(MainActivity.EXTRA_TURN_SCREEN_ON, true)\n            }\n            ScreenOnRaise.PROJECTION", '''                putExtra(MainActivity.EXTRA_TURN_SCREEN_ON, true)
                if (dbPowerIntro) putExtra(MainActivity.EXTRA_LAUNCH_SOURCE, MainActivity.LAUNCH_SOURCE_POWER_INTRO)
            }
            ScreenOnRaise.PROJECTION''')
    # A real return owed to an automatic power-off may need to show the intro even when
    # the system already woke its panel. Never raise it for unrelated charger events.
    source = once(source, "            ExternalPowerStep.REARM -> {\n                userExitedAA = false", '''            ExternalPowerStep.REARM -> {
                if (ExternalPowerStep.SCREEN_ON !in plan &&
                    com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.shouldPlayPowerIntro(this) &&
                    !commManager.isConnected) {
                    turnScreenOn("external power back")
                }
                userExitedAA = false''')
    p.write_text(source, encoding="utf-8")

    p = base / "main/MainActivity.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, '        const val LAUNCH_SOURCE_BLUETOOTH = "Bluetooth auto-start"', '''        const val LAUNCH_SOURCE_POWER_INTRO = "DriveBridge power return"
        @Volatile private var dbPowerIntroActive = false
        @Volatile private var dbPowerIntroPlayedAt = -1L

        // Transfer only a short-lived, successfully started intro to the projection.
        // Consume once so a later normal connection still uses the user's loading video.
        fun consumePowerIntro(): Boolean {
            val stamp = dbPowerIntroPlayedAt
            dbPowerIntroPlayedAt = -1L
            val age = SystemClock.elapsedRealtime() - stamp
            return stamp >= 0L && age in 0L..45_000L
        }

        const val LAUNCH_SOURCE_BLUETOOTH = "Bluetooth auto-start"''')
    source = once(source, '"Boot auto-start", "USB auto-start", "WiFi auto-start", LAUNCH_SOURCE_BLUETOOTH',
        '"Boot auto-start", "USB auto-start", "WiFi auto-start", LAUNCH_SOURCE_BLUETOOTH, LAUNCH_SOURCE_POWER_INTRO')
    source = once(source, '        } else if (launchSource == LAUNCH_SOURCE_BLUETOOTH) {',
        '        } else if (launchSource == LAUNCH_SOURCE_BLUETOOTH || launchSource == LAUNCH_SOURCE_POWER_INTRO) {')
    source = once(source, "    private fun handleLaunchIntent(intent: Intent?) {\n        if (intent == null) return", '''    private fun handleLaunchIntent(intent: Intent?) {
        if (intent == null) return
        if (intent.getStringExtra(EXTRA_LAUNCH_SOURCE) == LAUNCH_SOURCE_POWER_INTRO) {
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power intro: Home received request")
            // Dedicated mode: keep screen black (no app UI) while waiting for AA.
            if (!App.provide(this).commManager.isConnected) {
                waitingAfterPowerIntro = true
                updatePowerWaitCover()
            }
            // The service owns the reconnection. This indicator only covers the waiting period.
            if (!App.provide(this).commManager.isConnected &&
                com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.shouldPlayPowerIntro(this)) {
                if (!dbPowerIntroActive) {
                    dbPowerIntroActive = true
                    dbPowerIntroPlayedAt = -1L
                    if (autoConnectInProgress) {
                        autoConnectMode = ConnectionUiMode.OVERLAY
                        hideAutoConnectPill()
                        showAutoConnectUi()
                    } else {
                        beginAutoConnect(LAUNCH_SOURCE_POWER_INTRO, ConnectionUiMode.OVERLAY)
                    }
                    if (!autoConnectInProgress) dbPowerIntroActive = false
                }
            }
            intent.removeExtra(EXTRA_LAUNCH_SOURCE)
            return
        }''')
    source = once(source, '        if (mediaPath.isEmpty() || mediaType.isEmpty()) {',
        '''        if (dbPowerIntroActive && dbPowerIntroPlayedAt >= 0L) {
            // The overlay can return after an Activity stop/recreate. Never replay this intro.
            defaultContent?.visibility = View.VISIBLE
            customTextOverlay?.visibility = View.GONE
            customImage?.visibility = View.GONE
            customVideo?.visibility = View.GONE
            overlay?.setBackgroundColor(Color.BLACK)
            return
        }

        if (mediaPath.isEmpty() || mediaType.isEmpty()) {''')
    source = once(source, "                        mp.isLooping = settings.loadingScreenLoopVideo",
        '''                        mp.isLooping = !dbPowerIntroActive && settings.loadingScreenLoopVideo
                        if (dbPowerIntroActive) {
                            dbPowerIntroPlayedAt = SystemClock.elapsedRealtime()
                            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power intro: playing configured video")
                        }''')
    source = once(source, "                    customVideo?.setOnErrorListener { _, _, _ ->", '''                    customVideo?.setOnCompletionListener {
                        if (dbPowerIntroActive) {
                            customVideo.visibility = View.GONE
                            customTextOverlay?.visibility = View.GONE
                            defaultContent?.visibility = View.VISIBLE
                            overlay?.setBackgroundColor(Color.BLACK)
                            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power intro: completed; waiting for projection")
                        }
                    }
                    customVideo?.setOnErrorListener { _, _, _ ->''')
    source = once(source, "    private fun endAutoConnect(success: Boolean) {\n        autoConnectWatchdog?.cancel()",
        '''    private fun endAutoConnect(success: Boolean) {
        if (!success && dbPowerIntroActive) dbPowerIntroPlayedAt = -1L
        dbPowerIntroActive = false
        autoConnectWatchdog?.cancel()''')
    p.write_text(source, encoding="utf-8")

    p = base / "aap/AapProjectionActivity.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, '        val mediaPath = settings.loadingScreenMediaPath\n        val mediaType = settings.loadingScreenMediaType',
        '''        // The power-return video has already played in Home. Do not start a second
        // MediaCodec for it during projection bring-up on the old tablet.
        if (MainActivity.consumePowerIntro()) return
        val mediaPath = settings.loadingScreenMediaPath
        val mediaType = settings.loadingScreenMediaType''')
    p.write_text(source, encoding="utf-8")


def improve_power_intro_trigger(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    def once(source, old, new):
        if source.count(old) != 1:
            raise ValueError("Power intro recovery anchor changed: " + old)
        return source.replace(old, new, 1)

    p = base / "drivebridge/DriveBridgeDeviceMode.kt"
    source = p.read_text(encoding="utf-8")
    start = source.index("    fun shouldPlayPowerIntro(context: Context): Boolean = try {")
    end = source.index("    fun autoDismiss(", start)
    source = source[:start] + '''    fun powerIntroBlocker(context: Context): String? = try {
        val settings = Settings(context)
        val km = context.getSystemService(Context.KEYGUARD_SERVICE) as android.app.KeyguardManager
        when {
            !powerIntro(context) -> "option off"
            !settings.externalPowerDisconnect -> "car power mode off"
            !settings.enableCarLauncher && !CarLauncherManager.isDefaultLauncher(context) -> "dedicated mode off"
            km.isKeyguardSecure || km.isDeviceSecure || km.isDeviceLocked -> "secure lock or authentication required"
            settings.loadingScreenMediaType != "video" -> "no custom video selected"
            !java.io.File(settings.loadingScreenMediaPath).isFile -> "video missing"
            else -> null
        }
    } catch (_: Exception) { "system state unavailable" }

    fun shouldPlayPowerIntro(context: Context): Boolean = powerIntroBlocker(context) == null

''' + source[end:]
    p.write_text(source, encoding="utf-8")

    p = base / "aap/AapService.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, "    private var lastWakeHandledTimestamp = 0L", '''    private var dbPowerLostAt = -1L
    private var dbPowerIntroReturnAt = -1L
    private var lastWakeHandledTimestamp = 0L''')
    source = once(source, '                    AppLog.i("WakeDetect: POWER_DISCONNECTED")', '''                    com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power: disconnected")
                    dbPowerLostAt = SystemClock.elapsedRealtime()
                    AppLog.i("WakeDetect: POWER_DISCONNECTED")''')
    source = once(source, '                    AppLog.i("WakeDetect: POWER_CONNECTED")', '''                    com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power: connected")
                    val dbLostAt = dbPowerLostAt
                    dbPowerLostAt = -1L
                    val dbSettings = App.provide(this@AapService).settings
                    val dbNow = SystemClock.elapsedRealtime()
                    val dbParked = dbLostAt >= 0L && dbNow - dbLostAt >=
                        ExternalPowerDisconnectPolicy.delayMs(dbSettings.externalPowerDisconnectDelaySeconds)
                    val dbBlocker = com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.powerIntroBlocker(this@AapService)
                    com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record(
                        "Power intro: parked=$dbParked, connected=" + commManager.isConnected +
                            ", eligibility=" + (dbBlocker ?: "ready"))
                    // Preserve the original session-return policy. The visual request is
                    // independent of its volatile screen-off and session-ended flags.
                    if (dbParked && dbBlocker == null && !commManager.isConnected &&
                        !SettingsActivity.isVisible) {
                        dbPowerIntroReturnAt = dbNow
                    }
                    AppLog.i("WakeDetect: POWER_CONNECTED")''')
    source = once(source, "                    onExternalPowerBack()\n                }\n                Intent.ACTION_POWER_DISCONNECTED", '''                    onExternalPowerBack()
                    if (dbPowerIntroReturnAt >= 0L && !commManager.isConnected &&
                        !SettingsActivity.isVisible) {
                        // Only the visual path: do not restart an already arming wireless stack.
                        turnScreenOn("external power back")
                    }
                    dbPowerIntroReturnAt = -1L
                }
                Intent.ACTION_POWER_DISCONNECTED''')
    source = once(source, '        val raise = if (dbPowerIntro) ScreenOnRaise.HOME else ScreenOnRaisePolicy.decide(', '''        val dbNow = SystemClock.elapsedRealtime()
        if (dbPowerIntro) {
            // A normal return and the fallback can both ask; launch once.
            if (dbLastIntroLaunch >= 0L && dbNow - dbLastIntroLaunch < 2500L) return
            dbLastIntroLaunch = dbNow
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power intro: requesting Home")
            // Dedicated mode: launch FIAT splash directly (never flash MainActivity home).
            MainActivity.waitingAfterPowerIntro = true
            if (!dbPowerSequenceActive()) {
                dbSequenceToken = SystemClock.elapsedRealtime()
                dbSequenceWirelessPending = false
                dbSequenceVideoDone = false
                dbSequenceMinimum = 0L
            }
            if (source == "external power back") dbStartCheckedWake() else ScreenPower.wakeBriefly(this)
            dbStartTimedIntro()
            return
        } else if (source == "external power back") {
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record(
                "Power intro: normal wake; " +
                    (com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.powerIntroBlocker(this) ?: "projection active"))
        }
        val raise = if (dbPowerIntro) ScreenOnRaise.HOME else ScreenOnRaisePolicy.decide(''')
    source = once(source, "    private var dbPowerLostAt = -1L", "    private var dbLastIntroLaunch = -1L\n    private var dbPowerLostAt = -1L")
    p.write_text(source, encoding="utf-8")

    p = base / "main/MainActivity.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, '        if (intent.getStringExtra(EXTRA_LAUNCH_SOURCE) == LAUNCH_SOURCE_POWER_INTRO) {', '''        if (intent.getStringExtra(EXTRA_LAUNCH_SOURCE) == LAUNCH_SOURCE_POWER_INTRO) {
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power intro: Home received request")''')
    # Android 8.0 has the legacy TURN_SCREEN_ON window flag instead of the API 27 method.
    # This is scoped to the explicit, non-secure power intro and released on pause.
    source = once(source, '    private fun applyTurnScreenOn(launchIntent: Intent?) {', '''    private var dbOwnWakeFlag = false

    @Suppress("DEPRECATION")
    private fun applyTurnScreenOn(launchIntent: Intent?) {
        if (Build.VERSION.SDK_INT == Build.VERSION_CODES.O &&
            launchIntent?.getStringExtra(EXTRA_LAUNCH_SOURCE) == LAUNCH_SOURCE_POWER_INTRO &&
            com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.shouldPlayPowerIntro(this)) {
            val flag = android.view.WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON
            if (window.attributes.flags and flag == 0) {
                window.addFlags(flag)
                dbOwnWakeFlag = true
            }
        }''')
    source = once(source, "        dbStartup.pause()\n        super.onPause()", '''        dbStartup.pause()
        if (dbOwnWakeFlag) {
            @Suppress("DEPRECATION")
            window.clearFlags(android.view.WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON)
            dbOwnWakeFlag = false
        }
        super.onPause()''')
    # Keep diagnostic evidence for a skipped request as well as a started video.
    source = once(source, '            intent.removeExtra(EXTRA_LAUNCH_SOURCE)\n            return\n        }', '''            if (!dbPowerIntroActive) {
                com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record(
                    "Power intro: Home skipped; " +
                        (com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.powerIntroBlocker(this)
                            ?: "connection already active"))
            }
            intent.removeExtra(EXTRA_LAUNCH_SOURCE)
            return
        }''')
    p.write_text(source, encoding="utf-8")


def add_delayed_power_wake(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    def once(source, old, new):
        if source.count(old) != 1:
            raise ValueError("Delayed wake anchor changed: " + old)
        return source.replace(old, new, 1)

    p = base / "drivebridge/DriveBridgeDeviceMode.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, "    fun powerIntro(context: Context): Boolean =", '''    private val wakeDelays = intArrayOf(0, 3, 5, 10, 15)

    fun wakeDelay(context: Context): Int {
        val value = context.getSharedPreferences("drivebridge_startup", Context.MODE_PRIVATE)
            .getInt("wake_delay_seconds", 5)
        return if (value in wakeDelays) value else 5
    }

    fun setWakeDelay(context: Context, value: Int) {
        if (value !in wakeDelays) return
        context.getSharedPreferences("drivebridge_startup", Context.MODE_PRIVATE)
            .edit().putInt("wake_delay_seconds", value).apply()
    }

    fun canDelayWake(context: Context): Boolean = try {
        val km = context.getSystemService(Context.KEYGUARD_SERVICE) as android.app.KeyguardManager
        Settings(context).externalPowerDisconnect &&
            (Settings(context).enableCarLauncher || CarLauncherManager.isDefaultLauncher(context)) &&
            !km.isKeyguardSecure && !km.isDeviceSecure && !km.isDeviceLocked &&
            com.andrerinas.openheadunit.utils.ScreenPower.hasLockGrant(context)
    } catch (_: Exception) { false }

    fun powerIntro(context: Context): Boolean =''')
    p.write_text(source, encoding="utf-8")

    p = base / "drivebridge/DriveBridgeSettings.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, '        lateinit var delayValue: TextView\n        delayValue = row(power, "Ritardo standby"', '''        lateinit var wakeDelayValue: TextView
        fun wakeDelayLabel(): String {
            val seconds = DriveBridgeDeviceMode.wakeDelay(host)
            return if (seconds == 0) "Immediato" else "$seconds secondi"
        }
        wakeDelayValue = row(power, "Ritardo risveglio display", wakeDelayLabel()) {
            val options = intArrayOf(0, 3, 5, 10, 15)
            val labels = options.map { if (it == 0) "Immediato" else "$it secondi" }.toTypedArray()
            var selected = options.indexOf(DriveBridgeDeviceMode.wakeDelay(host)).coerceAtLeast(0)
            AlertDialog.Builder(host).setTitle("Ritardo risveglio display")
                .setSingleChoiceItems(labels, selected) { _, which -> selected = which }
                .setNegativeButton("Annulla", null)
                .setPositiveButton("Applica") { _, _ ->
                    DriveBridgeDeviceMode.setWakeDelay(host, options[selected])
                    wakeDelayValue.text = wakeDelayLabel()
                }.show()
        }
        power.full(text("Prova a lasciare il display spento al ritorno della corrente. Richiede autorizzazione blocco schermo e nessun PIN. Se la proiezione è già attiva, non viene interrotta. EMUI può comunque mostrare la ricarica.", 12f, muted), 8)
        lateinit var delayValue: TextView
        delayValue = row(power, "Ritardo standby"''')
    p.write_text(source, encoding="utf-8")

    p = base / "aap/AapService.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, "    private var dbLastIntroLaunch = -1L", '''    private var dbDisplayWakeJob: Job? = null
    private var dbDisplayWakeUntil = 0L
    private var dbDisplayRelockAttempted = false

    private fun dbDisplayWakePending(): Boolean =
        dbDisplayWakeUntil > SystemClock.elapsedRealtime()

    private fun cancelDbDisplayWake() {
        dbDisplayWakeUntil = 0L
        dbDisplayWakeJob?.cancel()
        dbDisplayWakeJob = null
    }

    // One best-effort re-lock per charger return. Never repeatedly fight the power
    // button or interfere with a live / forming projection.
    private fun dbTryKeepDisplayDark() {
        if (!dbDisplayWakePending() || dbDisplayRelockAttempted ||
            isSessionUpOrForming() || SettingsActivity.isVisible ||
            !com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.canDelayWake(this) ||
            ScreenPower.isInteractive(this) != true) return
        dbDisplayRelockAttempted = true
        val off = ScreenPower.turnOff(this)
        com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power display: re-lock result=$off")
    }

    private fun dbBeginDisplayWakeDelay(parked: Boolean) {
        val seconds = com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.wakeDelay(this)
        if (!parked || isSessionUpOrForming() ||
            SettingsActivity.isVisible ||
            !com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.canDelayWake(this)) return
        val introNow = com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.shouldPlayPowerIntro(this) &&
            !commManager.isConnected
        if (seconds <= 0 || introNow) {
            // Dedicated mode: start splash immediately on power connect (no delay, no app-home flash).
            if (introNow) {
                val dbNow = SystemClock.elapsedRealtime()
                if (dbLastIntroLaunch >= 0L && dbNow - dbLastIntroLaunch < 2500L) return
                dbLastIntroLaunch = dbNow
                cancelDbDisplayWake()
                dbDisplayRelockAttempted = false
                dbSequenceToken = dbNow
                dbSequenceWirelessPending = false
                dbSequenceVideoDone = false
                dbSequenceMinimum = 0L
                com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power display: immediate intro on power connect")
                dbStartTimedIntro()
            }
            return
        }
        cancelDbDisplayWake()
        dbDisplayRelockAttempted = false
        val duration = seconds * 1000L
        dbDisplayWakeUntil = SystemClock.elapsedRealtime() + duration
        com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power display: delaying wake by ${seconds}s")
        dbDisplayWakeJob = serviceScope.launch {
            val hold = holdCpuFor(duration + 2000L)
            try {
                while (dbDisplayWakePending()) {
                    delay(minOf(250L, (dbDisplayWakeUntil - SystemClock.elapsedRealtime()).coerceAtLeast(1L)))
                }
                dbDisplayWakeUntil = 0L
                dbDisplayWakeJob = null
                if (isExternalPowerPresent() &&
                    App.provide(this@AapService).settings.externalPowerDisconnect &&
                    !SettingsActivity.isVisible) {
                    com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power display: delay elapsed")
                    turnScreenOn("external power back")
                }
            } finally {
                if (hold?.isHeld == true) hold.release()
            }
        }
        dbTryKeepDisplayDark()
    }

    private var dbLastIntroLaunch = -1L''')
    # Start visual hold before the original return handler, but after resetting the
    # inferred ACC-loss timestamp. Session rearm itself stays unchanged.
    source = once(source, '                    powerDisconnectedTimestamp = 0L\n                    // On some head units, power connected', '''                    powerDisconnectedTimestamp = 0L
                    dbBeginDisplayWakeDelay(dbParked || externalPowerTurnedScreenOff)
                    // On some head units, power connected''')
    source = once(source, '                    dbPowerLostAt = SystemClock.elapsedRealtime()\n                    AppLog.i("WakeDetect: POWER_DISCONNECTED")', '''                    cancelDbDisplayWake()
                    dbPowerLostAt = SystemClock.elapsedRealtime()
                    AppLog.i("WakeDetect: POWER_DISCONNECTED")''')
    # Suppress just the normal screen-on-triggered UI during the short hold.
    # Keep the wake detector and reconnection policy intact.
    source = once(source, '                    if (settings.autoStartOnScreenOn) {\n                        AppLog.i("WakeDetect: start-on-screen-on enabled, triggering auto-start")', '''                    if (dbDisplayWakePending() && !isSessionUpOrForming()) {
                        dbTryKeepDisplayDark()
                    } else if (settings.autoStartOnScreenOn) {
                        AppLog.i("WakeDetect: start-on-screen-on enabled, triggering auto-start")''')
    source = once(source, '    internal fun turnScreenOn(source: String) {', '''    internal fun turnScreenOn(source: String) {
        if (source == "external power back" && dbDisplayWakePending()) {
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power display: wake deferred")
            return
        }''')
    # An already available projection takes priority over an artificial wait.
    # Cancel the hold rather than launch Home over a ready Android Auto session.
    source = once(source, '    private fun launchAapProjectionActivity(allowNotificationFallback: Boolean = true): Boolean {', '''    private fun launchAapProjectionActivity(allowNotificationFallback: Boolean = true): Boolean {
        if (dbDisplayWakePending() && commManager.isConnected) {
            cancelDbDisplayWake()
            ScreenPower.wakeBriefly(this)
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power display: projection ready; releasing delay early")
        }''')
    source = once(source, '    override fun onDestroy() {', '''    override fun onDestroy() {
        cancelDbDisplayWake()''')
    p.write_text(source, encoding="utf-8")


def repair_api26_display_wake(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    def once(source, old, new):
        if source.count(old) != 1:
            raise ValueError("API26 wake repair anchor changed: " + old)
        return source.replace(old, new, 1)

    p = base / "drivebridge/DriveBridgeDeviceMode.kt"
    source = p.read_text(encoding="utf-8")
    # Fix immediate wake first. Delayed wake remains an opt-in experiment.
    source = once(source, '.getInt("wake_delay_seconds", 5)', '.getInt("wake_delay_seconds", 0)')
    source = once(source, "return if (value in wakeDelays) value else 5", "return if (value in wakeDelays) value else 0")
    p.write_text(source, encoding="utf-8")

    p = base / "utils/ScreenPower.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, "    /** A two-second bright wake lock", '''    /** Physical display state as well as PowerManager's interactive state. */
    fun panelOn(context: Context): Boolean? = try {
        val dm = context.getSystemService(Context.DISPLAY_SERVICE) as android.hardware.display.DisplayManager
        dm.getDisplay(android.view.Display.DEFAULT_DISPLAY)?.state?.let { it == android.view.Display.STATE_ON }
    } catch (_: Exception) { null }

    /** Bounded legacy wake request for the Android 8.0 car tablet. No keyguard bypass. */
    @Suppress("DEPRECATION")
    fun wakeForCarReturn(context: Context): Boolean = try {
        val pm = context.getSystemService(Context.POWER_SERVICE) as PowerManager
        val flags = PowerManager.SCREEN_BRIGHT_WAKE_LOCK or
            PowerManager.ACQUIRE_CAUSES_WAKEUP or PowerManager.ON_AFTER_RELEASE
        pm.newWakeLock(flags, "DriveBridge::CarReturn").apply {
            setReferenceCounted(false)
            acquire(6000L)
        }
        true
    } catch (e: Exception) {
        AppLog.w("DriveBridge: car-return wake refused: " + e.message)
        com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power wake: wake lock refused: " + e.javaClass.simpleName)
        false
    }

    /** A two-second bright wake lock''')
    p.write_text(source, encoding="utf-8")

    p = base / "aap/AapService.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, "    private var dbDisplayWakeJob: Job? = null", '''    private var dbWakeCheckJob: Job? = null
    private var dbWakeWindowUntil = 0L

    private fun dbCarWakeAllowed(): Boolean =
        Build.VERSION.SDK_INT == Build.VERSION_CODES.O &&
            com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.canDelayWake(this)

    private fun dbStartCheckedWake() {
        if (!dbCarWakeAllowed() || !isExternalPowerPresent() || SettingsActivity.isVisible) {
            ScreenPower.wakeBriefly(this)
            return
        }
        if (dbWakeCheckJob?.isActive == true) return
        dbWakeWindowUntil = SystemClock.elapsedRealtime() + 20_000L
        val accepted = ScreenPower.wakeForCarReturn(this)
        com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record(
            "Power wake: requested=$accepted interactive=" + ScreenPower.isInteractive(this) +
                " panel=" + ScreenPower.panelOn(this))
        dbWakeCheckJob = serviceScope.launch {
            val hold = holdCpuFor(6500L)
            try {
                for (waitMs in listOf(600L, 1400L, 1800L)) {
                    delay(waitMs)
                    if (!isExternalPowerPresent() || !dbCarWakeAllowed() || SettingsActivity.isVisible) break
                    val interactive = ScreenPower.isInteractive(this@AapService)
                    val panel = ScreenPower.panelOn(this@AapService)
                    com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record(
                        "Power wake: interactive=$interactive panel=$panel")
                    if (interactive == true && panel != false) break
                    ScreenPower.wakeForCarReturn(this@AapService)
                }
            } finally {
                if (hold?.isHeld == true) hold.release()
            }
        }
    }

    private var dbDisplayWakeJob: Job? = null''')
    source = once(source, "                    cancelDbDisplayWake()\n                    dbPowerLostAt", '''                    cancelDbDisplayWake()
                    dbWakeCheckJob?.cancel()
                    dbWakeCheckJob = null
                    dbWakeWindowUntil = 0L
                    dbPowerLostAt''')
    source = once(source, "    override fun onDestroy() {\n        cancelDbDisplayWake()", '''    override fun onDestroy() {
        cancelDbDisplayWake()
        dbWakeCheckJob?.cancel()
        dbWakeWindowUntil = 0L''')
    source = once(source, '''        ScreenPower.wakeBriefly(this)
        val intent = when (raise)''', '''        if (source == "external power back") dbStartCheckedWake()
        else ScreenPower.wakeBriefly(this)
        val intent = when (raise)''')
    source = once(source, '''        val raise = if (dbPowerIntro) ScreenOnRaise.HOME else ScreenOnRaisePolicy.decide(''', '''        val dbLegacyDark = source == "external power back" && dbCarWakeAllowed() &&
            (ScreenPower.isInteractive(this) == false || ScreenPower.panelOn(this) == false)
        val raise = if (dbLegacyDark && commManager.isConnected) ScreenOnRaise.PROJECTION
            else if (dbPowerIntro || dbLegacyDark) ScreenOnRaise.HOME else ScreenOnRaisePolicy.decide(''')
    source = once(source, '''            cancelDbDisplayWake()
            ScreenPower.wakeBriefly(this)
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power display: projection ready; releasing delay early")''', '''            cancelDbDisplayWake()
            dbStartCheckedWake()
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power display: projection ready; releasing delay early")''')
    # A connection which completes during a power wake may arrive by the normal
    # projection route; pass the wake intent there too, without changing networking.
    source = once(source, '''        val intent = AapProjectionActivity.intent(this).apply {
            putExtra(AapProjectionActivity.EXTRA_FOCUS, true)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_REORDER_TO_FRONT)
        }''', '''        val intent = AapProjectionActivity.intent(this).apply {
            putExtra(AapProjectionActivity.EXTRA_FOCUS, true)
            if (dbWakeWindowUntil > SystemClock.elapsedRealtime() && dbCarWakeAllowed() &&
                isExternalPowerPresent()) {
                putExtra(AapProjectionActivity.EXTRA_TURN_SCREEN_ON, true)
            }
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_REORDER_TO_FRONT)
        }''')
    p.write_text(source, encoding="utf-8")

    p = base / "main/MainActivity.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, '''            launchIntent?.getStringExtra(EXTRA_LAUNCH_SOURCE) == LAUNCH_SOURCE_POWER_INTRO &&
            com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.shouldPlayPowerIntro(this)) {''', '''            launchIntent?.getBooleanExtra(EXTRA_TURN_SCREEN_ON, false) == true &&
            com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.canDelayWake(this)) {''')
    p.write_text(source, encoding="utf-8")

    p = base / "aap/AapProjectionActivity.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, "    private fun applyTurnScreenOn(launchIntent: Intent?) {", '''    private var dbOwnProjectionWakeFlag = false

    @Suppress("DEPRECATION")
    private fun applyTurnScreenOn(launchIntent: Intent?) {
        if (Build.VERSION.SDK_INT == Build.VERSION_CODES.O &&
            launchIntent?.getBooleanExtra(EXTRA_TURN_SCREEN_ON, false) == true &&
            com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.canDelayWake(this)) {
            val flag = android.view.WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON
            if (window.attributes.flags and flag == 0) {
                window.addFlags(flag)
                dbOwnProjectionWakeFlag = true
            }
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power wake: API26 projection flag applied")
        }''')
    source = once(source, "        dbStartup.pause()\n        clearTwoFingerTracking()", '''        dbStartup.pause()
        if (dbOwnProjectionWakeFlag) {
            @Suppress("DEPRECATION")
            window.clearFlags(android.view.WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON)
            dbOwnProjectionWakeFlag = false
        }
        clearTwoFingerTracking()''')
    p.write_text(source, encoding="utf-8")


def add_timed_power_sequence(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    def once(source, old, new):
        if source.count(old) != 1:
            raise ValueError("Timed power sequence anchor changed: " + old)
        return source.replace(old, new, 1)

    # A separate, non-exported window can become visible over a non-secure
    # keyguard without depending on Home's connection or loading lifecycle.
    (base / "drivebridge/DriveBridgePowerIntroActivity.kt").write_text(r'''package com.andrerinas.openheadunit.drivebridge

import android.app.Activity
import android.app.KeyguardManager
import android.content.Context
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.SurfaceTexture
import android.media.MediaPlayer
import android.os.Bundle
import android.view.Gravity
import android.view.Surface
import android.view.TextureView
import android.view.View
import android.view.WindowManager
import android.widget.FrameLayout
import com.andrerinas.openheadunit.aap.AapService
import com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics
import com.andrerinas.openheadunit.main.MainActivity
import com.andrerinas.openheadunit.utils.Settings
import java.lang.ref.WeakReference

/** The clip is composed inside our window rather than in a separate SurfaceView layer. */
class DriveBridgePowerIntroActivity : Activity() {
    private var texture: TextureView? = null
    private var output: Surface? = null
    private var player: MediaPlayer? = null
    private var signalled = false
    private var token = -1L
    private var resumed = false
    private var prepared = false
    private var started = false
    private var frameReported = false
    private var dismissAttempts = 0

    private fun active(): Boolean =
        AapService.instance?.dbPowerSequenceActive(token) == true && !isFinishing && !isDestroyed

    private fun keyguard(): KeyguardManager =
        getSystemService(Context.KEYGUARD_SERVICE) as KeyguardManager

    private fun logState(event: String) {
        val km = keyguard()
        DriveBridgeDiagnostics.record("Timed intro: $event focus=" + hasWindowFocus() +
            " resumed=$resumed locked=" + km.isKeyguardLocked +
            " secure=" + km.isDeviceSecure)
    }

    @Suppress("DEPRECATION")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        token = intent.getLongExtra("sequence_token", -1L)
        if (!active() || !DriveBridgeDeviceMode.shouldPlayPowerIntro(this)) {
            signalEnd()
            finish()
            return
        }
        current = WeakReference(this)
        // Eligibility has already excluded all credential-protected keyguards.
        window.addFlags(WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED or
            WindowManager.LayoutParams.FLAG_DISMISS_KEYGUARD or
            WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON or
            WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON or
            WindowManager.LayoutParams.FLAG_FULLSCREEN)
        window.setBackgroundDrawableResource(android.R.color.black)
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or
            View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
            View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN or View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION or
            View.SYSTEM_UI_FLAG_LAYOUT_STABLE
        val root = FrameLayout(this).apply { setBackgroundColor(Color.BLACK) }
        val view = TextureView(this).apply { isOpaque = true }
        texture = view
        view.surfaceTextureListener = object : TextureView.SurfaceTextureListener {
            override fun onSurfaceTextureAvailable(st: SurfaceTexture, w: Int, h: Int) {
                if (!active() || signalled) return
                preparePlayer(st)
            }
            override fun onSurfaceTextureSizeChanged(st: SurfaceTexture, w: Int, h: Int) {
                fitVideo()
            }
            override fun onSurfaceTextureUpdated(st: SurfaceTexture) {
                if (started && !frameReported) {
                    frameReported = true
                    MainActivity.markTimedPowerIntro()
                    logState("texture received first frame")
                }
            }
            override fun onSurfaceTextureDestroyed(st: SurfaceTexture): Boolean {
                logState("texture destroyed")
                releasePlayer()
                return true
            }
        }
        root.addView(view, FrameLayout.LayoutParams(-1, -1, Gravity.CENTER))
        setContentView(root)
        logState("activity created")
    }

    private fun preparePlayer(st: SurfaceTexture) {
        releasePlayer()
        try {
            val surface = Surface(st)
            output = surface
            val mp = MediaPlayer()
            player = mp
            mp.setSurface(surface)
            mp.setDataSource(Settings(this).loadingScreenMediaPath)
            mp.isLooping = false
            mp.setVolume(0f, 0f)
            mp.setOnPreparedListener {
                if (!active() || player !== it) return@setOnPreparedListener
                prepared = true
                DriveBridgeDiagnostics.record("Timed intro: prepared duration=" + it.duration + "ms")
                fitVideo()
                startIfReady()
            }
            mp.setOnVideoSizeChangedListener { _, _, _ -> fitVideo() }
            mp.setOnCompletionListener {
                if (player === it) {
                    MainActivity.markTimedPowerIntro()
                    logState("video completed")
                    signalEnd()
                }
            }
            mp.setOnErrorListener { _, what, extra ->
                DriveBridgeDiagnostics.record("Timed intro: player error $what/$extra")
                signalEnd()
                true
            }
            mp.prepareAsync()
        } catch (e: Exception) {
            DriveBridgeDiagnostics.record("Timed intro: prepare failed " + e.javaClass.simpleName)
            signalEnd()
        }
    }

    private fun fitVideo() {
        val view = texture ?: return
        val mp = player ?: return
        if (!prepared) return
        val w = view.width.toFloat()
        val h = view.height.toFloat()
        val vw = mp.videoWidth.toFloat()
        val vh = mp.videoHeight.toFloat()
        if (w <= 0f || h <= 0f || vw <= 0f || vh <= 0f) return
        val scale = minOf(w / vw, h / vh)
        val matrix = Matrix()
        matrix.setScale(vw * scale / w, vh * scale / h, w / 2f, h / 2f)
        view.setTransform(matrix)
    }

    private fun startIfReady() {
        if (!active() || !resumed || !prepared || started || signalled) return
        try {
            player?.start() ?: return
            started = true
            logState("playback started")
        } catch (e: Exception) {
            DriveBridgeDiagnostics.record("Timed intro: start failed " + e.javaClass.simpleName)
            signalEnd()
        }
    }

    // Request dismissal only of a non-secure swipe lock, after the window is attached.
    private fun requestSwipeDismiss() {
        if (!active() || !resumed || dismissAttempts >= 2) return
        val km = keyguard()
        if (!km.isKeyguardLocked || km.isKeyguardSecure || km.isDeviceSecure || km.isDeviceLocked) return
        dismissAttempts++
        try {
            km.requestDismissKeyguard(this, object : KeyguardManager.KeyguardDismissCallback() {
                override fun onDismissSucceeded() { logState("swipe dismissed") }
                override fun onDismissCancelled() { logState("swipe dismissal cancelled") }
                override fun onDismissError() {
                    logState("swipe dismissal refused")
                    if (dismissAttempts < 2) window.decorView.postDelayed({ requestSwipeDismiss() }, 350L)
                }
            })
        } catch (e: Exception) {
            DriveBridgeDiagnostics.record("Timed intro: dismiss failed " + e.javaClass.simpleName)
        }
    }

    override fun onResume() {
        super.onResume()
        resumed = true
        if (!active()) { finish(); return }
        logState("resumed")
        window.decorView.post { requestSwipeDismiss() }
        startIfReady()
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (token >= 0L) logState("window focus changed")
        if (hasFocus) {
            requestSwipeDismiss()
            startIfReady()
        }
    }

    override fun onPause() {
        resumed = false
        if (token >= 0L) logState("paused")
        super.onPause()
    }

    private fun signalEnd() {
        if (signalled) return
        signalled = true
        AapService.instance?.dbPowerSequenceVideoEnded(token)
    }

    private fun releasePlayer() {
        val mp = player
        player = null
        prepared = false
        started = false
        try { mp?.release() } catch (_: Exception) {}
        try { output?.release() } catch (_: Exception) {}
        output = null
    }

    @Suppress("DEPRECATION")
    override fun onBackPressed() {
        AapService.instance?.dbCancelPowerSequenceByUser(token)
        finish()
    }

    override fun onDestroy() {
        releasePlayer()
        texture = null
        if (current?.get() === this) current = null
        logState("destroyed")
        signalEnd()
        super.onDestroy()
    }

    companion object {
        private var current: WeakReference<DriveBridgePowerIntroActivity>? = null
        fun close() { current?.get()?.finish() }
    }
}
''', encoding="utf-8")
    manifest = root / "app/src/main/AndroidManifest.xml"
    source = manifest.read_text(encoding="utf-8")
    source = once(source, '        <activity\n            android:name=".main.MainActivity"', '''        <activity
            android:name=".drivebridge.DriveBridgePowerIntroActivity"
            android:exported="false"
            android:excludeFromRecents="true"
            android:taskAffinity="it.mdovideo.drivebridge.powerintro"
            android:theme="@android:style/Theme.Material.NoActionBar.Fullscreen" />

        <activity
            android:name=".main.MainActivity"''')
    manifest.write_text(source, encoding="utf-8")

    p = base / "aap/AapService.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, "    private var dbWakeCheckJob: Job? = null", '''    private var dbSequenceToken = -1L
    private var dbSequenceMinimum = 0L
    private var dbSequenceVideoDone = false
    private var dbSequenceJob: Job? = null

    fun dbPowerSequenceActive(token: Long = dbSequenceToken): Boolean =
        token >= 0L && token == dbSequenceToken

    fun dbPowerSequenceVideoEnded(token: Long) {
        if (dbPowerSequenceActive(token)) dbSequenceVideoDone = true
    }

    fun dbCancelPowerSequenceByUser(token: Long) {
        if (dbPowerSequenceActive(token)) dbFinishTimedSequence(true)
    }

    private fun dbFinishTimedSequence(showProjection: Boolean) {
        if (!showProjection) MainActivity.waitingAfterPowerIntro = false
        if (!dbPowerSequenceActive()) return
        dbSequenceToken = -1L
        dbSequenceJob?.cancel()
        dbSequenceJob = null
        com.andrerinas.openheadunit.drivebridge.DriveBridgePowerIntroActivity.close()
        if (!showProjection || !isExternalPowerPresent() || SettingsActivity.isVisible) return
        com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Timed intro: releasing projection")
        when (commManager.connectionState.value) {
            is CommManager.ConnectionState.HandshakeComplete,
            is CommManager.ConnectionState.TransportStarted -> {
                MainActivity.waitingAfterPowerIntro = false
                armProjectionRaiseDeadline(launchAapProjectionActivity())
            }
            else -> {
                // Dedicated mode: keep a black waiting cover (no app UI) until
                // projection arrives or user long-presses Home.
                MainActivity.waitingAfterPowerIntro = true
                launchMainActivityOnBoot()
            }
        }
    }

    private fun dbStartTimedIntro() {
        if (!dbPowerSequenceActive()) return
        if (dbSequenceJob?.isActive == true) return
        if (!isExternalPowerPresent() ||
            !com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.shouldPlayPowerIntro(this)) {
            dbFinishTimedSequence(true)
            return
        }
        val token = dbSequenceToken
        dbSequenceMinimum = SystemClock.elapsedRealtime() + 10_000L
        dbStartCheckedWake()
        try {
            startActivity(Intent(this, com.andrerinas.openheadunit.drivebridge.DriveBridgePowerIntroActivity::class.java).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)
                putExtra("sequence_token", token)
            })
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Timed intro: launching at display deadline")
        } catch (e: Exception) {
            dbSequenceVideoDone = true
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Timed intro: launch failed " + e.javaClass.simpleName)
        }
        dbSequenceJob = serviceScope.launch {
            val hold = holdCpuFor(18_000L)
            try {
                val limit = dbSequenceMinimum + 5000L
                while (dbPowerSequenceActive(token) &&
                    SystemClock.elapsedRealtime() < limit &&
                    (!dbSequenceVideoDone || SystemClock.elapsedRealtime() < dbSequenceMinimum)) {
                    delay(100L)
                }
                if (dbPowerSequenceActive(token)) {
                    if (!dbSequenceVideoDone) {
                        com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Timed intro: safety timeout, no completion")
                    }
                    // Clear the job before finishing so it cannot cancel itself.
                    dbSequenceJob = null
                    dbFinishTimedSequence(true)
                }
            } finally {
                if (hold?.isHeld == true) hold.release()
            }
        }
    }

    private var dbWakeCheckJob: Job? = null''')
    source = once(source, '''        dbDisplayWakeUntil = SystemClock.elapsedRealtime() + duration
        com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power display: delaying wake by ${seconds}s")''', '''        dbDisplayWakeUntil = SystemClock.elapsedRealtime() + duration
        if (com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.shouldPlayPowerIntro(this)) {
            dbSequenceToken = SystemClock.elapsedRealtime()
            dbSequenceVideoDone = false
            dbSequenceMinimum = 0L
        }
        com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power display: delaying wake by ${seconds}s")''')
    source = once(source, '''                    com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power display: delay elapsed")
                    turnScreenOn("external power back")''', '''                    com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power display: delay elapsed")
                    if (dbPowerSequenceActive()) dbStartTimedIntro()
                    else turnScreenOn("external power back")''')
    source = once(source, '''                    cancelDbDisplayWake()
                    dbWakeCheckJob?.cancel()''', '''                    cancelDbDisplayWake()
                    dbFinishTimedSequence(false)
                    dbWakeCheckJob?.cancel()''')
    source = once(source, '''        if (source == "external power back" && dbDisplayWakePending()) {''', '''        if (source == "external power back" && (dbDisplayWakePending() || dbPowerSequenceActive())) {''')
    source = once(source, '''                    if (dbDisplayWakePending() && !isSessionUpOrForming()) {''', '''                    if (dbPowerSequenceActive()) {
                        if (dbDisplayWakePending()) dbTryKeepDisplayDark()
                    } else if (dbDisplayWakePending() && !isSessionUpOrForming()) {''')
    source = once(source, '''    private fun launchAapProjectionActivity(allowNotificationFallback: Boolean = true): Boolean {
        if (dbDisplayWakePending()''', '''    private fun launchAapProjectionActivity(allowNotificationFallback: Boolean = true): Boolean {
        if (dbPowerSequenceActive()) {
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Timed intro: projection held until video ends")
            return false
        }
        if (dbDisplayWakePending()''')
    source = once(source, "    private fun launchMainActivityOnBoot() {", '''    private fun launchMainActivityOnBoot() {
        if (dbPowerSequenceActive()) return
        // Dedicated power intro is shown by timed intro; never flash MainActivity.
        if (isExternalPowerPresent() && !commManager.isConnected &&
            com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.shouldPlayPowerIntro(this)) {
            if (SystemClock.elapsedRealtime() - dbLastIntroLaunch > 2500L) {
                dbStartTimedIntro()
            }
            return
        }''')
    source = once(source, "    private fun launchMainActivityForBluetooth() {", '''    private fun launchMainActivityForBluetooth() {
        if (dbPowerSequenceActive()) return''')
    source = once(source, '''    override fun onDestroy() {
        cancelDbDisplayWake()''', '''    override fun onDestroy() {
        cancelDbDisplayWake()
        dbFinishTimedSequence(false)''')
    p.write_text(source, encoding="utf-8")

    p = base / "main/MainActivity.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, "    private fun bringProjectionToFront() {", '''    private fun bringProjectionToFront() {
        if (AapService.instance?.dbPowerSequenceActive() == true) return''')
    source = once(source, "        fun consumePowerIntro(): Boolean {", '''        fun markTimedPowerIntro() {
            dbPowerIntroPlayedAt = SystemClock.elapsedRealtime()
        }

        fun consumePowerIntro(): Boolean {''')
    # A completed power-intro should not also play in Home's normal loading overlay.
    source = once(source, "        if (dbPowerIntroActive && dbPowerIntroPlayedAt >= 0L) {", '''        if ((dbPowerIntroActive && dbPowerIntroPlayedAt >= 0L) ||
            (dbPowerIntroPlayedAt >= 0L &&
                SystemClock.elapsedRealtime() - dbPowerIntroPlayedAt in 0L..45_000L)) {''')
    p.write_text(source, encoding="utf-8")

    p = base / "AapBroadcastReceiver.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, "        } else if (intent.action == ProjectionActivityRequest.action){", '''        } else if (intent.action == ProjectionActivityRequest.action){
            if (com.andrerinas.openheadunit.aap.AapService.instance?.dbPowerSequenceActive() == true) return''')
    p.write_text(source, encoding="utf-8")


def isolate_power_intro_wireless(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    def once(source, old, new):
        if source.count(old) != 1:
            raise ValueError("Isolated intro anchor changed: " + old)
        return source.replace(old, new, 1)

    p = base / "aap/AapService.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, "    private var dbSequenceToken = -1L", '''    private var dbSequenceWirelessPending = false
    private var dbSequenceToken = -1L''')
    source = once(source, "    private fun startWirelessForSettings() {", '''    private fun startWirelessForSettings() {
        // On this tablet a radio bring-up coincided with the intro Activity being
        // paused. Start it after the intro is already on screen, so Wi-Fi Direct can
        // handshake while the FIAT clip plays. Never run it twice.
        if (dbPowerSequenceActive()) {
            if (dbSequenceWirelessPending) return
            dbSequenceWirelessPending = true
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Timed intro: wireless rearm scheduled during intro")
            serviceScope.launch {
                delay(1500L)
                if (!dbPowerSequenceActive()) return@launch
                if (!isExternalPowerPresent() || commManager.isConnected || SettingsActivity.isVisible) return@launch
                dbSequenceWirelessPending = false
                com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Timed intro: starting wireless rearm during intro")
                releaseParkedHct()
                Settings.clearBootLoopState(this@AapService)
                wifiLauncherManager.liftUserCancel("a wireless setting was saved")
                wifiLauncherManager.setActiveFromSettings()
            }
            return
        }''')
    source = once(source, '''        dbSequenceToken = -1L
        dbSequenceJob?.cancel()
        dbSequenceJob = null
        com.andrerinas.openheadunit.drivebridge.DriveBridgePowerIntroActivity.close()
        if (!showProjection || !isExternalPowerPresent() || SettingsActivity.isVisible) return
        com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Timed intro: releasing projection")
        when (commManager.connectionState.value) {''', '''        dbSequenceToken = -1L
        dbSequenceJob?.cancel()
        dbSequenceJob = null
        val rearmWireless = dbSequenceWirelessPending
        dbSequenceWirelessPending = false
        com.andrerinas.openheadunit.drivebridge.DriveBridgePowerIntroActivity.close()
        if (!showProjection || !isExternalPowerPresent()) return
        // If a settings screen is open, the existing settings policy itself
        // holds the rearm until it closes. Do not lose the deferred request.
        if (rearmWireless && !commManager.isConnected &&
            App.provide(this).settings.externalPowerDisconnect &&
            App.provide(this).settings.showsWifi()) {
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Timed intro: executing queued wireless rearm")
            startWirelessForSettings()
        }
        if (SettingsActivity.isVisible) return
        com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Timed intro: releasing projection")
        when (commManager.connectionState.value) {''')
    source = once(source, '''            dbSequenceToken = SystemClock.elapsedRealtime()
            dbSequenceVideoDone = false''', '''            dbSequenceToken = SystemClock.elapsedRealtime()
            dbSequenceWirelessPending = false
            dbSequenceVideoDone = false''')
    source = once(source, '''                        rearmNativeHotspotAfterWake("SCREEN_ON after ${offSec}s sleep")''', '''                        if (!dbPowerSequenceActive()) rearmNativeHotspotAfterWake("SCREEN_ON after ${offSec}s sleep")''')
    p.write_text(source, encoding="utf-8")

    p = base / "drivebridge/DriveBridgeSettings.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, "Riproduce una volta il video già scelto nella schermata di caricamento. Android Auto non aspetta la fine del filmato.", "Riproduce una volta il video già scelto nella schermata di caricamento. Con risveglio ritardato, il riarmo wireless attende la fine del video.")
    p.write_text(source, encoding="utf-8")

    p = base / "drivebridge/DriveBridgePowerIntroActivity.kt"
    source = p.read_text(encoding="utf-8")
    source = once(source, '''    override fun onPause() {
        resumed = false''', '''    override fun onStop() {
        logState("window stopped")
        super.onStop()
    }

    override fun onPause() {
        resumed = false''')
    p.write_text(source, encoding="utf-8")

def hide_home_after_intro(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"

    def edit(path, old, new):
        source = path.read_text(encoding="utf-8")
        if source.count(old) != 1:
            raise ValueError(f"Unexpected handoff anchor in {path.name}: {old}")
        path.write_text(source.replace(old, new), encoding="utf-8")

    service = base / "aap/AapService.kt"
    edit(service, "                    dbSequenceJob = null\n                    dbFinishTimedSequence(true)",
         "                    MainActivity.waitingAfterPowerIntro = dbSequenceVideoDone && isExternalPowerPresent()\n"
         "                    dbSequenceJob = null\n                    dbFinishTimedSequence(true)")
    edit(service, "        if (!dbPowerSequenceActive()) return\n        dbSequenceToken = -1L",
         "        if (!showProjection) MainActivity.waitingAfterPowerIntro = false\n"
         "        if (!dbPowerSequenceActive()) return\n        dbSequenceToken = -1L")
    main = base / "main/MainActivity.kt"
    edit(main, "    companion object {", "    companion object {\n        @Volatile var waitingAfterPowerIntro = false")
    edit(main, "    override fun onResume() {\n        super.onResume()", '''    private var powerWaitCover: View? = null

    private fun updatePowerWaitCover() {
        if (!waitingAfterPowerIntro) {
            powerWaitCover?.let { (it.parent as? android.view.ViewGroup)?.removeView(it) }
            powerWaitCover = null
            return
        }
        if (powerWaitCover != null) return
        // Keep the receiver's connection callbacks running underneath the waiting screen.
        val cover = View(this).apply {
            setBackgroundColor(android.graphics.Color.BLACK)
            isClickable = true
            contentDescription = "DriveBridge"
            setOnLongClickListener {
                waitingAfterPowerIntro = false
                updatePowerWaitCover()
                true
            }
        }
        powerWaitCover = cover
        (window.decorView as android.view.ViewGroup).addView(cover, -1, -1)
    }

    override fun onResume() {
        super.onResume()
        updatePowerWaitCover()''')
    edit(main, "        super.onNewIntent(intent)\n        dbStartup.prepare()", '''        super.onNewIntent(intent)
        if (intent.action == Intent.ACTION_MAIN && intent.hasCategory(Intent.CATEGORY_LAUNCHER)) {
            waitingAfterPowerIntro = false
        }
        updatePowerWaitCover()
        dbStartup.prepare()''')
    projection = base / "aap/AapProjectionActivity.kt"
    edit(projection, "    override fun onResume() {\n        super.onResume()",
         "    override fun onResume() {\n        super.onResume()\n"
         "        com.andrerinas.openheadunit.main.MainActivity.waitingAfterPowerIntro = false")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    prepare(parser.parse_args().checkout)
