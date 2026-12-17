import fs from 'fs';
import path from 'path';
import { execFile } from 'child_process';

const PID_FILE = path.resolve('./.bot.pid');
const LOG_BUFFER = [];
const MAX_LOG_LINES = 100;

export function installLogCapture() {
  const origLog = console.log.bind(console);
  const origWarn = console.warn.bind(console);
  const origErr = console.error.bind(console);

  const push = (level, args) => {
    const line = `[${new Date().toLocaleTimeString()}] [${level}] ${args
      .map((a) => (typeof a === 'string' ? a : JSON.stringify(a)))
      .join(' ')}`;
    LOG_BUFFER.push(line);
    if (LOG_BUFFER.length > MAX_LOG_LINES) LOG_BUFFER.shift();
  };

  console.log = (...args) => {
    push('INFO', args);
    origLog(...args);
  };
  console.warn = (...args) => {
    push('WARN', args);
    origWarn(...args);
  };
  console.error = (...args) => {
    push('ERR', args);
    origErr(...args);
  };
}

export function getRecentLogs(count = 25) {
  return LOG_BUFFER.slice(-count);
}

function isPidAlive(pid) {
  if (!pid || pid === process.pid) return false;
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
}

export function acquireSingleInstanceLock() {
  if (fs.existsSync(PID_FILE)) {
    try {
      const oldPid = Number(fs.readFileSync(PID_FILE, 'utf8').trim());
      if (isPidAlive(oldPid)) {
        console.error(
          `\n⚠️ Another WhatsApp bot instance is already running (PID ${oldPid}).\nExiting this duplicate copy to prevent WhatsApp disconnect loops.\n`
        );
        return { acquired: false, existingPid: oldPid };
      }
    } catch {}
  }

  fs.writeFileSync(PID_FILE, String(process.pid), 'utf8');

  const release = () => {
    try {
      if (fs.existsSync(PID_FILE)) {
        const cur = Number(fs.readFileSync(PID_FILE, 'utf8').trim());
        if (cur === process.pid) fs.unlinkSync(PID_FILE);
      }
    } catch {}
  };

  process.on('exit', release);
  process.on('SIGINT', () => {
    release();
    process.exit(0);
  });
  process.on('SIGTERM', () => {
    release();
    process.exit(0);
  });

  return { acquired: true, release };
}

function checkCmd(cmd) {
  return new Promise((resolve) => {
    execFile(
      'powershell.exe',
      ['-NoProfile', '-NonInteractive', '-Command', `(Get-Command '${cmd}' -ErrorAction SilentlyContinue).Source`],
      { windowsHide: true, timeout: 8000 },
      (_err, stdout) => {
        const src = (stdout || '').trim();
        resolve(Boolean(src));
      }
    );
  });
}

export async function runDoctor({ videoFolder, driveFolder, bridgePort, connected, agyModel, taskModel }) {
  const [hasAgy, hasFfmpeg, hasWhisper, hasYtDlp] = await Promise.all([
    checkCmd('agy'),
    checkCmd('ffmpeg'),
    checkCmd('whisper'),
    checkCmd('yt-dlp'),
  ]);

  const videoOk = Boolean(videoFolder && fs.existsSync(videoFolder));
  const driveRoot = driveFolder ? path.parse(driveFolder).root : '';
  const driveOk = Boolean(driveRoot && fs.existsSync(driveRoot));

  const ok = (v) => (v ? '✅' : '❌');

  return [
    '🩺 *Bot Health Doctor:*',
    '',
    `${ok(connected)} WhatsApp Connected`,
    `${ok(true)} Node.js ${process.version} (PID ${process.pid})`,
    `${ok(hasAgy)} Antigravity CLI (agy)`,
    `${ok(hasFfmpeg)} FFmpeg (video tools)`,
    `${ok(hasWhisper)} Whisper (voice & subtitles)`,
    `${ok(hasYtDlp)} yt-dlp (YouTube/Reel downloads)`,
    `${ok(videoOk)} Video Folder: ${videoFolder || '(not set)'}`,
    `${ok(driveOk)} Google Drive: ${driveRoot || '(not set)'}`,
    `🌐 Bridge: http://127.0.0.1:${bridgePort}`,
    `🧠 Models: chat=${agyModel} | task=${taskModel}`,
  ].join('\n');
}
