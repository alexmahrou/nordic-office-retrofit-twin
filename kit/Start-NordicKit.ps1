
param(
[Parameter(Mandatory)][string]$KitExe,
[Parameter(Mandatory)][string]$BaseApp,
[Parameter(Mandatory)][string]$ExtensionCache,
[switch]$Headless)
$ErrorActionPreference='Stop'
$env:NORDIC_TWIN_DIR=Split-Path -Parent $PSScriptRoot
$kit=(Resolve-Path -LiteralPath $KitExe).Path
$app=(Resolve-Path -LiteralPath $BaseApp).Path
$cache=(Resolve-Path -LiteralPath $ExtensionCache).Path
$runtime=Split-Path -Parent $app
$portable=Join-Path $PSScriptRoot 'portable'
New-Item -ItemType Directory -Force $portable | Out-Null
$kitArgs=@($app, '--portable-root', $portable,'--portable',
 '--ext-folder',$cache,
 '--ext-folder',(Join-Path $PSScriptRoot 'extensions'),
 '--/app/window/title=Nordic Office Twin',
 '--/app/enableStdoutOutput=1','--/log/flushStandardStreamOutput=1',
 '--enable','nordic.inspect')
if($Headless){$kitArgs+='--no-window'}
Push-Location $runtime
try { & $kit @kitArgs; exit $LASTEXITCODE } finally { Pop-Location }
