# Rebuilds every asset of the site: art -> Blender -> KTX2.
# One process at a time, below-normal priority, max 2 threads, memory capped.
# usage:  powershell -ExecutionPolicy Bypass -File build_all.ps1 [-Render]
# Nothing is written to C: - temp files go to G:, Blender runs in portable mode.
param([switch]$Render)
$ErrorActionPreference = 'Stop'
$Pipe    = $PSScriptRoot
$Root    = Split-Path $Pipe -Parent
$Out     = Join-Path $Pipe 'out'
$Site    = Join-Path $Root 'site\assets'
$Python  = 'D:\python\python.exe'
$Blender = 'G:\CDriveOffload\tools\blender-4.5.17-windows-x64\blender.exe'
$Basisu  = 'G:\CDriveOffload\tools\basisu\basisu.exe'
$Run     = Join-Path $Pipe 'run_throttled.ps1'
New-Item -ItemType Directory -Force $Out, $Site | Out-Null
$TmpDir = 'G:\CDriveOffload\tmp'; New-Item -ItemType Directory -Force $TmpDir | Out-Null
$env:TEMP = $TmpDir; $env:TMP = $TmpDir     # child processes write temp files to G:, not C:
New-Item -ItemType Directory -Force (Join-Path (Split-Path $Blender) 'portable') | Out-Null   # Blender keeps its config next to itself

function Assert-Step($log) {      # stop the build (and keep the logs) if a step crashed
    $err = "$log.err"
    if ((Test-Path $err) -and (Select-String -Path $err -Pattern 'Traceback|Error' -Quiet)) {
        "!! step failed, see $err"; Get-Content $err | Select-Object -Last 12; exit 1
    }
}

"== 1/3 drawing the art (Krita stand-in)"
& $Run -Exe $Python -ArgList '-I', "$Pipe\draw_assets.py", $Out, "$Root\site\fonts\PatrickHand-Regular.ttf" -Log "$Out\draw.log" -MaxMB 2500 | Select-Object -First 1
Assert-Step "$Out\draw.log"

"== 2/3 Blender: layout, pivots, camera path, GLB export"
$bArgs = @('-b', '--factory-startup', '-t', '2', '--python', "$Pipe\blender_build.py", '--', $Pipe, $Site)
if (-not $Render) { $bArgs += '--no-render' }
& $Run -Exe $Blender -ArgList $bArgs -Log "$Out\blender.log" -MaxMB 3000 | Select-Object -First 1
Select-String -Path "$Out\blender.log" -Pattern 'Traceback|Error:|exported|camera path' | ForEach-Object { '   ' + $_.Line }
if (Select-String -Path "$Out\blender.log", "$Out\blender.log.err" -Pattern 'Traceback' -Quiet -ErrorAction SilentlyContinue) { '!! Blender step failed, see blender.log'; exit 1 }

"== 3/3 compressing textures to KTX2"
& $Run -Exe $Python -ArgList '-I', "$Pipe\compress.py", $Basisu, $Out, $Site -Log "$Out\compress.log" -MaxMB 1500 | Select-Object -First 1
Assert-Step "$Out\compress.log"
Get-Content "$Out\compress.log" | ForEach-Object { '   ' + $_ }

# EEVEE preview renders make an (empty) shader cache under %LOCALAPPDATA%; remove it so nothing stays on C:
$bc = Join-Path $env:LOCALAPPDATA 'Blender Foundation'
if (Test-Path $bc) { Remove-Item $bc -Recurse -Force; '   removed Blender cache from C:' }
Remove-Item "$Out\*.log", "$Out\*.err", "$Out\*.blend1" -ErrorAction SilentlyContinue
Remove-Item (Join-Path $Pipe '__pycache__') -Recurse -Force -ErrorAction SilentlyContinue
