import fs from 'fs';
import path from 'path';
import { spawn, execFile } from 'child_process';

const DRIVE_UPLOAD_FOLDER =
  (process.env.DRIVE_UPLOAD_FOLDER || '').trim();

function resolveYtDlp() {
  const fallback = path.join(
    process.env.LOCALAPPDATA || '',
    'Programs',
    'Python',
    'Python311',
    'Scripts',
    'yt-dlp.exe'
  );
  if (fs.existsSync(fallback)) return fallback;
  return 'yt-dlp';
}

// --- 1. Clipboard Sync (Phone <-> PC) ---
export function setPcClipboard(text) {
  return new Promise((resolve, reject) => {
    const child = spawn(
      'powershell.exe',
      [
        '-NoProfile',
        '-NonInteractive',
        '-Command',
        '[Console]::InputEncoding = [System.Text.Encoding]::UTF8; $input | Out-String | ForEach-Object { $_.TrimEnd("`r","`n") } | Set-Clipboard',
      ],
      { windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'] }
    );

    let stderr = '';
    child.stderr.on('data', (d) => {
      stderr += d.toString();
    });
    child.on('error', reject);
    child.on('close', (code) => {
      if (code === 0) resolve();
      else reject(new Error(stderr.trim() || `Set-Clipboard exited with code ${code}`));
    });

    child.stdin.write(text, 'utf8');
    child.stdin.end();
  });
}

export function getPcClipboard() {
  return new Promise((resolve, reject) => {
    execFile(
      'powershell.exe',
      [
        '-NoProfile',
        '-NonInteractive',
        '-Command',
        '[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; Get-Clipboard -Raw',
      ],
      { windowsHide: true, timeout: 10000 },
      (err, stdout, stderr) => {
        if (err) return reject(new Error(stderr?.trim() || err.message));
        resolve(stdout.trim());
      }
    );
  });
}

// --- 2. YouTube / Reel / Social Video Downloader (yt-dlp) ---
export function downloadFromUrl(url, outDir, audioOnly = false) {
  if (!fs.existsSync(outDir)) fs.mkdirSync(outDir, { recursive: true });
  const exe = resolveYtDlp();
  const stamp = Date.now();
  const template = path.join(outDir, `%(title).60s_${stamp}.%(ext)s`);

  const args = audioOnly
    ? ['-x', '--audio-format', 'mp3', '--no-playlist', '-o', template, '--print', 'after_move:filepath', url]
    : [
        '-f',
        'bv*[ext=mp4][height<=1080]+ba[ext=m4a]/b[ext=mp4]/b',
        '--merge-output-format',
        'mp4',
        '--no-playlist',
        '-o',
        template,
        '--print',
        'after_move:filepath',
        url,
      ];

  return new Promise((resolve, reject) => {
    const child = spawn(exe, args, {
      windowsHide: true,
      stdio: ['ignore', 'pipe', 'pipe'],
    });

    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (d) => {
      stdout += d.toString();
    });
    child.stderr.on('data', (d) => {
      stderr += d.toString();
    });

    const timer = setTimeout(() => {
      child.kill();
      reject(new Error('Download timed out (5 min).'));
    }, 300000);

    child.on('error', (err) => {
      clearTimeout(timer);
      reject(err);
    });

    child.on('close', (code) => {
      clearTimeout(timer);
      if (code === 0) {
        const lines = stdout
          .split(/\r?\n/)
          .map((l) => l.trim())
          .filter(Boolean);
        const filePath = lines[lines.length - 1];
        if (filePath && fs.existsSync(filePath)) {
          resolve(filePath);
        } else {
          reject(new Error('Download finished, but output file path could not be detected.'));
        }
      } else {
        reject(new Error(stderr.slice(-500).trim() || `yt-dlp exited with code ${code}`));
      }
    });
  });
}

// --- 3. Google Drive Upload / Backup (G:\My Drive) ---
export function uploadToGoogleDrive(sourcePath) {
  if (!fs.existsSync(sourcePath)) {
    throw new Error(`Source file not found:\n${sourcePath}`);
  }
  const driveRoot = path.parse(DRIVE_UPLOAD_FOLDER).root;
  if (!fs.existsSync(driveRoot)) {
    throw new Error(`Google Drive (${driveRoot}) is not mounted right now.`);
  }
  if (!fs.existsSync(DRIVE_UPLOAD_FOLDER)) {
    fs.mkdirSync(DRIVE_UPLOAD_FOLDER, { recursive: true });
  }

  const fileName = path.basename(sourcePath);
  const destPath = path.join(DRIVE_UPLOAD_FOLDER, fileName);
  fs.copyFileSync(sourcePath, destPath);
  const sizeMB = fs.statSync(destPath).size / (1024 * 1024);

  return { destPath, fileName, sizeMB };
}

export { DRIVE_UPLOAD_FOLDER };
