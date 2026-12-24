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

# 3. Classic Right-Click Context Menu: Upload to Google Drive (auto-categorized)
$driveVbs = Join-Path $botDir "drive-context.vbs"
$driveRegBase = "HKCU:\Software\Classes\*\shell\UploadToGoogleDrive"
$driveRegCmd = "$driveRegBase\command"
New-Item -Path $driveRegCmd -Force | Out-Null
Set-ItemProperty -Path $driveRegBase -Name "(Default)" -Value "Upload to Google Drive (Antigravity Personal)"
Set-ItemProperty -Path $driveRegBase -Name "Icon" -Value "%SystemRoot%\System32\shell32.dll,244"
Set-ItemProperty -Path $driveRegCmd -Name "(Default)" -Value "wscript.exe `"$driveVbs`" `"%1`""

# 4. Windows "Send to" Menu shortcut for Google Drive
$driveLnk = Join-Path $sendToDir "Google Drive (Antigravity Personal).lnk"
$sc2 = $shell.CreateShortcut($driveLnk)
$sc2.TargetPath = "wscript.exe"
$sc2.Arguments = "`"$driveVbs`""
$sc2.WorkingDirectory = $botDir
$sc2.IconLocation = "$env:SystemRoot\System32\shell32.dll,244"
$sc2.Description = "Upload file directly to Google Drive (auto-categorized)"
$sc2.Save()

Write-Output "✅ Installed Right-Click menus & SendTo shortcuts for WhatsApp + Google Drive!"
