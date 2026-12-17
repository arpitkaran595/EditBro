import fs from 'fs';
import path from 'path';
import os from 'os';
import { spawn } from 'child_process';

export const PERSONAL_DIR =
  process.env.PERSONAL_WORKSPACE || path.join(os.homedir(), 'Personal-Workspace');

export const GDRIVE_FOLDERS = {
  root: (process.env.GDRIVE_PERSONAL_ROOT_ID || '').trim(),
  videos: (process.env.GDRIVE_PERSONAL_VIDEOS_ID || '').trim(),
  references: (process.env.GDRIVE_PERSONAL_REFS_ID || '').trim(),
  notes: (process.env.GDRIVE_PERSONAL_NOTES_ID || '').trim(),
  projects: (process.env.GDRIVE_PERSONAL_PROJECTS_ID || '').trim(),
};

export const PERSONAL_DRIVE_LABEL = 'Google Drive → Antigravity Personal';

const SUBFOLDERS = ['Videos', 'References', 'Notes', 'Projects', 'Downloads'];
const VIDEO_EXTS = new Set(['.mp4', '.mov', '.mkv', '.avi', '.webm', '.m4v', '.wmv', '.flv']);
const IMAGE_EXTS = new Set(['.png', '.jpg', '.jpeg', '.webp', '.gif']);
const NOTE_EXTS = new Set(['.txt', '.md', '.srt', '.pdf', '.doc', '.docx', '.json', '.csv']);

export function ensurePersonalWorkspace() {
  if (!fs.existsSync(PERSONAL_DIR)) {
    fs.mkdirSync(PERSONAL_DIR, { recursive: true });
  }
  for (const sub of SUBFOLDERS) {
    const p = path.join(PERSONAL_DIR, sub);
    if (!fs.existsSync(p)) fs.mkdirSync(p, { recursive: true });
  }
  return PERSONAL_DIR;
}

function getSizeBytes(targetPath) {
  const st = fs.statSync(targetPath);
  if (st.isFile()) return st.size;
  let total = 0;
  for (const entry of fs.readdirSync(targetPath, { withFileTypes: true })) {
    total += getSizeBytes(path.join(targetPath, entry.name));
  }
  return total;
}

export function listPersonalItems() {
  ensurePersonalWorkspace();
  const items = [];

  for (const sub of SUBFOLDERS) {
    const subPath = path.join(PERSONAL_DIR, sub);
    if (!fs.existsSync(subPath)) continue;
    for (const entry of fs.readdirSync(subPath, { withFileTypes: true })) {
      const fullPath = path.join(subPath, entry.name);
      try {
        const st = fs.statSync(fullPath);
        const bytes = getSizeBytes(fullPath);
        items.push({
          category: sub,
          name: entry.name,
          relPath: `${sub}/${entry.name}`,
          fullPath,
          isDir: entry.isDirectory(),
          sizeMB: bytes / (1024 * 1024),
          mtimeMs: st.mtimeMs,
        });
      } catch {}
    }
  }

  for (const entry of fs.readdirSync(PERSONAL_DIR, { withFileTypes: true })) {
    if (SUBFOLDERS.includes(entry.name)) continue;
    const fullPath = path.join(PERSONAL_DIR, entry.name);
    try {
      const st = fs.statSync(fullPath);
      const bytes = getSizeBytes(fullPath);
      items.push({
        category: 'Root',
        name: entry.name,
        relPath: entry.name,
        fullPath,
        isDir: entry.isDirectory(),
        sizeMB: bytes / (1024 * 1024),
        mtimeMs: st.mtimeMs,
      });
    } catch {}
  }

  items.sort((a, b) => b.mtimeMs - a.mtimeMs);
  return items;
}

function runGdrive(args, timeoutMs = 300000) {
  return new Promise((resolve, reject) => {
    const child = spawn('gdrive', args, {
      windowsHide: true,
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (d) => { stdout += d.toString(); });
    child.stderr.on('data', (d) => { stderr += d.toString(); });

    const timer = setTimeout(() => {
      child.kill();
      reject(new Error('Google Drive upload timed out.'));
    }, timeoutMs);

    child.on('error', (err) => {
      clearTimeout(timer);
      reject(err);
    });
    child.on('close', (code) => {
      clearTimeout(timer);
      if (code === 0) resolve(stdout.trim());
      else reject(new Error(stderr.trim() || stdout.trim() || `gdrive exited with code ${code}`));
    });
  });
}

function pickDriveParentId(filePath, categoryHint = '') {
  const cat = (categoryHint || '').toLowerCase();
  const ext = path.extname(filePath).toLowerCase();

  if (cat === 'videos' || VIDEO_EXTS.has(ext)) return GDRIVE_FOLDERS.videos;
  if (cat === 'references' || IMAGE_EXTS.has(ext)) return GDRIVE_FOLDERS.references;
  if (cat === 'notes' || NOTE_EXTS.has(ext)) return GDRIVE_FOLDERS.notes;
  return GDRIVE_FOLDERS.projects;
}

function collectFilesRecursive(targetPath) {
  const st = fs.statSync(targetPath);
  if (st.isFile()) return [targetPath];
  const out = [];
  for (const entry of fs.readdirSync(targetPath, { withFileTypes: true })) {
    out.push(...collectFilesRecursive(path.join(targetPath, entry.name)));
  }
  return out;
}

export async function uploadSingleFileToPersonalDrive(filePath, categoryHint = '') {
  const parentId = pickDriveParentId(filePath, categoryHint) || GDRIVE_FOLDERS.root;
  const args = ['mutate', 'upload', filePath];
  if (parentId) args.push('--parent', parentId);
  await runGdrive(args);
  return { filePath, parentId };
}

export async function backupPersonalItem(item) {
  const files = collectFilesRecursive(item.fullPath);
  let totalBytes = 0;
  for (const f of files) {
    await uploadSingleFileToPersonalDrive(f, item.category);
    totalBytes += fs.statSync(f).size;
  }
  return {
    dest: `${PERSONAL_DRIVE_LABEL}/${item.category}`,
    filesCopied: files.length,
    totalMB: totalBytes / (1024 * 1024),
  };
}

export async function backupPersonalAll() {
  ensurePersonalWorkspace();
  const items = listPersonalItems();
  if (items.length === 0) {
    return { filesCopied: 0, totalMB: 0, destDir: PERSONAL_DRIVE_LABEL };
  }

  let filesCopied = 0;
  let totalMB = 0;
  for (const item of items) {
    const res = await backupPersonalItem(item);
    filesCopied += res.filesCopied;
    totalMB += res.totalMB;
  }

  return {
    filesCopied,
    totalMB,
    destDir: PERSONAL_DRIVE_LABEL,
  };
}

export async function deletePersonalItemSafely(item) {
  // Always upload to Google Drive Cloud FIRST before deleting local copy!
  const backup = await backupPersonalItem(item);
  fs.rmSync(item.fullPath, { recursive: true, force: true });
  return {
    deletedPath: item.fullPath,
    backupPath: backup.dest,
    filesCopied: backup.filesCopied,
  };
}

export async function deleteAllPersonalSafely() {
  const backup = await backupPersonalAll();
  const items = listPersonalItems();
  for (const item of items) {
    fs.rmSync(item.fullPath, { recursive: true, force: true });
  }
  return { deletedCount: items.length, ...backup };
}
