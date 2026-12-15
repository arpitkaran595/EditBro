import fs from 'fs';
import path from 'path';
import { spawn } from 'child_process';
import { downloadMediaMessage } from '@whiskeysockets/baileys';

const INBOX_DIR = path.resolve(process.env.INBOX_FOLDER || './inbox');
const TEMP_DIR = path.resolve('./temp');

function ensureDirs() {
  if (!fs.existsSync(INBOX_DIR)) fs.mkdirSync(INBOX_DIR, { recursive: true });
  if (!fs.existsSync(TEMP_DIR)) fs.mkdirSync(TEMP_DIR, { recursive: true });
}

function getMediaInfo(msg) {
  const m = msg.message;
  if (!m) return null;

  if (m.audioMessage) {
    return {
      kind: 'audio',
      ext: m.audioMessage.ptt ? '.ogg' : '.mp3',
      caption: '',
      fileName: null,
    };
  }
  if (m.imageMessage) {
    const ext = m.imageMessage.mimetype?.includes('png') ? '.png' : '.jpg';
    return {
      kind: 'image',
      ext,
      caption: (m.imageMessage.caption || '').trim(),
      fileName: null,
    };
  }
  if (m.videoMessage) {
    return {
      kind: 'video',
      ext: '.mp4',
      caption: (m.videoMessage.caption || '').trim(),
      fileName: null,
    };
  }
  if (m.documentMessage) {
    const orig = m.documentMessage.fileName || 'document.bin';
    return {
      kind: 'document',
      ext: path.extname(orig) || '.bin',
      caption: (m.documentMessage.caption || '').trim(),
      fileName: orig.replace(/[<>:"/\\|?*]/g, '_'),
    };
  }
  return null;
}

export async function downloadIncomingMedia(msg, sock) {
  const info = getMediaInfo(msg);
  if (!info) return null;

  ensureDirs();
  const buffer = await downloadMediaMessage(
    msg,
    'buffer',
    {},
    {
      logger: { info() {}, error() {}, warn() {}, debug() {}, trace() {}, child() { return this; } },
      reuploadRequest: sock.updateMediaMessage,
    }
  );

  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const fileName = info.fileName
    ? `${stamp}_${info.fileName}`
    : `${info.kind}_${stamp}${info.ext}`;
  const savedPath = path.join(INBOX_DIR, fileName);

  fs.writeFileSync(savedPath, buffer);
  return { ...info, savedPath, fileName };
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

export function transcribeAudio(audioPath) {
  ensureDirs();
  const exe = resolveWhisperExe();
  const outDir = TEMP_DIR;
  const baseName = path.basename(audioPath, path.extname(audioPath));
  const txtPath = path.join(outDir, `${baseName}.txt`);

  return new Promise((resolve, reject) => {
    const args = [
      audioPath,
      '--model',
      process.env.WHISPER_MODEL || 'base',
      '--output_format',
      'txt',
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
      reject(new Error('Voice transcription timed out (120s).'));
    }, 120000);

    child.on('error', (err) => {
      clearTimeout(timer);
      reject(err);
    });

    child.on('close', (code) => {
      clearTimeout(timer);
      if (code === 0 && fs.existsSync(txtPath)) {
        const text = fs.readFileSync(txtPath, 'utf8').trim();
        try { fs.unlinkSync(txtPath); } catch {}
        resolve(text);
      } else {
        reject(new Error(stderr.trim() || `Whisper exited with code ${code}`));
      }
    });
  });
}

export { INBOX_DIR };
