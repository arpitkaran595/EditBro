import fs from 'fs';
import path from 'path';
import { execFile } from 'child_process';

const TEMP_DIR = path.resolve('./temp');

function ensureTemp() {
  if (!fs.existsSync(TEMP_DIR)) fs.mkdirSync(TEMP_DIR, { recursive: true });
}

function runPowerShell(script) {
  return new Promise((resolve, reject) => {
    execFile(
      'powershell.exe',
      ['-NoProfile', '-NonInteractive', '-Command', script],
      { windowsHide: true, timeout: 30000 },
      (err, stdout, stderr) => {
        if (err) return reject(new Error(stderr?.trim() || err.message));
        resolve(stdout.trim());
      }
    );
  });
}

export async function captureScreenshot() {
  ensureTemp();
  const outPath = path.join(TEMP_DIR, `screenshot_${Date.now()}.png`);
  const escaped = outPath.replace(/'/g, "''");

  const ps = `
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$bounds = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
$bmp.Save('${escaped}', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose()
$bmp.Dispose()
Write-Output '${escaped}'
`;

  await runPowerShell(ps);
  return outPath;
}

export async function getPcStatus() {
  const ps = `
$os = Get-CimInstance Win32_OperatingSystem
$cpu = (Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average
$totalRam = [math]::Round($os.TotalVisibleMemorySize / 1MB, 1)
$freeRam = [math]::Round($os.FreePhysicalMemory / 1MB, 1)
$usedRam = [math]::Round($totalRam - $freeRam, 1)
$uptime = (Get-Date) - $os.LastBootUpTime
$disks = Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Used -ne $null -and $_.Free -ne $null } | ForEach-Object {
  "$($_.Name): $([math]::Round($_.Free / 1GB, 1)) GB free / $([math]::Round(($_.Used + $_.Free) / 1GB, 1)) GB"
}
$top = Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 5 | ForEach-Object {
  "• $($_.ProcessName) ($([math]::Round($_.WorkingSet64 / 1MB, 0)) MB)"
}
Write-Output "🖥️ PC System Status:"
Write-Output "• CPU Load: $([math]::Round($cpu, 0))%"
Write-Output "• RAM: $usedRam GB / $totalRam GB used"
Write-Output "• Uptime: $($uptime.Days)d $($uptime.Hours)h $($uptime.Minutes)m"
Write-Output ""
Write-Output "💾 Disk Space:"
$disks | ForEach-Object { Write-Output "• $_" }
Write-Output ""
Write-Output "🔥 Top Apps (by RAM):"
$top | ForEach-Object { Write-Output $_ }
`;
  return runPowerShell(ps);
}

export async function executePowerAction(action) {
  if (action === 'lock') {
    await runPowerShell('rundll32.exe user32.dll,LockWorkStation');
    return '🔒 PC screen locked.';
  }
  if (action === 'sleep') {
    await runPowerShell('Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.Application]::SetSuspendState("Suspend", $false, $false)');
    return '😴 Putting PC to sleep...';
  }
  if (action === 'shutdown') {
    await runPowerShell('shutdown /s /t 15');
    return '⏻ PC will shut down in 15 seconds.';
  }
  throw new Error(`Unknown power action: ${action}`);
}
