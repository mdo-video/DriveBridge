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
    source = replace_one(source, r'^([ \t]*versionName\s*=\s*)"[^"\n]+"', r'\g<1>"0.3.0-alpha01"')
    source = replace_one(source, r'^([ \t]*versionCode\s*=\s*)\d+', r'\g<1>5')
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
    private fun clear() { events.clear() }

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
        appendLine("DriveBridge 0.3 — Wireless diagnostics")
        appendLine("Android " + Build.VERSION.RELEASE + " / API " + Build.VERSION.SDK_INT)
        appendLine("Wi-Fi: " + status { (ctx.applicationContext.getSystemService(Context.WIFI_SERVICE) as? WifiManager)?.isWifiEnabled })
        appendLine("Wi-Fi Direct: " + status { ctx.packageManager.hasSystemFeature(PackageManager.FEATURE_WIFI_DIRECT) })
        appendLine("Bluetooth: " + status { (ctx.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager)?.adapter?.isEnabled })
        appendLine("Paired Bluetooth devices: " + try {
            (ctx.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager)?.adapter?.bondedDevices?.size?.toString() ?: "Unknown"
        } catch (_: Exception) { "Unavailable / permission" })
        appendLine("5 GHz support: " + status { (ctx.applicationContext.getSystemService(Context.WIFI_SERVICE) as? WifiManager)?.is5GHzBandSupported })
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
            url.path.endsWith(".apk")) { "URL aggiornamento non valido" }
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
            conn.inputStream.use { input ->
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

    fun lastNative(context: Context): NativeStrategy? {
        val id = context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .getInt(LAST_NATIVE, -1)
        return NativeStrategy.entries.firstOrNull { it.id == id }
    }

    fun resolve(context: Context, storedId: Int): NativeStrategy =
        NativeStrategy.entries.firstOrNull { it.id == storedId }
            ?: lastNative(context)
            ?: NativeStrategy.HOTSPOT

    fun transportStarted(context: Context, settings: Settings, usb: Boolean, loopback: Boolean) {
        if (usb || loopback || settings.wifiConnectionMode != WifiLauncherMode.NATIVE) {
            DriveBridgeDiagnostics.record("Projection transport started")
            return
        }
        val mode = settings.nativeApStrategy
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

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    prepare(parser.parse_args().checkout)
