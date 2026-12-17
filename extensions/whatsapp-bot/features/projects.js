import fs from 'fs';
import path from 'path';
import os from 'os';

const PROJECTS_FILE = path.resolve('./projects.json');

function getDefaultProjects(videoFolder) {
  const home = os.homedir();
  const map = {
    output: videoFolder || path.join(home, 'Videos'),
    downloads: path.join(home, 'Downloads'),
    desktop: path.join(home, 'Desktop'),
    bot: process.cwd(),
  };
  return map;
}

export function loadProjects(videoFolder) {
  try {
    if (fs.existsSync(PROJECTS_FILE)) {
      const parsed = JSON.parse(fs.readFileSync(PROJECTS_FILE, 'utf8'));
      if (parsed && typeof parsed === 'object') return parsed;
    }
  } catch {}
  const initial = getDefaultProjects(videoFolder);
  saveProjects(initial);
  return initial;
}

export function saveProjects(map) {
  try {
    fs.writeFileSync(PROJECTS_FILE, JSON.stringify(map, null, 2), 'utf8');
  } catch (err) {
    console.error('[Projects] Save error:', err.message);
  }
}

export function addProject(videoFolder, name, folderPath) {
  const key = name.toLowerCase().trim();
  const resolved = path.resolve(folderPath.trim().replace(/^["']|["']$/g, ''));
  if (!fs.existsSync(resolved)) {
    return { ok: false, error: `Folder not found:\n${resolved}` };
  }
  const map = loadProjects(videoFolder);
  map[key] = resolved;
  saveProjects(map);
  return { ok: true, key, folder: resolved };
}

export function listProjectFiles(folderPath, limit = 20) {
  if (!fs.existsSync(folderPath)) {
    return { error: `Folder not found:\n${folderPath}` };
  }
  const entries = fs.readdirSync(folderPath, { withFileTypes: true });
  const files = [];
  for (const e of entries) {
    if (!e.isFile()) continue;
    const fullPath = path.join(folderPath, e.name);
    const st = fs.statSync(fullPath);
    files.push({
      name: e.name,
      fullPath,
      sizeMB: st.size / (1024 * 1024),
      mtimeMs: st.mtimeMs,
    });
  }
  files.sort((a, b) => b.mtimeMs - a.mtimeMs);
  return { files: files.slice(0, limit), total: files.length };
}
