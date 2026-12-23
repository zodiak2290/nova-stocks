$startup = [Environment]::GetFolderPath("Startup")
$link = Join-Path $startup "NOVA Stocks.lnk"
if (Test-Path $link) { Remove-Item $link -Force; Write-Host "NOVA Stocks startup disabled." -ForegroundColor Green }
else { Write-Host "NOVA Stocks startup was already disabled." }
