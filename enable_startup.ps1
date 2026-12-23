$ErrorActionPreference = "Stop"
$pythonw = Join-Path $PSScriptRoot ".venv\Scripts\pythonw.exe"
$script = Join-Path $PSScriptRoot "nova_stocks.py"
if (-not (Test-Path $pythonw)) { throw "Run install.bat first." }
$startup = [Environment]::GetFolderPath("Startup")
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $startup "NOVA Stocks.lnk"))
$shortcut.TargetPath = $pythonw
$shortcut.Arguments = '"' + $script + '"'
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.Description = "Start NOVA Stocks with Windows"
$shortcut.Save()
Write-Host "NOVA Stocks will start when you sign in to Windows." -ForegroundColor Green
