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
    $ni.Icon = if ($isError) { [System.Drawing.SystemIcons]::Warning } else { [System.Drawing.SystemIcons]::Information }
    $ni.Visible = $true
    $iconType = if ($isError) { [System.Windows.Forms.ToolTipIcon]::Warning } else { [System.Windows.Forms.ToolTipIcon]::Info }
    $ni.ShowBalloonTip(3500, $title, $msg, $iconType)
    Start-Sleep -Milliseconds 3800
    $ni.Visible = $false
    $ni.Dispose()
  } catch {}
}

if (-not (Test-Path -LiteralPath $FilePath)) {
  Show-Balloon "Google Drive Upload" "File not found: $FilePath" $true
  exit 1
}

# Load .env values (works cleanly for any user without hardcoded IDs!)
$envMap = @{}
$envFile = Join-Path $botDir ".env"
if (Test-Path $envFile) {
  foreach ($line in Get-Content $envFile) {
    $t = $line.Trim()
    if (-not $t -or $t.StartsWith("#")) { continue }
    $idx = $t.IndexOf("=")
    if ($idx -gt 0) {
      $k = $t.Substring(0, $idx).Trim()
      $v = $t.Substring($idx + 1).Trim()
      $envMap[$k] = $v
    }
  }
}

$fileName = Split-Path -Leaf $FilePath
$ext = ([System.IO.Path]::GetExtension($FilePath)).ToLowerInvariant()

$videoExts = @('.mp4','.mov','.mkv','.avi','.webm','.m4v','.wmv','.flv')
$imageExts = @('.png','.jpg','.jpeg','.webp','.gif')
$noteExts  = @('.txt','.md','.srt','.pdf','.doc','.docx','.json','.csv')

$category = "Projects"
$parentId = $envMap["GDRIVE_PERSONAL_PROJECTS_ID"]

if ($videoExts -contains $ext) {
  $category = "Videos"
  $parentId = $envMap["GDRIVE_PERSONAL_VIDEOS_ID"]
} elseif ($imageExts -contains $ext) {
  $category = "References"
  $parentId = $envMap["GDRIVE_PERSONAL_REFS_ID"]
} elseif ($noteExts -contains $ext) {
  $category = "Scripts & Notes"
  $parentId = $envMap["GDRIVE_PERSONAL_NOTES_ID"]
}

if (-not $parentId) {
  $parentId = $envMap["GDRIVE_PERSONAL_ROOT_ID"]
}

$gdriveExe = (Get-Command gdrive -ErrorAction SilentlyContinue).Source
if (-not $gdriveExe) {
  Show-Balloon "Google Drive Upload Failed" "gdrive CLI not found. Connect Google Drive plugin in Antigravity first." $true
  exit 1
}

$argsList = "mutate upload `"$FilePath`""
if ($parentId) {
  $argsList = "$argsList --parent `"$parentId`""
}

$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $gdriveExe
$psi.Arguments = $argsList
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
  Show-Balloon "Uploaded to Google Drive ☁️✅" "$fileName → Antigravity Personal / $category" $false
} else {
  $err = ($stderr.Trim(), $stdout.Trim() | Where-Object { $_ }) -join " "
  if (-not $err) { $err = "Upload failed (exit code $($proc.ExitCode))." }
  Show-Balloon "Google Drive Upload Failed" $err.Substring(0, [Math]::Min(180, $err.Length)) $true
}
