Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$botDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $botDir

# Prevent duplicate tray launchers
$mutexCreated = $false
$mutex = New-Object System.Threading.Mutex($true, "Global\AntigravityWhatsAppBotTray", [ref]$mutexCreated)
if (-not $mutexCreated) {
  exit 0
}

$logFile = Join-Path $botDir "bot.log"
$script:botProc = $null
$script:exiting = $false

function Create-TrayIconBitmap {
  $bmp = New-Object System.Drawing.Bitmap 32, 32
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
  $g.Clear([System.Drawing.Color]::Transparent)
  $bgBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 37, 211, 102))
  $g.FillEllipse($bgBrush, 2, 2, 28, 28)
  $font = New-Object System.Drawing.Font("Segoe UI", 13, [System.Drawing.FontStyle]::Bold)
  $fgBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 9, 13, 22))
  $sf = New-Object System.Drawing.StringFormat
  $sf.Alignment = [System.Drawing.StringAlignment]::Center
  $sf.LineAlignment = [System.Drawing.StringAlignment]::Center
  $g.DrawString("A", $font, $fgBrush, (New-Object System.Drawing.RectangleF(0, 1, 32, 31)), $sf)
  $g.Dispose()
  $hIcon = $bmp.GetHicon()
  $icon = [System.Drawing.Icon]::FromHandle($hIcon)
  return $icon
}

function Stop-BotProcess {
  if ($script:botProc -and -not $script:botProc.HasExited) {
    try { $script:botProc.Kill() } catch {}
  }
  Get-CimInstance Win32_Process -Filter "Name='node.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match '\bbot\.js\b' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
  $script:botProc = $null
}

function Start-BotProcess {
  Stop-BotProcess
  $nodeExe = (Get-Command node -ErrorAction SilentlyContinue).Source
  if (-not $nodeExe) { $nodeExe = "node" }

  $psi = New-Object System.Diagnostics.ProcessStartInfo
  $psi.FileName = $nodeExe
  $psi.Arguments = "bot.js"
  $psi.WorkingDirectory = $botDir
  $psi.UseShellExecute = $false
  $psi.CreateNoWindow = $true
  $psi.WindowStyle = [System.Diagnostics.ProcessWindowStyle]::Hidden
  $psi.RedirectStandardOutput = $true
  $psi.RedirectStandardError = $true

  $proc = New-Object System.Diagnostics.Process
  $proc.StartInfo = $psi

  $logAction = {
    if ($EventArgs.Data) {
      Add-Content -Path $Event.MessageData -Value $EventArgs.Data -ErrorAction SilentlyContinue
    }
  }
  Register-ObjectEvent -InputObject $proc -EventName OutputDataReceived -Action $logAction -MessageData $logFile | Out-Null
  Register-ObjectEvent -InputObject $proc -EventName ErrorDataReceived -Action $logAction -MessageData $logFile | Out-Null

  [void]$proc.Start()
  $proc.BeginOutputReadLine()
  $proc.BeginErrorReadLine()
  $script:botProc = $proc
}

$tray = New-Object System.Windows.Forms.NotifyIcon
$tray.Icon = Create-TrayIconBitmap
$tray.Text = "Antigravity WhatsApp Bot (Online)"
$tray.Visible = $true

$menu = New-Object System.Windows.Forms.ContextMenuStrip

$statusItem = $menu.Items.Add("Status: Starting...")
$statusItem.Enabled = $false
$menu.Items.Add("-") | Out-Null

$restartItem = $menu.Items.Add("🔄 Restart Bot")
$restartItem.Add_Click({
  $statusItem.Text = "Status: Restarting..."
  Start-BotProcess
})

$logsItem = $menu.Items.Add("📜 Open Bot Log")
$logsItem.Add_Click({
  if (-not (Test-Path $logFile)) { New-Item -ItemType File -Path $logFile -Force | Out-Null }
  Start-Process notepad.exe $logFile
})

$folderItem = $menu.Items.Add("📁 Open Bot Folder")
$folderItem.Add_Click({
  Start-Process explorer.exe $botDir
})

$menu.Items.Add("-") | Out-Null
$exitItem = $menu.Items.Add("🛑 Stop & Exit")
$exitItem.Add_Click({
  $script:exiting = $true
  $timer.Stop()
  Stop-BotProcess
  $tray.Visible = $false
  $tray.Dispose()
  $mutex.ReleaseMutex()
  [System.Windows.Forms.Application]::Exit()
})

$tray.ContextMenuStrip = $menu

# Health & auto-restart watchdog every 8 seconds (recovers from crashes, sleep/wake & Wi-Fi drops)
$script:unhealthyTicks = 0
$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 8000
$timer.Add_Tick({
  if ($script:exiting) { return }
  if (-not $script:botProc -or $script:botProc.HasExited) {
    $script:unhealthyTicks = 0
    $statusItem.Text = "Status: Auto-restarting..."
    $tray.Text = "Antigravity WhatsApp Bot (Restarting)"
    Start-BotProcess
    return
  }
  try {
    $h = Invoke-RestMethod -Uri "http://127.0.0.1:3847/health" -TimeoutSec 2
    if ($h.connected) {
      $script:unhealthyTicks = 0
      $statusItem.Text = "Status: Online ✅"
      $tray.Text = "Antigravity WhatsApp Bot (Online)"
    } else {
      $script:unhealthyTicks += 1
      $statusItem.Text = "Status: Connecting... ($($script:unhealthyTicks))"
      $tray.Text = "Antigravity WhatsApp Bot (Connecting)"
    }
  } catch {
    $script:unhealthyTicks += 1
    $statusItem.Text = "Status: Starting... ($($script:unhealthyTicks))"
  }

  # If disconnected/unreachable for ~64s (8 ticks), auto-restart cleanly
  if ($script:unhealthyTicks -ge 8) {
    $script:unhealthyTicks = 0
    $statusItem.Text = "Status: Reconnecting..."
    $tray.Text = "Antigravity WhatsApp Bot (Reconnecting)"
    Start-BotProcess
  }
})

Start-BotProcess
$timer.Start()

[System.Windows.Forms.Application]::Run()
