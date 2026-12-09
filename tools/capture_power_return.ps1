param(
    [Parameter(Mandatory)][string]$Adb,
    [Parameter(Mandatory)][string]$Serial,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [ValidateRange(1, 180)][int]$UnplugSeconds = 30,
    [switch]$Physical
)

$ErrorActionPreference = 'Stop'
$Adb = (Resolve-Path -LiteralPath $Adb).Path
$output = (New-Item -ItemType Directory -Path $OutputDirectory).FullName
$package = 'it.mdovideo.drivebridge'
$component = "$package/com.andrerinas.openheadunit.main.MainActivity"

function Invoke-Adb {
    & $Adb -s $Serial @args
    if ($LASTEXITCODE -ne 0) { throw "ADB failed: $args" }
}

$battery = Invoke-Adb shell dumpsys battery
$battery | Set-Content "$output/battery-before.txt"
Invoke-Adb shell dumpsys package $package |
    Select-String 'versionName|versionCode' | Set-Content "$output/version.txt"
Invoke-Adb shell am start -W -n $component | Out-Null
Start-Sleep -Seconds 5
$stamp = (Invoke-Adb shell date '+%m-%d_%H:%M:%S').Trim().Replace('_', ' ')
if ($Physical) {
    Read-Host 'Togli alimentazione, attendi lo spegnimento, ricollega e premi Invio' | Out-Null
    Invoke-Adb wait-for-device
} else {
    if (($battery -match 'UPDATES STOPPED') -or !($battery -match '(USB|AC) powered: true')) {
        throw 'Il test simulato richiede alimentazione presente e batteria non simulata.'
    }
    try {
        Invoke-Adb shell dumpsys battery unplug
        Start-Sleep -Seconds $UnplugSeconds
        Invoke-Adb shell dumpsys power | Select-String 'Display Power: state=' |
            Set-Content "$output/display-before-return.txt"
    } finally {
        Invoke-Adb shell dumpsys battery reset
    }
}

$timer = [Diagnostics.Stopwatch]::StartNew()
$screenshots = @(3, 11, 15, 19, 23)
while ($timer.Elapsed.TotalSeconds -lt 26) {
    $elapsed = $timer.Elapsed.TotalSeconds
    $window = Invoke-Adb shell dumpsys window windows | Select-String 'mCurrentFocus=|mFocusedApp='
    $display = Invoke-Adb shell dumpsys power | Select-String 'Display Power: state='
    '{0:F2}s {1} {2}' -f $elapsed, ($window -join ' '), ($display -join ' ') |
        Add-Content "$output/focus.txt"
    if ($screenshots.Count -and $elapsed -ge $screenshots[0]) {
        $image = Join-Path $output "screen-$($screenshots[0]).png"
        $stream = [IO.File]::Create($image)
        try {
            $start = [Diagnostics.ProcessStartInfo]::new($Adb, "-s $Serial exec-out screencap -p")
            $start.UseShellExecute = $false
            $start.RedirectStandardOutput = $true
            $process = [Diagnostics.Process]::Start($start)
            try {
                $process.StandardOutput.BaseStream.CopyTo($stream)
                $process.WaitForExit()
                if ($process.ExitCode -ne 0) { throw 'Acquisizione screenshot fallita.' }
            } finally {
                $process.Dispose()
            }
        } finally {
            $stream.Dispose()
        }
        $screenshots = @($screenshots | Select-Object -Skip 1)
    }
    Start-Sleep -Milliseconds 500
}
Invoke-Adb logcat -d -b events -b main -b system -T "$stamp.000" -v threadtime |
    Select-String 'battery_status|power_screen_state|screen_toggled|am_(resume_activity|pause_activity|set_resumed_activity|create_activity|finish_activity|new_intent)|DriveBridge|ActivityManager.*START|Bluetooth.*(enable|state)' |
    ForEach-Object Line | Set-Content "$output/trace.txt"
Invoke-Adb shell dumpsys battery | Set-Content "$output/battery-after.txt"
