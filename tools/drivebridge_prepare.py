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
    source = replace_one(source, r'^([ \t]*versionName\s*=\s*)"[^"\n]+"', r'\g<1>"0.2.1-alpha01"')
    source = replace_one(source, r'^([ \t]*versionCode\s*=\s*)\d+', r'\g<1>3')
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
        appendLine("DriveBridge 0.2.1 — Wireless diagnostics")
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

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    prepare(parser.parse_args().checkout)
