# Общие функции русификатора Fusion 360.

$ErrorActionPreference = "Stop"

function Get-FusionProductionDir {
    Join-Path $env:LOCALAPPDATA "Autodesk\webdeploy\production"
}

function Get-ActiveFusionRoot {
    $prod = Get-FusionProductionDir
    if (-not (Test-Path $prod)) {
        throw "Не найдена папка установки Fusion 360: $prod"
    }

    $ini = Get-ChildItem $prod -Recurse -Filter "FusionLauncher.exe.ini" -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($ini) {
        $cmd = Get-Content $ini.FullName | Where-Object { $_ -match "cmd\s*=" } | Select-Object -First 1
        if ($cmd -match "([0-9a-fA-F]{40})") {
            $root = Join-Path $prod $Matches[1]
            if (Test-Path (Join-Path $root "Fusion360.exe")) {
                return $root
            }
        }
    }

    $best = Get-ChildItem $prod -Directory | Where-Object {
        Test-Path (Join-Path $_.FullName "Fusion360.exe")
    } | Sort-Object {
        (Get-Item (Join-Path $_.FullName "Fusion360.exe")).VersionInfo.ProductVersion
    } -Descending | Select-Object -First 1

    if (-not $best) {
        throw "Не найден Fusion360.exe в $prod"
    }
    return $best.FullName
}

function Assert-FusionClosed {
    $procs = Get-Process -Name "Fusion360", "FusionLauncher" -ErrorAction SilentlyContinue
    if ($procs) {
        throw "Закройте Fusion 360 полностью и запустите установку снова."
    }
}

function Get-BackupRoot {
    param([string]$PackageRoot)
    Join-Path $PackageRoot "backup"
}

function Get-OriginalBackupDir {
    param([string]$PackageRoot)
    Join-Path (Get-BackupRoot $PackageRoot) "original"
}

function Copy-IfExists {
    param(
        [string]$Source,
        [string]$Destination
    )
    if (Test-Path $Source) {
        $destParent = Split-Path $Destination -Parent
        if (-not (Test-Path $destParent)) {
            New-Item -ItemType Directory -Path $destParent -Force | Out-Null
        }
        if (Test-Path $Source -PathType Container) {
            Copy-Item $Source $Destination -Recurse -Force
        } else {
            Copy-Item $Source $Destination -Force
        }
        return $true
    }
    return $false
}
