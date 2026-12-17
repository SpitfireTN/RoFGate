# RoFGate installer for Windows (run it by double-clicking install.bat).
# Copies the program to %LOCALAPPDATA%\RoFGate and puts two icons on the desktop.
# Run it again to update; your gateway.cfg is never touched.
$ErrorActionPreference = 'Stop'
$src = $PSScriptRoot
$app = Join-Path $env:LOCALAPPDATA 'RoFGate'

# "py" is the launcher from python.org. (A bare "python" may be the Microsoft Store stub.)
$py = $null
if (Get-Command py -ErrorAction SilentlyContinue) {
    $py = (& py -3 -c "import sys; print(sys.executable if sys.version_info >= (3, 9) else '')")
}
if (-not $py) {
    Write-Host "Python 3.9 or newer is needed. Get it from https://www.python.org/downloads/"
    Write-Host "or run:  winget install Python.Python.3.13"
    Write-Host "then double-click install.bat again."
    exit 1
}
$pyw = Join-Path (Split-Path $py) 'pythonw.exe'

Write-Host "Installing RoFGate to $app"
New-Item -ItemType Directory -Force $app | Out-Null
$files = 'bbs_gateway.py', 'petscii_tables.py', 'rofgate_config.py', 'rofgate_dashboard.py',
         'rofgate_start.py', 'setup_rofgate.py', 'rofgate_live.py', 'gateway.cfg.example', 'allowlist.txt.example',
         'denylist.txt.example', 'LICENSE', 'README.md', 'rofgate.ico'
foreach ($f in $files) {
    Copy-Item (Join-Path $src $f) $app -Force
    Unblock-File (Join-Path $app $f)
}

$desktop = [Environment]::GetFolderPath('Desktop')
$shell = New-Object -ComObject WScript.Shell
function New-Icon($name, $program, $script) {
    $lnk = $shell.CreateShortcut((Join-Path $desktop "$name.lnk"))
    $lnk.TargetPath = $program
    $lnk.Arguments = '"' + (Join-Path $app $script) + '"'
    $lnk.WorkingDirectory = $app
    $lnk.IconLocation = Join-Path $app 'rofgate.ico'
    $lnk.Save()
}
New-Icon 'RoFGate Dashboard' $pyw 'rofgate_dashboard.py'
New-Icon 'RoFGate Start' $py 'rofgate_start.py'
Write-Host "Done. Two icons are on your desktop. Opening the dashboard..."
Start-Process $pyw -ArgumentList ('"' + (Join-Path $app 'rofgate_dashboard.py') + '"')
