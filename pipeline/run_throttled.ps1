# Runs one command at below-normal priority, caps numeric-library threads,
# reports peak RAM, and kills it if it goes over the memory limit. Keeps the laptop cool.
# usage: powershell -File run_throttled.ps1 -Exe <path> -ArgList <arg1>,<arg2> -Log <file> [-MaxMB 3000]
param([string]$Exe, [string[]]$ArgList = @(), [string]$Log, [int]$MaxMB = 3000)
$env:OMP_NUM_THREADS = '1'; $env:OPENBLAS_NUM_THREADS = '1'; $env:MKL_NUM_THREADS = '1'
$quoted = $ArgList | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }
$proc = Start-Process -FilePath $Exe -ArgumentList $quoted -NoNewWindow -PassThru `
        -RedirectStandardOutput $Log -RedirectStandardError ($Log + '.err')
try { $proc.PriorityClass = 'BelowNormal' } catch {}
$peak = 0
while (-not $proc.HasExited) {
  try { $proc.Refresh(); $peak = [Math]::Max($peak, $proc.WorkingSet64) } catch {}
  if ($peak -gt $MaxMB * 1MB) { Stop-Process -Id $proc.Id -Force; "KILLED: over $MaxMB MB"; break }
  Start-Sleep -Milliseconds 700
}
$proc.WaitForExit()
"exit=$($proc.ExitCode) peakRAM=$([Math]::Round($peak / 1MB))MB"
if (Test-Path ($Log + '.err')) { Get-Content ($Log + '.err') -Tail 20 }
Get-Content $Log -Tail 12
