<#
.SYNOPSIS
    Добавляет или удаляет Telegram-бота «Лаборатория Павла Галкина» из автозагрузки Windows.
.EXAMPLE
    .\install_autostart.ps1
    .\install_autostart.ps1 -Uninstall
#>
param(
    [switch]$Uninstall
)

$startupDir = [Environment]::GetFolderPath('Startup')
$shortcutPath = Join-Path $startupDir 'LabPavelGalkinShopBot.lnk'
$vbsPath = Join-Path $PSScriptRoot 'run_bot_silent.vbs'

if ($Uninstall) {
    if (Test-Path $shortcutPath) {
        Remove-Item $shortcutPath -Force
        Write-Host "[OK] Автозагрузка бота удалена: $shortcutPath" -ForegroundColor Yellow
    } else {
        Write-Host "Ярлык автозагрузки не найден."
    }
    exit 0
}

$wsh = New-Object -ComObject WScript.Shell
$sc = $wsh.CreateShortcut($shortcutPath)
$sc.TargetPath = 'wscript.exe'
$sc.Arguments = "`"$vbsPath`""
$sc.WorkingDirectory = $PSScriptRoot
$sc.Description = 'Telegram-бот магазина Лаборатория Павла Галкина'
$sc.Save()

Write-Host "[OK] Бот добавлен в автозагрузку Windows: $shortcutPath" -ForegroundColor Green
Write-Host "Логи работы будут сохраняться в $(Join-Path $PSScriptRoot 'bot.log')"
