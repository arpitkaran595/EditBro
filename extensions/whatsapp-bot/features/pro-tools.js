import fs from 'fs';
import path from 'path';
import os from 'os';
import { spawn, execFile } from 'child_process';

const TEMP_DIR = path.resolve('./temp');
const IDEAS_FILE = path.resolve('./ideas.md');

function ensureTemp() {
  if (!fs.existsSync(TEMP_DIR)) fs.mkdirSync(TEMP_DIR, { recursive: true });
}

function resolveWhisperExe() {
  const fallback = path.join(
    process.env.LOCALAPPDATA || '',
    'Programs',
    'Python',
    'Python311',
    'Scripts',
    'whisper.exe'
  );
  if (fs.existsSync(fallback)) return fallback;
  return 'whisper';
}

// --- 1. Generate SRT Subtitles for a Video (Whisper) ---
export function generateSubtitles(videoPath) {
  const exe = resolveWhisperExe();
  const outDir = path.dirname(videoPath);
  const baseName = path.basename(videoPath, path.extname(videoPath));
  const srtPath = path.join(outDir, `${baseName}.srt`);

  return new Promise((resolve, reject) => {
    const args = [
      videoPath,
      '--model',
      process.env.WHISPER_MODEL || 'base',
      '--output_format',
      'srt',
      '--output_dir',
      outDir,
      '--fp16',
      'False',
    ];

    const child = spawn(exe, args, {
      windowsHide: true,
      stdio: ['ignore', 'pipe', 'pipe'],
    });

    let stderr = '';
    child.stderr.on('data', (d) => {
      stderr += d.toString();
    });

    const timer = setTimeout(() => {
      child.kill();
      reject(new Error('Subtitle generation timed out (5 min).'));
    }, 300000);

    child.on('error', (err) => {
      clearTimeout(timer);
      reject(err);
    });

    child.on('close', (code) => {
      clearTimeout(timer);
      if (code === 0 && fs.existsSync(srtPath)) {
        resolve(srtPath);
      } else {
        reject(new Error(stderr.slice(-500).trim() || `Whisper exited with code ${code}`));
      }
    });
  });
}

// --- 2. Smart 9:16 Reel / Short Repurposer (FFmpeg) ---
export function convertToReel(inputPath, maxSeconds = 60) {
  ensureTemp();
  const base = path.basename(inputPath, path.extname(inputPath));
  const outPath = path.join(TEMP_DIR, `${base}_reel_${Date.now()}.mp4`);

  return new Promise((resolve, reject) => {
    // Center-crop to 9:16 aspect ratio and scale to 1080x1920
    const vf = "crop='min(iw,ih*9/16)':'min(ih,iw*16/9)',scale=1080:1920:flags=lanczos,setsar=1";
    const args = [
      '-y',
      '-i', inputPath,
      '-t', String(maxSeconds),
      '-vf', vf,
      '-c:v', 'libx264',
      '-crf', '26',
      '-preset', 'fast',
      '-c:a', 'aac',
      '-b:a', '128k',
      '-movflags', '+faststart',
      outPath,
    ];

    const child = spawn('ffmpeg', args, {
      windowsHide: true,
      stdio: ['ignore', 'pipe', 'pipe'],
    });

    let stderr = '';
    child.stderr.on('data', (d) => {
      stderr += d.toString();
    });

    const timer = setTimeout(() => {
      child.kill();
      reject(new Error('Reel conversion timed out (3 min).'));
    }, 180000);

    child.on('error', (err) => {
      clearTimeout(timer);
      reject(err);
    });

    child.on('close', (code) => {
      clearTimeout(timer);
      if (code === 0 && fs.existsSync(outPath)) resolve(outPath);
      else reject(new Error(stderr.slice(-500).trim() || `FFmpeg exited with code ${code}`));
    });
  });
}

// --- 3. Personal Second Brain / Idea Vault ---
export function addIdea(text) {
  if (!fs.existsSync(IDEAS_FILE)) {
    fs.writeFileSync(IDEAS_FILE, '# 💡 Personal Idea Vault\n\n', 'utf8');
  }
  const stamp = new Date().toLocaleString();
  fs.appendFileSync(IDEAS_FILE, `- **[${stamp}]** ${text.trim()}\n`, 'utf8');
  return IDEAS_FILE;
}

export function getIdeas(filter = '', limit = 20) {
  if (!fs.existsSync(IDEAS_FILE)) return [];
  const lines = fs
    .readFileSync(IDEAS_FILE, 'utf8')
    .split(/\r?\n/)
    .filter((l) => l.startsWith('- '));

  const matched = filter
    ? lines.filter((l) => l.toLowerCase().includes(filter.toLowerCase()))
    : lines;

  return matched.slice(-limit).reverse();
}

// --- 4. Website / App Launcher ---
const SAFE_APPS = {
  chrome: 'chrome',
  edge: 'msedge',
  notepad: 'notepad',
  calc: 'calc',
  explorer: 'explorer',
  code: 'code',
  vscode: 'code',
  blender: 'blender',
  obs: 'obs64',
  spotify: 'spotify',
};

export function openAppOrUrl(target) {
  const clean = target.trim();
  const lower = clean.toLowerCase();

  let cmdTarget = '';
  if (/^https?:\/\/\S+$/i.test(clean)) {
    cmdTarget = clean;
  } else if (SAFE_APPS[lower]) {
    cmdTarget = SAFE_APPS[lower];
  } else {
    throw new Error(
      `Unsupported app "${clean}". Supported apps: ${Object.keys(SAFE_APPS).join(', ')} — or pass any https:// URL.`
    );
  }

  return new Promise((resolve, reject) => {
    execFile(
      'powershell.exe',
      ['-NoProfile', '-NonInteractive', '-Command', `Start-Process '${cmdTarget.replace(/'/g, "''")}'`],
      { windowsHide: true, timeout: 10000 },
      (err, _out, stderr) => {
        if (err) return reject(new Error(stderr?.trim() || err.message));
        resolve(cmdTarget);
      }
    );
  });
}

// --- 5. Instant File Search ---
export function searchFilesOnPc(keyword, searchRoots, maxResults = 15) {
  const q = keyword.toLowerCase().trim();
  const results = [];
  const skipDirs = new Set(['node_modules', '.git', '$RECYCLE.BIN', 'System Volume Information', 'AppData']);

  function walk(dir, depth) {
    if (depth > 4 || results.length >= maxResults * 3) return;
    let entries;
    try {
      entries = fs.readdirSync(dir, { withFileTypes: true });
    } catch {
      return;
    }
    for (const e of entries) {
      if (e.isDirectory()) {
        if (!skipDirs.has(e.name)) walk(path.join(dir, e.name), depth + 1);
      } else if (e.isFile()) {
        if (e.name.toLowerCase().includes(q)) {
          const fullPath = path.join(dir, e.name);
          try {
            const st = fs.statSync(fullPath);
            results.push({
              name: e.name,
              fullPath,
              sizeMB: st.size / (1024 * 1024),
              mtimeMs: st.mtimeMs,
            });
          } catch {}
        }
      }
    }
  }

  for (const root of searchRoots) {
    if (root && fs.existsSync(root)) walk(root, 0);
  }

  results.sort((a, b) => b.mtimeMs - a.mtimeMs);
  return results.slice(0, maxResults);
}

// --- 6. Low Disk Space Monitor & Temp Cleaner ---
export function checkLowDiskSpace(thresholdGB = 15) {
  return new Promise((resolve) => {
    const ps = `
Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Free -ne $null -and ($_.Name -eq 'C' -or $_.Name -eq 'D') } | ForEach-Object {
  $freeGB = [math]::Round($_.Free / 1GB, 1)
  if ($freeGB -lt ${thresholdGB}) {
    Write-Output "$($_.Name): $freeGB GB free"
  }
}
`;
    execFile(
      'powershell.exe',
      ['-NoProfile', '-NonInteractive', '-Command', ps],
      { windowsHide: true, timeout: 15000 },
      (err, stdout) => {
        if (err) return resolve([]);
        const warnings = stdout
          .split(/\r?\n/)
          .map((l) => l.trim())
          .filter(Boolean);
        resolve(warnings);
      }
    );
  });
}

export function cleanTempFolder() {
  let deleted = 0;
  let freedBytes = 0;
  if (!fs.existsSync(TEMP_DIR)) return { deleted, freedMB: 0 };

  for (const entry of fs.readdirSync(TEMP_DIR, { withFileTypes: true })) {
    if (!entry.isFile()) continue;
    const p = path.join(TEMP_DIR, entry.name);
    try {
      const sz = fs.statSync(p).size;
      fs.unlinkSync(p);
      deleted += 1;
      freedBytes += sz;
    } catch {}
  }
  return { deleted, freedMB: freedBytes / (1024 * 1024) };
}

export function getDefaultSearchRoots(videoFolder) {
  const home = os.homedir();
  return [
    videoFolder,
    path.dirname(videoFolder || ''),
    path.join(home, 'Downloads'),
    path.join(home, 'Desktop'),
  ].filter(Boolean);
}
