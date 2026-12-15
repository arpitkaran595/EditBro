import fs from 'fs';
import path from 'path';
import { spawn } from 'child_process';

const TEMP_DIR = path.resolve('./temp');

function ensureTemp() {
  if (!fs.existsSync(TEMP_DIR)) fs.mkdirSync(TEMP_DIR, { recursive: true });
}

function runFfmpeg(args, timeoutMs = 180000, cwd = undefined) {
  return new Promise((resolve, reject) => {
    const child = spawn('ffmpeg', ['-y', ...args], {
      cwd,
      windowsHide: true,
      stdio: ['ignore', 'pipe', 'pipe'],
    });

    let stderr = '';
    child.stderr.on('data', (d) => {
      stderr += d.toString();
    });

    const timer = setTimeout(() => {
      child.kill();
      reject(new Error('FFmpeg timed out.'));
    }, timeoutMs);

    child.on('error', (err) => {
      clearTimeout(timer);
      reject(err);
    });

    child.on('close', (code) => {
      clearTimeout(timer);
      if (code === 0) resolve();
      else reject(new Error(stderr.slice(-500).trim() || `FFmpeg exited with code ${code}`));
    });
  });
}

function getVideoDurationSec(inputPath) {
  return new Promise((resolve) => {
    const child = spawn(
      'ffprobe',
      ['-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', inputPath],
      { windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] }
    );
    let out = '';
    child.stdout.on('data', (d) => { out += d.toString(); });
    child.on('error', () => resolve(30));
    child.on('close', () => {
      const val = parseFloat(out.trim());
      resolve(Number.isFinite(val) && val > 0 ? val : 30);
    });
  });
}

export async function createFramesGrid(inputPath) {
  ensureTemp();
  const base = path.basename(inputPath, path.extname(inputPath));
  const outPath = path.join(TEMP_DIR, `${base}_frames_${Date.now()}.png`);
  const dur = await getVideoDurationSec(inputPath);
  const fps = Math.max(0.05, 6 / Math.max(1, dur));

  await runFfmpeg([
    '-i', inputPath,
    '-vf', `fps=${fps.toFixed(4)},scale=480:-2,tile=3x2`,
    '-frames:v', '1',
    outPath,
  ]);
  return outPath;
}

export async function burnSubtitles(inputPath, srtPath) {
  ensureTemp();
  const base = path.basename(inputPath, path.extname(inputPath));
  const tempSrtName = `sub_${Date.now()}.srt`;
  const tempSrtPath = path.join(TEMP_DIR, tempSrtName);
  const outPath = path.join(TEMP_DIR, `${base}_captioned_${Date.now()}.mp4`);

  fs.copyFileSync(srtPath, tempSrtPath);
  const style =
    'FontName=Arial,FontSize=20,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,MarginV=28';

  try {
    await runFfmpeg(
      [
        '-i', inputPath,
        '-vf', `subtitles=${tempSrtName}:force_style='${style}'`,
        '-c:v', 'libx264',
        '-crf', '24',
        '-preset', 'fast',
        '-c:a', 'aac',
        '-b:a', '128k',
        '-movflags', '+faststart',
        outPath,
      ],
      300000,
      TEMP_DIR
    );
  } finally {
    try { fs.unlinkSync(tempSrtPath); } catch {}
  }

  return outPath;
}

export async function trimVideo(inputPath, startTime, endTime) {
  ensureTemp();
  const base = path.basename(inputPath, path.extname(inputPath));
  const outPath = path.join(TEMP_DIR, `${base}_trim_${Date.now()}.mp4`);
  await runFfmpeg([
    '-ss', String(startTime),
    '-to', String(endTime),
    '-i', inputPath,
    '-c:v', 'libx264',
    '-crf', '24',
    '-preset', 'fast',
    '-c:a', 'aac',
    '-b:a', '128k',
    '-movflags', '+faststart',
    outPath,
  ]);
  return outPath;
}

export async function compressVideo(inputPath) {
  ensureTemp();
  const base = path.basename(inputPath, path.extname(inputPath));
  const outPath = path.join(TEMP_DIR, `${base}_compressed_${Date.now()}.mp4`);
  await runFfmpeg([
    '-i', inputPath,
    '-vf', "scale='min(1280,iw)':-2",
    '-c:v', 'libx264',
    '-crf', '28',
    '-preset', 'fast',
    '-c:a', 'aac',
    '-b:a', '96k',
    '-movflags', '+faststart',
    outPath,
  ]);
  return outPath;
}

export async function createPreviewClip(inputPath, seconds = 15) {
  ensureTemp();
  const base = path.basename(inputPath, path.extname(inputPath));
  const outPath = path.join(TEMP_DIR, `${base}_preview_${seconds}s_${Date.now()}.mp4`);
  await runFfmpeg([
    '-i', inputPath,
    '-t', String(seconds),
    '-vf', "scale='min(1280,iw)':-2",
    '-c:v', 'libx264',
    '-crf', '26',
    '-preset', 'fast',
    '-c:a', 'aac',
    '-b:a', '96k',
    '-movflags', '+faststart',
    outPath,
  ]);
  return outPath;
}

export async function extractAudio(inputPath) {
  ensureTemp();
  const base = path.basename(inputPath, path.extname(inputPath));
  const outPath = path.join(TEMP_DIR, `${base}_audio_${Date.now()}.mp3`);
  await runFfmpeg([
    '-i', inputPath,
    '-vn',
    '-c:a', 'libmp3lame',
    '-b:a', '128k',
    outPath,
  ]);
  return outPath;
}
