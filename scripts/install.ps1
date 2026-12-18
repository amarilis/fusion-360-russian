# Устанавливает русский язык в активную сборку Fusion 360.
param(
    [string]$PackageRoot = (Split-Path $PSScriptRoot -Parent)
)

. (Join-Path $PSScriptRoot "common.ps1")
Assert-FusionClosed

$fusionRoot = Get-ActiveFusionRoot
Write-Host "Активная сборка Fusion: $fusionRoot"

& (Join-Path $PSScriptRoot "backup.ps1") -PackageRoot $PackageRoot

$srcRu = Join-Path $PackageRoot "files\ru-RU"
if (-not (Test-Path $srcRu)) {
    throw "Не найдены файлы перевода: $srcRu. Сначала выполните tools\generate_ru.py"
}

$dstRu = Join-Path $fusionRoot "StringTable\ru-RU"
if (Test-Path $dstRu) {
    Remove-Item $dstRu -Recurse -Force
}
New-Item -ItemType Directory -Path $dstRu -Force | Out-Null
Copy-Item (Join-Path $srcRu "*") $dstRu -Force

$xmlCount = @(Get-ChildItem $dstRu -Filter *.xml).Count
Write-Host "Установлено файлов StringTable ru-RU: $xmlCount"

$camSrc = Join-Path $PackageRoot "files\russian_ru.xml"
$camDstDir = Join-Path $fusionRoot "Applications\CAM360\Data\Translations"
if ((Test-Path $camSrc) -and (Test-Path $camDstDir)) {
    Copy-Item $camSrc (Join-Path $camDstDir "russian_ru.xml") -Force
    Write-Host "Установлен перевод Manufacture (CAM)."
}

$flagsSrc = Join-Path $PackageRoot "files\featureflags.ru.xml"
if ((Test-Path $flagsSrc) -and (Test-Path $camDstDir)) {
    Copy-Item $flagsSrc (Join-Path $camDstDir "featureflags.ru.xml") -Force
}

$helpSrc = Join-Path $PackageRoot "files\ru-html"
$helpDst = Join-Path $fusionRoot "NeuCAM\UI\NeuCAMUI\Resources\Help\ru-html"
if (Test-Path $helpSrc) {
    if (Test-Path $helpDst) {
        Remove-Item $helpDst -Recurse -Force
    }
    Copy-Item $helpSrc $helpDst -Recurse -Force
    Write-Host "Установлена русская справка Manufacture."
}

$frameSrc = Join-Path $PackageRoot "files\ru-html.html"
$frameDst = Join-Path $fusionRoot "NeuCAM\UI\NeuCAMUI\Resources\Help\ru-html.html"
if (Test-Path $frameSrc) {
    Copy-Item $frameSrc $frameDst -Force
}

Write-Host ""
Write-Host "Готово. Запустите Fusion 360."
Write-Host "Если интерфейс остался английским: Настройки → Общие → Язык интерфейса → Русский → перезапуск."
