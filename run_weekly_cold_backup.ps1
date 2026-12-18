$ErrorActionPreference = "Stop"

$serviceName = "wampmysqld64"
$source = "C:\wamp64\bin\mysql\mysql8.4.7"
$backupRoot = "C:\clinic_backups\database\cold"
$logDirectory = "C:\clinic_backups\database\logs"

$stamp = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"
$destination = Join-Path $backupRoot "mysql_cold_$stamp"
$copyDirectory = Join-Path $destination "mysql8.4.7"
$logFile = Join-Path $logDirectory "cold_$stamp.log"

foreach ($directory in @($backupRoot, $logDirectory)) {
    New-Item -ItemType Directory -Force -Path $directory |
        Out-Null
}

function Write-Log {
    param([string]$Message)

    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $Message"

    Add-Content -Path $logFile -Value $line -Encoding UTF8
    Write-Host $line
}

$mutex = [System.Threading.Mutex]::new(
    $false,
    "Local\ClinicColdBackup"
)

$locked = $false
$restartRequired = $false
$exitCode = 1

try {
    $locked = $mutex.WaitOne(0)

    if (-not $locked) {
        throw "Another cold backup is already running"
    }

    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)

    if (-not $principal.IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator
    )) {
        throw "Administrator privileges are required"
    }

    if (-not (Test-Path "$source\my.ini")) {
        throw "my.ini was not found"
    }

    if (-not (Test-Path "$source\data\ibdata1")) {
        throw "ibdata1 was not found"
    }

    $service = Get-Service -Name $serviceName

    if ($service.Status -ne "Running") {
        throw "MySQL must be running before backup"
    }

    New-Item -ItemType Directory -Path $destination |
        Out-Null

    Write-Log "Cold backup started"

    try {
        $restartRequired = $true

        Write-Log "Stopping MySQL"
        Stop-Service -Name $serviceName

        $service = Get-Service -Name $serviceName
        $service.WaitForStatus(
            [System.ServiceProcess.ServiceControllerStatus]::Stopped,
            [TimeSpan]::FromMinutes(5)
        )
        $service.Refresh()

        if ($service.Status -ne "Stopped") {
            throw "MySQL is not stopped. Copy cancelled"
        }

        Write-Log "MySQL stopped. Copying files"

        $copyLog = Join-Path $destination "copy.log"

        & robocopy.exe $source $copyDirectory `
            /E /COPY:DAT /DCOPY:DAT /R:2 /W:2 /XJ `
            "/LOG:$copyLog" /NFL /NDL /NP

        $copyExitCode = $LASTEXITCODE

        Write-Log "Robocopy exit code: $copyExitCode"

        if ($copyExitCode -ge 8) {
            throw "Robocopy failed"
        }

        if (-not (Test-Path "$copyDirectory\data\ibdata1")) {
            throw "Copied ibdata1 was not found"
        }

        if (-not (Test-Path "$copyDirectory\my.ini")) {
            throw "Copied my.ini was not found"
        }
    }
    finally {
        if ($restartRequired) {
            Write-Log "Starting MySQL"

            $service = Get-Service -Name $serviceName
            $service.Refresh()

            if ($service.Status -eq "StopPending") {
                $service.WaitForStatus(
                    [System.ServiceProcess.ServiceControllerStatus]::Stopped,
                    [TimeSpan]::FromMinutes(5)
                )
                $service.Refresh()
            }

            if ($service.Status -eq "Stopped") {
                Start-Service -Name $serviceName
            }

            $service = Get-Service -Name $serviceName
            $service.WaitForStatus(
                [System.ServiceProcess.ServiceControllerStatus]::Running,
                [TimeSpan]::FromMinutes(2)
            )

            Write-Log "MySQL is running"
        }
    }

    $marker = Join-Path $destination "COPY_COMPLETED.txt"

    "Cold copy completed. Restore test is still required." |
        Set-Content -Path $marker -Encoding UTF8

    Write-Log "Cold backup created: $destination"

    $boundary = (Get-Date).AddDays(-28)

    $oldBackups = @(
        Get-ChildItem -Path $backupRoot -Directory |
        Where-Object {
            $_.Name -match '^mysql_cold_\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}$' -and
            $_.FullName -ne $destination
        }
    )

    foreach ($oldBackup in $oldBackups) {
        $oldMarker = Join-Path $oldBackup.FullName "COPY_COMPLETED.txt"

        if (Test-Path $oldMarker) {
            if ((Get-Item $oldMarker).LastWriteTime -lt $boundary) {
                Remove-Item -LiteralPath $oldBackup.FullName `
                    -Recurse -Force

                Write-Log "Expired backup deleted: $($oldBackup.Name)"
            }
        }
    }

    Write-Log "Cold backup completed successfully"
    $exitCode = 0
}
catch {
    Write-Log "ERROR: $($_.Exception.Message)"
    Write-Log "Check MySQL service status before leaving"
    $exitCode = 1
}
finally {
    if ($locked) {
        $mutex.ReleaseMutex()
    }

    $mutex.Dispose()
}

exit $exitCode