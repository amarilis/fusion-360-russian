# Создаёт резервную копию текущего языка Fusion 360.
param(
    [string]$PackageRoot = (Split-Path $PSScriptRoot -Parent)
)

. (Join-Path $PSScriptRoot "common.ps1")

$fusionRoot = Get-ActiveFusionRoot
$original = Get-OriginalBackupDir $PackageRoot
$metaPath = Join-Path $original "backup-info.json"

if (Test-Path $metaPath) {
    Write-Host "Исходный бэкап уже существует: $original"
    return
}

New-Item -ItemType Directory -Path $original -Force | Out-Null

$optionsSrc = Join-Path $env:APPDATA "Autodesk\Neutron Platform\Options"
Copy-IfExists $optionsSrc (Join-Path $original "Options") | Out-Null

$stringRu = Join-Path $fusionRoot "StringTable\ru-RU"
$hadRu = Test-Path $stringRu
if ($hadRu) {
    Copy-IfExists $stringRu (Join-Path $original "StringTable-ru-RU") | Out-Null
}

$camRu = Join-Path $fusionRoot "Applications\CAM360\Data\Translations\russian_ru.xml"
$hadCam = Test-Path $camRu
if ($hadCam) {
    Copy-IfExists $camRu (Join-Path $original "russian_ru.xml") | Out-Null
}

$flagsRu = Join-Path $fusionRoot "Applications\CAM360\Data\Translations\featureflags.ru.xml"
$hadFlags = Test-Path $flagsRu
if ($hadFlags) {
    Copy-IfExists $flagsRu (Join-Path $original "featureflags.ru.xml") | Out-Null
}

$helpRu = Join-Path $fusionRoot "NeuCAM\UI\NeuCAMUI\Resources\Help\ru-html"
$hadHelp = Test-Path $helpRu
if ($hadHelp) {
    Copy-IfExists $helpRu (Join-Path $original "ru-html") | Out-Null
}

$info = [ordered]@{
    createdAt     = (Get-Date).ToString("s")
    fusionRoot    = $fusionRoot
    fusionVersion = (Get-Item (Join-Path $fusionRoot "Fusion360.exe")).VersionInfo.ProductVersion
    hadRuStringTable = $hadRu
    hadCamRussian    = $hadCam
    hadCamFlagsRu    = $hadFlags
    hadCamHelpRu     = $hadHelp
    windowsUiCulture = [System.Globalization.CultureInfo]::CurrentUICulture.Name
}
$info | ConvertTo-Json | Set-Content -Path $metaPath -Encoding UTF8

Write-Host "Бэкап текущего языка сохранён в $original"
