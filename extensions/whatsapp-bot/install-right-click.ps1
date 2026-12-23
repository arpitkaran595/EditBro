# Installs "Send to WhatsApp (Antigravity Boii)" into Windows Right-Click Context Menu & SendTo folder (no Admin needed!)
$botDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$vbsPath = Join-Path $botDir "send-context.vbs"

# 1. Classic Right-Click Context Menu for ALL files (HKCU:\Software\Classes\*\shell\SendToWhatsApp)
$regBase = "HKCU:\Software\Classes\*\shell\SendToWhatsApp"
$regCmd = "$regBase\command"
New-Item -Path $regCmd -Force | Out-Null
Set-ItemProperty -Path $regBase -Name "(Default)" -Value "Send to WhatsApp (Antigravity Boii)"
Set-ItemProperty -Path $regBase -Name "Icon" -Value "%SystemRoot%\System32\shell32.dll,258"
Set-ItemProperty -Path $regCmd -Name "(Default)" -Value "wscript.exe `"$vbsPath`" `"%1`""

# 2. Windows "Send to" Menu shortcut (%APPDATA%\Microsoft\Windows\SendTo)
$sendToDir = Join-Path $env:APPDATA "Microsoft\Windows\SendTo"
$lnkPath = Join-Path $sendToDir "WhatsApp (Antigravity Boii).lnk"
$shell = New-Object -ComObject WScript.Shell
$sc = $shell.CreateShortcut($lnkPath)
$sc.TargetPath = "wscript.exe"
$sc.Arguments = "`"$vbsPath`""
$sc.WorkingDirectory = $botDir
$sc.IconLocation = "$env:SystemRoot\System32\shell32.dll,258"
$sc.Description = "Send file directly to WhatsApp (Antigravity Boii)"
$sc.Save()

Write-Output "✅ Installed Right-Click menu & SendTo shortcut!"
