"""Opt-in Huawei USB dialog dismissal; does not change USB functions."""
def apply_huawei_usb(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    resources = root / "app/src/main/res"
    (resources / "xml").mkdir(exist_ok=True)
    (resources / "xml/drivebridge_usb_accessibility.xml").write_text('''<?xml version="1.0" encoding="utf-8"?>
<accessibility-service xmlns:android="http://schemas.android.com/apk/res/android"
    android:accessibilityEventTypes="typeWindowStateChanged|typeWindowContentChanged|typeWindowsChanged"
    android:accessibilityFeedbackType="feedbackGeneric"
    android:accessibilityFlags="flagReportViewIds|flagRetrieveInteractiveWindows"
    android:canRetrieveWindowContent="true"
    android:notificationTimeout="80"
    android:description="@string/db_usb_accessibility_description" />
''', encoding="utf-8")
    (resources / "values/drivebridge_usb.xml").write_text('''<resources>
    <string name="db_usb_accessibility_label">DriveBridge – finestra USB Huawei</string>
    <string name="db_usb_accessibility_description">Chiude solo il dialogo Utilizzo USB di Huawei, se abilitato in DriveBridge. Non cambia la modalità USB e non disattiva ADB.</string>
</resources>
''', encoding="utf-8")
    (base / "drivebridge/HuaweiUsbDialogService.kt").write_text(SERVICE, encoding="utf-8")
    manifest = root / "app/src/main/AndroidManifest.xml"
    source = manifest.read_text(encoding="utf-8")
    anchor = "</application>"
    if source.count(anchor) != 1:
        raise ValueError("USB accessibility manifest anchor changed")
    source = source.replace(anchor, '''    <service
            android:name="com.andrerinas.openheadunit.drivebridge.HuaweiUsbDialogService"
            android:label="@string/db_usb_accessibility_label"
            android:permission="android.permission.BIND_ACCESSIBILITY_SERVICE"
            android:exported="true">
            <intent-filter>
                <action android:name="android.accessibilityservice.AccessibilityService" />
            </intent-filter>
            <meta-data android:name="android.accessibilityservice"
                android:resource="@xml/drivebridge_usb_accessibility" />
        </service>
    ''' + anchor)
    manifest.write_text(source, encoding="utf-8")
    settings = base / "drivebridge/DriveBridgeSettings.kt"
    source = settings.read_text(encoding="utf-8")
    anchor = '        val support = section("MANUTENZIONE")'
    if source.count(anchor) != 1:
        raise ValueError("USB settings anchor changed")
    source = source.replace(anchor, '''        val usb = section("USB HUAWEI")
        val usbPrefs = host.getSharedPreferences(HuaweiUsbDialogService.PREFS, android.content.Context.MODE_PRIVATE)
        toggle(usb, "Chiudi finestra USB Huawei", "Chiude Utilizzo USB con Annulla. Non modifica ADB. Richiede accessibilità.", usbPrefs.getBoolean(HuaweiUsbDialogService.ENABLED, false)) {
            usbPrefs.edit().putBoolean(HuaweiUsbDialogService.ENABLED, it).apply()
            if (it) {
                try { host.startActivity(android.content.Intent(android.provider.Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
                catch (_: android.content.ActivityNotFoundException) {}
            }
        }
        toggle(usb, "Modalità manutenzione USB", "Sospende la chiusura automatica per scegliere manualmente il trasferimento file.", usbPrefs.getBoolean(HuaweiUsbDialogService.MAINTENANCE, false)) {
            usbPrefs.edit().putBoolean(HuaweiUsbDialogService.MAINTENANCE, it).apply()
        }
        row(usb, "Autorizzazione accessibilità", "Gestisci il servizio DriveBridge nelle impostazioni Android.") {
            try { host.startActivity(android.content.Intent(android.provider.Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
            catch (_: android.content.ActivityNotFoundException) {}
        }
''' + anchor)
    settings.write_text(source, encoding="utf-8")

SERVICE = r'''package com.andrerinas.openheadunit.drivebridge

import android.accessibilityservice.AccessibilityService
import android.content.Context
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import android.util.Log
import java.util.Locale

class HuaweiUsbDialogService : AccessibilityService() {
    companion object {
        const val PREFS = "drivebridge_usb_dialog"
        const val ENABLED = "dismiss_enabled"
        const val MAINTENANCE = "maintenance"
        private const val SETTINGS = "com.android.settings"
        private const val TAG = "DriveBridgeUsb"
    }
    private val handler = Handler(Looper.getMainLooper())
    private var lastDismiss = -10000L
    private var lastEventLog = -10000L
    private val retry = Runnable { inspectWindows() }
    private fun allowed(): Boolean {
        val prefs = getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        return Build.MANUFACTURER.equals("HUAWEI", ignoreCase = true) &&
            prefs.getBoolean(ENABLED, false) && !prefs.getBoolean(MAINTENANCE, false)
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        val p = getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        Log.i(TAG, "Connected enabled=" + p.getBoolean(ENABLED, false) + " maintenance=" + p.getBoolean(MAINTENANCE, false))
        inspectWindows()
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        val e = event ?: return
        val fromSettings = e.packageName?.toString() == SETTINGS
        if (!fromSettings && e.eventType != AccessibilityEvent.TYPE_WINDOWS_CHANGED) return
        val now = SystemClock.elapsedRealtime()
        if (now - lastEventLog > 1000L) {
            lastEventLog = now
            Log.i(TAG, "Window event type=" + e.eventType + " settings=" + fromSettings + " allowed=" + allowed())
        }
        if (!allowed()) return
        inspectWindows()
        if (!retryPending) {
            retryPending = true
            handler.postDelayed({ retryPending = false; retry.run() }, 350L)
        }
    }

    private var retryPending = false
    private fun inspectWindows() {
        if (!allowed() || SystemClock.elapsedRealtime() - lastDismiss < 1000L) return
        try {
            val active = rootInActiveWindow
            if (active != null) {
                try { if (inspect(active)) return } finally { active.recycle() }
            }
            val all = windows
            try {
                for (window in all) {
                    if (!window.isActive && !window.isFocused) continue
                    val root = window.root ?: continue
                    try { if (inspect(root)) return } finally { root.recycle() }
                }
            } finally { all.forEach { it.recycle() } }
        } catch (e: RuntimeException) {
            Log.w(TAG, "Window inspection failed: " + e.javaClass.simpleName)
        }
    }

    private fun inspect(root: AccessibilityNodeInfo): Boolean {
        if (root.packageName?.toString() != SETTINGS) return false
        val titles = root.findAccessibilityNodeInfosByText("Utilizzo USB") +
            root.findAccessibilityNodeInfosByText("Use USB")
        try {
            for (title in titles) {
                if (!title.isVisibleToUser ||
                    normalized(title.text) !in setOf("utilizzo usb", "use usb", "use usb for")) continue
                var ancestor = title.parent
                var depth = 0
                while (ancestor != null && depth++ < 10) {
                    val node = ancestor
                    ancestor = null
                    try {
                        if (node.packageName?.toString() != SETTINGS) break
                        if (dismissExactDialog(node)) return true
                        ancestor = node.parent
                    } finally { node.recycle() }
                }
                ancestor?.recycle()
            }
        } finally { titles.forEach { it.recycle() } }
        return false
    }

    private fun dismissExactDialog(dialog: AccessibilityNodeInfo): Boolean {
        val italian = listOf("trasferisci foto", "trasferisci file", "solo carica")
        val english = listOf("transfer photos", "transfer files", "charge only")
        val labels = HashSet<String>()
        val buttons = ArrayList<AccessibilityNodeInfo>()
        try {
            collect(dialog, labels, buttons, 0)
            if (!labels.containsAll(italian) && !labels.containsAll(english)) return false
            val cancel = buttons.singleOrNull() ?: return false
            if (!allowed()) return false
            val clicked = cancel.performAction(AccessibilityNodeInfo.ACTION_CLICK)
            Log.i(TAG, "Exact USB dialog matched; cancel clicked=" + clicked)
            if (clicked) lastDismiss = SystemClock.elapsedRealtime()
            return clicked
        } finally { buttons.forEach { it.recycle() } }
    }

    private fun collect(node: AccessibilityNodeInfo, labels: MutableSet<String>,
                        buttons: MutableList<AccessibilityNodeInfo>, depth: Int) {
        if (depth > 20 || node.packageName?.toString() != SETTINGS) return
        if (node.isVisibleToUser) {
            val label = normalized(node.text)
            if (node.isCheckable || node.className?.toString() == "android.widget.CheckedTextView") labels.add(label)
            if (label in setOf("annulla", "cancel") && node.isEnabled && node.isClickable &&
                node.className?.toString() == "android.widget.Button") {
                buttons.add(AccessibilityNodeInfo.obtain(node))
            }
        }
        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            try { collect(child, labels, buttons, depth + 1) } finally { child.recycle() }
        }
    }

    private fun normalized(value: CharSequence?): String =
        value?.toString()?.trim()?.lowercase(Locale.ROOT) ?: ""
    override fun onInterrupt() { handler.removeCallbacksAndMessages(null); retryPending = false }
    override fun onDestroy() { handler.removeCallbacksAndMessages(null); super.onDestroy() }
}
'''
