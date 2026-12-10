"""Opt-in Huawei USB dialog dismissal; does not change USB functions."""
def apply_huawei_usb(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"
    resources = root / "app/src/main/res"
    (resources / "xml").mkdir(exist_ok=True)
    (resources / "xml/drivebridge_usb_accessibility.xml").write_text('''<?xml version="1.0" encoding="utf-8"?>
<accessibility-service xmlns:android="http://schemas.android.com/apk/res/android"
    android:accessibilityEventTypes="typeWindowStateChanged|typeWindowContentChanged"
    android:packageNames="com.android.settings"
    android:accessibilityFeedbackType="feedbackGeneric"
    android:accessibilityFlags="flagReportViewIds"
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
import android.os.SystemClock
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import android.util.Log
import java.util.Locale

/** Explicit opt-in; acts only on the exact non-security USB choice dialog observed on EMUI 8. */
class HuaweiUsbDialogService : AccessibilityService() {
    companion object {
        const val PREFS = "drivebridge_usb_dialog"
        const val ENABLED = "dismiss_enabled"
        const val MAINTENANCE = "maintenance"
        private const val SETTINGS = "com.android.settings"
        private const val TAG = "DriveBridgeUsb"
    }
    private var lastDismiss = -1000L

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        if (event?.packageName?.toString() != SETTINGS) return
        if (!Build.MANUFACTURER.equals("HUAWEI", ignoreCase = true)) return
        val prefs = getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        if (!prefs.getBoolean(ENABLED, false) || prefs.getBoolean(MAINTENANCE, false)) return
        if (SystemClock.elapsedRealtime() - lastDismiss < 500L) return
        val root = rootInActiveWindow ?: return
        try {
            if (root.packageName?.toString() != SETTINGS) return
            val title = root.findAccessibilityNodeInfosByViewId("android:id/alertTitle")
            val titleMatches = try {
                title.size == 1 && normalized(title[0].text) in setOf("utilizzo usb", "use usb", "use usb for")
            } finally { title.forEach { it.recycle() } }
            if (!titleMatches) return
            val list = root.findAccessibilityNodeInfosByViewId("android:id/select_dialog_listview")
            val choicesMatch = try {
                list.size == 1 && matchesChoices(list[0])
            } finally { list.forEach { it.recycle() } }
            if (!choicesMatch) return
            val buttons = root.findAccessibilityNodeInfosByViewId("android:id/button2")
            try {
                val cancel = buttons.singleOrNull() ?: return
                if (cancel.packageName?.toString() != SETTINGS ||
                    !cancel.isVisibleToUser || !cancel.isEnabled || !cancel.isClickable ||
                    normalized(cancel.text) !in setOf("annulla", "cancel")) return
                if (cancel.performAction(AccessibilityNodeInfo.ACTION_CLICK)) {
                    lastDismiss = SystemClock.elapsedRealtime()
                    Log.i(TAG, "Huawei USB dialog dismissed via Cancel; USB functions untouched")
                }
            } finally { buttons.forEach { it.recycle() } }
        } catch (e: RuntimeException) {
            Log.w(TAG, "USB dialog inspection failed: " + e.javaClass.simpleName)
        } finally { root.recycle() }
    }

    private fun matchesChoices(list: AccessibilityNodeInfo): Boolean {
        val choices = list.findAccessibilityNodeInfosByViewId("com.android.settings:id/text1")
        return try {
            if (choices.size != 3 || choices.any { !it.isCheckable || !it.isVisibleToUser }) false
            else {
                val labels = choices.map { normalized(it.text) }.toSet()
                labels == setOf("trasferisci foto", "trasferisci file", "solo carica") ||
                    labels == setOf("transfer photos", "transfer files", "charge only")
            }
        } finally { choices.forEach { it.recycle() } }
    }
    private fun normalized(value: CharSequence?): String =
        value?.toString()?.trim()?.lowercase(Locale.ROOT) ?: ""
    override fun onInterrupt() = Unit
}
'''
