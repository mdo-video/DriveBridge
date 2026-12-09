"""Visual-only power intro handoff. Applied after the existing wireless overlay."""

def apply_visual_handoff(root):
    base = root / "app/src/main/java/com/andrerinas/openheadunit"

    def edit(name, old, new):
        path = base / name
        text = path.read_text(encoding="utf-8")
        if text.count(old) != 1:
            raise ValueError(f"Visual handoff anchor changed: {name}: {old}")
        path.write_text(text.replace(old, new), encoding="utf-8")

    (base / "drivebridge/PowerVisualCover.kt").write_text(COVER, encoding="utf-8")
    cover = "com.andrerinas.openheadunit.drivebridge.PowerVisualCover"
    edit("aap/AapService.kt",
         '                    com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power: disconnected")',
         f'                    {cover}.hide("power disconnected")\n'
         '                    com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power: disconnected")')
    edit("aap/AapService.kt", "    override fun onDestroy() {",
         f'    override fun onDestroy() {{\n        {cover}.hide("service destroyed")')
    edit("connection/DriveBridgeDiagnostics.kt",
         "        val elapsed = (SystemClock.elapsedRealtime() - start) / 1000",
         '        android.util.Log.i("DriveBridgeDiag", "monoMs=${SystemClock.elapsedRealtime()} $event")\n'
         "        val elapsed = (SystemClock.elapsedRealtime() - start) / 1000")
    edit("aap/AapService.kt",
         "    fun dbPowerSequenceVideoEnded(token: Long) {\n        if (dbPowerSequenceActive(token)) dbSequenceVideoDone = true\n    }",
         """    fun dbPowerSequenceVideoEnded(token: Long, reason: String) {
        com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Intro terminal token=$token reason=$reason")
        if (dbPowerSequenceActive(token)) dbSequenceVideoDone = true
    }""")
    edit("aap/AapService.kt",
         "        dbSequenceMinimum = SystemClock.elapsedRealtime() + 10_000L\n        dbStartCheckedWake()",
         f"""        MainActivity.waitingAfterPowerIntro = true
        {cover}.show(this, "before screen wake")
        dbSequenceMinimum = SystemClock.elapsedRealtime()
        dbStartCheckedWake()""")
    edit("aap/AapService.kt",
         """        dbStartCheckedWake()
        try {
            startActivity(Intent(this, com.andrerinas.openheadunit.drivebridge.DriveBridgePowerIntroActivity::class.java).apply {""",
         f"""        {cover}.afterDraw {{
        if (!dbPowerSequenceActive(token) || !isExternalPowerPresent()) return@afterDraw
        dbStartCheckedWake()
        try {{
            startActivity(Intent(this, com.andrerinas.openheadunit.drivebridge.DriveBridgePowerIntroActivity::class.java).apply {{""")
    edit("aap/AapService.kt",
         """            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Timed intro: launch failed " + e.javaClass.simpleName)
        }
        dbSequenceJob = serviceScope.launch {""",
         """            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Timed intro: launch failed " + e.javaClass.simpleName)
        }
        }
        dbSequenceJob = serviceScope.launch {""")
    edit("aap/AapService.kt",
         '            if (source == "external power back") dbStartCheckedWake() else ScreenPower.wakeBriefly(this)\n            dbStartTimedIntro()',
         "            dbStartTimedIntro()")
    edit("aap/AapService.kt",
         """                val limit = dbSequenceMinimum + 5000L
                while (dbPowerSequenceActive(token) &&
                    SystemClock.elapsedRealtime() < limit &&
                    (!dbSequenceVideoDone || SystemClock.elapsedRealtime() < dbSequenceMinimum)) {""",
         """                // Playback completion, not Activity age, owns the visual handoff.
                while (dbPowerSequenceActive(token) && !dbSequenceVideoDone) {""")
    edit("aap/AapService.kt",
         "        com.andrerinas.openheadunit.drivebridge.DriveBridgePowerIntroActivity.close()",
         f"""        if (showProjection && isExternalPowerPresent()) {cover}.show(this, "intro to AA handoff")
        else {cover}.hide("power lost or service destroyed")
        com.andrerinas.openheadunit.drivebridge.DriveBridgePowerIntroActivity.close()""")
    # Restore the normal covered Home fallback; the old guard called an inactive
    # intro and returned without ever raising the waiting window.
    edit("aap/AapService.kt",
         """        // Dedicated power intro is shown by timed intro; never flash MainActivity.
        if (isExternalPowerPresent() && !commManager.isConnected &&
            com.andrerinas.openheadunit.drivebridge.DriveBridgeDeviceMode.shouldPlayPowerIntro(this)) {
            if (SystemClock.elapsedRealtime() - dbLastIntroLaunch > 2500L) {
                dbStartTimedIntro()
            }
            return
        }""", "")
    name = "drivebridge/DriveBridgePowerIntroActivity.kt"
    edit(name, '        DriveBridgeDiagnostics.record("Timed intro: $event focus="',
         '        val position = try { player?.currentPosition ?: -1 } catch (_: Exception) { -1 }\n'
         '        val duration = try { if (prepared) player?.duration ?: -1 else -1 } catch (_: Exception) { -1 }\n'
         '        DriveBridgeDiagnostics.record("Timed intro: token=$token $event positionMs=$position durationMs=$duration focus="')
    edit(name, '                    logState("texture received first frame")',
         '                    logState("texture received first frame")\n'
         '                    PowerVisualCover.hide("FIAT first texture frame")')
    edit(name, '                    logState("video completed")\n                    signalEnd()',
         '                    logState("onCompletion")\n                    signalEnd("completed")')
    edit(name, '                signalEnd()\n                true', '                signalEnd("player error $what/$extra")\n                true')
    edit(name, '            signalEnd()\n        }\n    }\n\n    private fun fitVideo',
         '            signalEnd("prepare exception")\n        }\n    }\n\n    private fun fitVideo')
    edit(name, '            signalEnd()\n        }\n    }\n\n    // Request dismissal',
         '            signalEnd("start exception")\n        }\n    }\n\n    // Request dismissal')
    edit(name, "            signalEnd()\n            finish()", '            signalEnd("ineligible")\n            finish()')
    edit(name, "    private fun signalEnd() {", '    private fun signalEnd(reason: String) {')
    edit(name, "        AapService.instance?.dbPowerSequenceVideoEnded(token)",
         '        logState("terminal reason=$reason")\n'
         '        AapService.instance?.dbPowerSequenceVideoEnded(token, reason)')
    edit(name, "        signalEnd()\n        super.onDestroy()", '        signalEnd("destroyed without completion")\n        super.onDestroy()')
    edit(name, "    private fun releasePlayer() {\n        val mp = player",
         '    private fun releasePlayer() {\n        logState("release player")\n        val mp = player')
    edit(name, "        fun close() { current?.get()?.finish() }",
         '        fun close() { current?.get()?.let { it.logState("service requested finish"); it.finish() } }')
    # Consumption by the TextureView is later than decoder output/release.
    edit("view/TextureProjectionView.kt",
         "    override fun onSurfaceTextureUpdated(surfaceTexture: SurfaceTexture) {",
         f"""    override fun onSurfaceTextureUpdated(surfaceTexture: SurfaceTexture) {{
        {cover}.hide("AA texture frame displayed")
        com.andrerinas.openheadunit.main.MainActivity.waitingAfterPowerIntro = false""")


COVER = r'''package com.andrerinas.openheadunit.drivebridge

import android.content.Context
import android.graphics.Color
import android.graphics.PixelFormat
import android.view.View
import android.view.WindowManager
import com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics

/** Opaque visual bridge only; never starts/stops a connection or a decoder. */
object PowerVisualCover {
    private var view: View? = null
    private var manager: WindowManager? = null
    private var drawn = false
    private var ready: (() -> Unit)? = null

    fun afterDraw(action: () -> Unit) {
        if (view == null || drawn) action() else {
            ready = action
            // A sleeping display may defer drawing until it is powered on.
            view?.postDelayed({
                val pending = ready
                ready = null
                if (pending != null) {
                    DriveBridgeDiagnostics.record("Visual cover attached; display asleep draw fallback")
                    pending()
                }
            }, 120L)
        }
    }

    fun show(context: Context, reason: String) {
        if (view != null) return
        val ctx = context.applicationContext
        val wm = ctx.getSystemService(Context.WINDOW_SERVICE) as WindowManager
        val black = View(ctx).apply {
            setBackgroundColor(Color.BLACK)
            setOnLongClickListener { hide("user long press"); true }
        }
        drawn = false
        black.viewTreeObserver.addOnDrawListener {
            if (!drawn) {
                drawn = true
                black.post {
                    DriveBridgeDiagnostics.record("Visual cover black frame submitted")
                    val action = ready
                    ready = null
                    action?.invoke()
                }
            }
        }
        val params = WindowManager.LayoutParams(
            -1, -1, WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.OPAQUE
        )
        try {
            // Synchronous attachment precedes the explicit wake request.
            wm.addView(black, params)
            manager = wm
            view = black
            DriveBridgeDiagnostics.record("Visual cover attached reason=$reason")
        } catch (e: Exception) {
            DriveBridgeDiagnostics.record("Visual cover failed reason=$reason error=${e.javaClass.simpleName}")
        }
    }

    fun hide(reason: String) {
        val old = view ?: return
        view = null
        ready = null
        try { manager?.removeViewImmediate(old) } catch (_: Exception) {}
        manager = null
        DriveBridgeDiagnostics.record("Visual cover removed reason=$reason")
    }
}
'''
