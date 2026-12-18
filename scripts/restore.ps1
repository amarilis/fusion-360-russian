# Возвращает язык Fusion 360 к состоянию до установки русификатора.
param(
    [string]$PackageRoot = (Split-Path $PSScriptRoot -Parent)
)

. (Join-Path $PSScriptRoot "common.ps1")
Assert-FusionClosed

$original = Get-OriginalBackupDir $PackageRoot
$metaPath = Join-Path $original "backup-info.json"
if (-not (Test-Path $metaPath)) {
    throw "Бэкап не найден. Сначала должна быть выполнена установка русификатора."
}

$meta = Get-Content $metaPath -Raw -Encoding UTF8 | ConvertFrom-Json
$fusionRoot = Get-ActiveFusionRoot
Write-Host "Восстановление языка для сборки: $fusionRoot"

$dstRu = Join-Path $fusionRoot "StringTable\ru-RU"
if (Test-Path $dstRu) {
    Remove-Item $dstRu -Recurse -Force
}
if ($meta.hadRuStringTable) {
    Copy-IfExists (Join-Path $original "StringTable-ru-RU") $dstRu | Out-Null
}

$camDst = Join-Path $fusionRoot "Applications\CAM360\Data\Translations\russian_ru.xml"
if (Test-Path $camDst) {
    Remove-Item $camDst -Force
}
if ($meta.hadCamRussian) {
    Copy-IfExists (Join-Path $original "russian_ru.xml") $camDst | Out-Null
}

$flagsDst = Join-Path $fusionRoot "Applications\CAM360\Data\Translations\featureflags.ru.xml"
if (Test-Path $flagsDst) {
    Remove-Item $flagsDst -Force
}
if ($meta.hadCamFlagsRu) {
    Copy-IfExists (Join-Path $original "featureflags.ru.xml") $flagsDst | Out-Null
}

$helpDst = Join-Path $fusionRoot "NeuCAM\UI\NeuCAMUI\Resources\Help\ru-html"
if (Test-Path $helpDst) {
    Remove-Item $helpDst -Recurse -Force
}
if ($meta.hadCamHelpRu) {
    Copy-IfExists (Join-Path $original "ru-html") $helpDst | Out-Null
}

$frameDst = Join-Path $fusionRoot "NeuCAM\UI\NeuCAMUI\Resources\Help\ru-html.html"
if ((Test-Path $frameDst) -and -not $meta.hadCamHelpRu) {
    Remove-Item $frameDst -Force
}

$optionsSrc = Join-Path $original "Options"
$optionsDst = Join-Path $env:APPDATA "Autodesk\Neutron Platform\Options"
if (Test-Path $optionsSrc) {
    Copy-Item $optionsSrc $optionsDst -Recurse -Force
    Write-Host "Восстановлены пользовательские настройки Fusion, включая язык."
}

Write-Host "Текущий язык восстановлен из бэкапа. Запустите Fusion 360."
