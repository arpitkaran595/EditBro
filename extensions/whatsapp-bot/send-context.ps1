param(
  [Parameter(Mandatory = $true)]
  [string]$FilePath
)

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$botDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $botDir

function Show-Balloon($title, $msg, $isError = $false) {
  try {
    $ni = New-Object System.Windows.Forms.NotifyIcon
    $ni.Icon = [System.Drawing.SystemIcons]::Information
    if ($isError) { $ni.Icon = [System.Drawing.SystemIcons]::Warning }
    $ni.Visible = $true
    $ni.ShowBalloonTip(3500, $title, $msg, $(if ($isError) { [System.Windows.Forms.ToolTipIcon]::Warning } else { [System.Windows.Forms.ToolTipIcon]::Info }))
    Start-Sleep -Milliseconds 3800
    $ni.Visible = $false
    $ni.Dispose()
  } catch {}
}

if (-not (Test-Path -LiteralPath $FilePath)) {
  Show-Balloon "WhatsApp Bot" "File not found: $FilePath" $true
  exit 1
}

$fileName = Split-Path -Leaf $FilePath
$nodeExe = (Get-Command node -ErrorAction SilentlyContinue).Source
if (-not $nodeExe) { $nodeExe = "node" }

$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $nodeExe
$psi.Arguments = "send.js --text `"📎 $fileName`" --file `"$FilePath`""
$psi.WorkingDirectory = $botDir
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true

$proc = [System.Diagnostics.Process]::Start($psi)
$stdout = $proc.StandardOutput.ReadToEnd()
$stderr = $proc.StandardError.ReadToEnd()
$proc.WaitForExit()

if ($proc.ExitCode -eq 0) {
  Show-Balloon "Sent to WhatsApp ✅" "$fileName sent to Antigravity Boii!" $false
} else {
  $err = ($stderr.Trim(), $stdout.Trim() | Where-Object { $_ }) -join " "
  if (-not $err) { $err = "Make sure the System Tray WhatsApp Bot is running." }
  Show-Balloon "WhatsApp Send Failed" $err.Substring(0, [Math]::Min(180, $err.Length)) $true
}
