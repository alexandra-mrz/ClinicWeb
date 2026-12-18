$ErrorActionPreference = "Stop"
$utf8 = New-Object System.Text.UTF8Encoding
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8
$env:PYTHONIOENCODING = "utf-8"

$project = $PSScriptRoot
$python = Join-Path $project ".venv\Scripts\python.exe"
$logDirectory = Join-Path $project "maintenance_logs"

New-Item -ItemType Directory -Force -Path $logDirectory | Out-Null

$stamp = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"
$logFile = Join-Path $logDirectory "archive_$stamp.log"

$mutex = [System.Threading.Mutex]::new(
    $false,
    "Local\ClinicMonthlyArchive"
)

$locked = $false
$exitCode = 1

try {
    $locked = $mutex.WaitOne(0)

    if (-not $locked) {
        "Another archive task is already running" |
            Out-File -FilePath $logFile -Encoding utf8
    }
    else {
        Set-Location $project

        $output = & $python "manage.py" "archive_old_appointments" "--execute" 2>&1
        $exitCode = $LASTEXITCODE

        $output |
            Out-File -FilePath $logFile -Encoding utf8
    }
}
catch {
    $_ |
        Out-File -FilePath $logFile -Append -Encoding utf8

    $exitCode = 1
}
finally {
    if ($locked) {
        $mutex.ReleaseMutex()
    }

    $mutex.Dispose()
}

exit $exitCode