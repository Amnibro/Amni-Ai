param([string]$Dir = "$env:LOCALAPPDATA\Amni-Ai")
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Write-Host "[amni-ai] installing to $Dir"
New-Item -ItemType Directory -Force -Path $Dir | Out-Null
foreach ($f in @('amni-ai.exe', 'amni-amem.exe', 'sqlite3.dll', 'README.txt')) {
    $s = Join-Path $here $f
    if (Test-Path $s) { Copy-Item $s (Join-Path $Dir $f) -Force; Unblock-File (Join-Path $Dir $f) }
}
$p = [Environment]::GetEnvironmentVariable('Path', 'User')
if (($p -split ';') -notcontains $Dir) {
    [Environment]::SetEnvironmentVariable('Path', ((@($p, $Dir) | Where-Object { $_ }) -join ';'), 'User')
    Write-Host "[amni-ai] added $Dir to your user PATH. Open a new terminal to use it."
}
Write-Host "[amni-ai] installed. Run: amni-ai"
