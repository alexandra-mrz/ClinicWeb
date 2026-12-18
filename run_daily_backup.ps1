$ErrorActionPreference = "Stop"

$utf8 = New-Object System.Text.UTF8Encoding
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8

$dump = "C:\wamp64\bin\mysql\mysql8.4.7\bin\mysqldump.exe"

$root = "C:\clinic_backups\database"
$dailyDirectory = Join-Path $root "daily"
$tempDirectory = Join-Path $root "temporary"
$logDirectory = Join-Path $root "logs"

foreach ($directory in @(
    $dailyDirectory,
    $tempDirectory,
    $logDirectory
)) {
    New-Item -ItemType Directory -Force -Path $directory |
        Out-Null
}

$stamp = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"

$fullFile = Join-Path $tempDirectory "server_$stamp.sql"
$errorFile = Join-Path $tempDirectory "stderr_$stamp.txt"
$partialFile = Join-Path $dailyDirectory "clinic_daily_$stamp.partial"
$backupFile = Join-Path $dailyDirectory "clinic_daily_$stamp.sql"
$logFile = Join-Path $logDirectory "backup_$stamp.log"

$databaseName = -join (
    @(
        0x0438,
        0x0441,
        0x0443,
        0x0438,
        0x0430,
        0x043C,
        0x0443,
        0x043A
    ) | ForEach-Object { [char]$_ }
)

function Write-Log {
    param([string]$Message)

    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $Message"

    Add-Content -Path $logFile -Value $line -Encoding UTF8
    Write-Host $line
}

$mutex = [System.Threading.Mutex]::new(
    $false,
    "Local\ClinicDailyBackup"
)

$locked = $false
$exitCode = 1

try {
    $locked = $mutex.WaitOne(0)

    if (-not $locked) {
        throw "Another backup task is already running"
    }

    Write-Log "Backup started"

    if (-not (Test-Path $dump)) {
        throw "mysqldump.exe was not found"
    }

    $dumpArguments = @(
        "--host=127.0.0.1"
        "--port=3306"
        "--user=root"
        "--default-character-set=utf8mb4"
        "--all-databases"
        "--single-transaction"
        "--quick"
        "--routines"
        "--triggers"
        "--events"
        "--hex-blob"
        "--no-tablespaces"
        "--set-gtid-purged=OFF"
        "--result-file=$fullFile"
    )

    $process = Start-Process `
        -FilePath $dump `
        -ArgumentList $dumpArguments `
        -RedirectStandardError $errorFile `
        -NoNewWindow `
        -Wait `
        -PassThru

    if (Test-Path $errorFile) {
        $errorText = Get-Content -Path $errorFile -Raw

        if ($errorText) {
            Write-Log $errorText.Trim()
        }
    }

    if ($process.ExitCode -ne 0) {
        throw "mysqldump failed with exit code $($process.ExitCode)"
    }

    if (-not (Test-Path $fullFile)) {
        throw "Server dump was not created"
    }

    if ((Get-Item $fullFile).Length -eq 0) {
        throw "Server dump is empty"
    }

    $text = [System.IO.File]::ReadAllText(
        $fullFile,
        [System.Text.Encoding]::UTF8
    )

    $sectionPattern = '(?m)^-- Current Database: `([^`]+)`\r?$'
    $sections = [regex]::Matches($text, $sectionPattern)

    $clinicSections = @(
        $sections | Where-Object {
            $_.Groups[1].Value -eq $databaseName
        }
    )

    if ($clinicSections.Count -ne 1) {
        throw "Clinic database section was not found unambiguously"
    }

    $start = $clinicSections[0].Index
    $end = $text.Length

    foreach ($section in $sections) {
        if ($section.Index -gt $start) {
            $end = $section.Index
            break
        }
    }

    $footerMarker = '/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;'
    $footerIndex = $text.LastIndexOf($footerMarker)

    if ($footerIndex -lt 0) {
        throw "Expected dump footer was not found"
    }

    if ($footerIndex -gt $start -and $footerIndex -lt $end) {
        $end = $footerIndex
    }

    $header = $text.Substring(0, $sections[0].Index)
    $body = $text.Substring($start, $end - $start)
    $footer = $text.Substring($footerIndex)

    $body = [regex]::Replace(
        $body,
        '(?m)^CREATE DATABASE[^\r\n]*\r?\n?',
        ''
    )

    $body = [regex]::Replace(
        $body,
        '(?m)^USE `[^\r\n]+`;\r?\n?',
        ''
    )

    $result = $header + $body + "`r`n" + $footer

    if ($result -match '(?im)^\s*(CREATE DATABASE|USE\s)') {
        throw "Database selection commands remain in extracted dump"
    }

    $tableCount = [regex]::Matches(
        $body,
        '(?m)^CREATE TABLE `'
    ).Count

    if ($tableCount -ne 13) {
        throw "Expected 13 tables, found $tableCount"
    }

    if (-not $result.Contains("-- Dump completed on")) {
        throw "Dump completion marker was not found"
    }

    [System.IO.File]::WriteAllText(
        $partialFile,
        $result,
        $utf8
    )

    if ((Get-Item $partialFile).Length -eq 0) {
        throw "Extracted backup is empty"
    }

    Move-Item -Path $partialFile -Destination $backupFile

    Write-Log "Backup created: $backupFile"
    Write-Log "Tables: $tableCount"
    Write-Log "Size in bytes: $((Get-Item $backupFile).Length)"

    Remove-Item -Path $fullFile -Force
    Remove-Item -Path $errorFile -Force -ErrorAction SilentlyContinue

    $retentionBoundary = (Get-Date).AddDays(-14)

    $oldBackups = @(
        Get-ChildItem `
            -Path $dailyDirectory `
            -Filter "clinic_daily_*.sql" `
            -File |
        Where-Object {
            $_.LastWriteTime -lt $retentionBoundary
        }
    )

    foreach ($oldBackup in $oldBackups) {
        Remove-Item -LiteralPath $oldBackup.FullName -Force
        Write-Log "Expired backup deleted: $($oldBackup.Name)"
    }

    Write-Log "Backup completed successfully"
    $exitCode = 0
}
catch {
    Write-Log "ERROR: $($_.Exception.Message)"
    Write-Log "Existing daily backups are preserved"

    if (Test-Path $partialFile) {
        Remove-Item -Path $partialFile -Force `
            -ErrorAction SilentlyContinue
    }

    $exitCode = 1
}
finally {
    if ($locked) {
        $mutex.ReleaseMutex()
    }

    $mutex.Dispose()
}

exit $exitCode