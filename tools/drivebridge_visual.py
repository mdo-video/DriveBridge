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

    # Diagnostica persistente con timestamp e motivo di ogni transizione.
    edit("connection/DriveBridgeDiagnostics.kt",
         "        val elapsed = (SystemClock.elapsedRealtime() - start) / 1000",
         '        android.util.Log.i("DriveBridgeDiag", "monoMs=${SystemClock.elapsedRealtime()} $event")\n'
         "        val elapsed = (SystemClock.elapsedRealtime() - start) / 1000")

    # Passa il motivo di terminazione a onCompletion / errore / distruzione.
    edit("aap/AapService.kt",
         "    fun dbPowerSequenceVideoEnded(token: Long) {\n        if (dbPowerSequenceActive(token)) dbSequenceVideoDone = true\n    }",
         """    fun dbPowerSequenceVideoEnded(token: Long, reason: String) {
        com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Intro terminal token=$token reason=$reason")
        if (dbPowerSequenceActive(token)) dbSequenceVideoDone = true
    }""")

    # dbStartTimedIntro: non mostrare cover durante la splash. Attendi onCompletion.
    edit("aap/AapService.kt",
         "        dbSequenceMinimum = SystemClock.elapsedRealtime() + 10_000L\n        dbStartCheckedWake()",
         """        MainActivity.waitingAfterPowerIntro = true
        dbSequenceMinimum = SystemClock.elapsedRealtime()
        dbStartCheckedWake()""")

    # Attendi il completamento effettivo del video, non l'età dell'Activity.
    edit("aap/AapService.kt",
         """                val limit = dbSequenceMinimum + 5000L
                 while (dbPowerSequenceActive(token) &&
                     SystemClock.elapsedRealtime() < limit &&
                     (!dbSequenceVideoDone || SystemClock.elapsedRealtime() < dbSequenceMinimum)) {""",
         """                // Playback completion, not Activity age, owns the visual handoff.
                 while (dbPowerSequenceActive(token) && !dbSequenceVideoDone) {""")

    # turnScreenOn: durante una sequenza di power intro attiva, non lanciare mai
    # MainActivity/Home. Accendi solo lo schermo; la splash gestisce il primo piano.
    edit("aap/AapService.kt",
         '        val dbLegacyDark = source == "external power back" && dbCarWakeAllowed() &&',
         f'''        // Dedicated mode: if a power intro sequence is active, never launch Home over it.
        if (source == "external power back" && dbPowerSequenceActive()) {{
            com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power intro: wake during intro, no Home launch")
            if (source == "external power back") dbStartCheckedWake() else ScreenPower.wakeBriefly(this)
            return
        }}
        val dbLegacyDark = source == "external power back" && dbCarWakeAllowed() &&''')

    # dbFinishTimedSequence: mostra cover SOLO dopo onCompletion, durante il passaggio ad AA.
    edit("aap/AapService.kt",
         "        com.andrerinas.openheadunit.drivebridge.DriveBridgePowerIntroActivity.close()",
         f"""        if (showProjection && isExternalPowerPresent()) {cover}.show(this, "intro to AA handoff")
        else {cover}.hide("power lost or service destroyed")
        com.andrerinas.openheadunit.drivebridge.DriveBridgePowerIntroActivity.close()""")

    # DriveBridgePowerIntroActivity: diagnostica posizione/durata a ogni transizione.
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

    # AA TextureView: nasconde cover al primo fotogramma effettivamente visualizzato.
    edit("view/TextureProjectionView.kt",
         "    override fun onSurfaceTextureUpdated(surfaceTexture: SurfaceTexture) {",
         f"""    override fun onSurfaceTextureUpdated(surfaceTexture: SurfaceTexture) {{
        {cover}.hide("AA texture frame displayed")
        com.andrerinas.openheadunit.main.MainActivity.waitingAfterPowerIntro = false""")

    # Cover nascosta alla disconnessione alimentazione e alla distruzione del servizio.
    edit("aap/AapService.kt",
         '                    com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power: disconnected")',
         f'                    {cover}.hide("power disconnected")\n'
         '                    com.andrerinas.openheadunit.connection.DriveBridgeDiagnostics.record("Power: disconnected")')
    edit("aap/AapService.kt", "    override fun onDestroy() {",
         f'    override fun onDestroy() {{\n        {cover}.hide("service destroyed")')

    # Power disconnected: annulla anche la sequenza di attesa visiva.
    edit("aap/AapService.kt",
         "                    cancelDbDisplayWake()\n                    dbPowerLostAt = SystemClock.elapsedRealtime()",
         "                    cancelDbDisplayWake()\n                    {cover}.hide(\"power disconnected\")\n                    dbPowerLostAt = SystemClock.elapsedRealtime()".replace("{cover}", cover))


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

    fun show(context: Context, reason: String) {
        if (view != null) return
        val ctx = context.applicationContext
        val wm = ctx.getSystemService(Context.WINDOW_SERVICE) as WindowManager
        val black = View(ctx).apply {
            setBackgroundColor(Color.BLACK)
            setOnLongClickListener { hide("user long press"); true }
        }
        val params = WindowManager.LayoutParams(
            -1, -1, WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.OPAQUE
        )
        try {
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
        try { manager?.removeViewImmediate(old) } catch (_: Exception) {}
        manager = null
        DriveBridgeDiagnostics.record("Visual cover removed reason=$reason")
    }
}
'''
