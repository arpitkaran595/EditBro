import fs from 'fs';
import path from 'path';

const WATCH_CONFIG_FILE = path.resolve('./watch_config.json');
const VIDEO_EXTENSIONS = new Set(['.mp4', '.mov', '.mkv', '.avi', '.webm', '.m4v', '.wmv', '.flv']);

function loadConfig(defaultFolder) {
  try {
    if (fs.existsSync(WATCH_CONFIG_FILE)) {
      const parsed = JSON.parse(fs.readFileSync(WATCH_CONFIG_FILE, 'utf8'));
      if (parsed && Array.isArray(parsed.folders)) return parsed;
    }
  } catch {}
  const initial = {
    enabled: true,
    folders: defaultFolder ? [defaultFolder] : [],
  };
  saveConfig(initial);
  return initial;
}

function saveConfig(cfg) {
  try {
    fs.writeFileSync(WATCH_CONFIG_FILE, JSON.stringify(cfg, null, 2), 'utf8');
  } catch (err) {
    console.error('[Watcher] Failed to save config:', err.message);
  }
}

export function createFolderWatcher({ defaultFolder, onNewVideo }) {
  let config = loadConfig(defaultFolder);
  const knownFiles = new Set();
  const pendingFiles = new Map(); // fullPath -> { lastSize, stableChecks }
  let intervalId = null;

  function seedExistingFiles() {
    for (const folder of config.folders) {
      if (!folder || !fs.existsSync(folder)) continue;
      try {
        for (const entry of fs.readdirSync(folder, { withFileTypes: true })) {
          if (!entry.isFile()) continue;
          const ext = path.extname(entry.name).toLowerCase();
          if (VIDEO_EXTENSIONS.has(ext)) {
            knownFiles.add(path.join(folder, entry.name));
          }
        }
      } catch {}
    }
  }

  async function tick() {
    if (!config.enabled) return;

    for (const folder of config.folders) {
      if (!folder || !fs.existsSync(folder)) continue;
      let entries;
      try {
        entries = fs.readdirSync(folder, { withFileTypes: true });
      } catch {
        continue;
      }

      for (const entry of entries) {
        if (!entry.isFile()) continue;
        const ext = path.extname(entry.name).toLowerCase();
        if (!VIDEO_EXTENSIONS.has(ext)) continue;

        const fullPath = path.join(folder, entry.name);
        if (knownFiles.has(fullPath)) continue;

        let stats;
        try {
          stats = fs.statSync(fullPath);
        } catch {
          continue;
        }

        if (stats.size === 0) continue;

        const prev = pendingFiles.get(fullPath);
        if (!prev) {
          pendingFiles.set(fullPath, { lastSize: stats.size, stableChecks: 0 });
        } else if (prev.lastSize === stats.size) {
          prev.stableChecks += 1;
          // 2 consecutive checks (~4 seconds) with identical size = render finished!
          if (prev.stableChecks >= 2) {
            pendingFiles.delete(fullPath);
            knownFiles.add(fullPath);
            try {
              await onNewVideo({
                name: entry.name,
                fullPath,
                ext,
                sizeBytes: stats.size,
                sizeMB: stats.size / (1024 * 1024),
                mtimeMs: stats.mtimeMs,
              });
            } catch (err) {
              console.error('[Watcher] onNewVideo error:', err.message);
            }
          }
        } else {
          prev.lastSize = stats.size;
          prev.stableChecks = 0;
        }
      }
    }
  }

  function start() {
    seedExistingFiles();
    if (!intervalId) {
      intervalId = setInterval(tick, 2000);
    }
  }

  function setEnabled(val) {
    config.enabled = Boolean(val);
    saveConfig(config);
    if (config.enabled) seedExistingFiles();
  }

  function addFolder(folderPath) {
    const resolved = path.resolve(folderPath.trim().replace(/^["']|["']$/g, ''));
    if (!fs.existsSync(resolved)) {
      return { ok: false, error: `Folder not found:\n${resolved}` };
    }
    if (!config.folders.includes(resolved)) {
      config.folders.push(resolved);
      saveConfig(config);
      seedExistingFiles();
    }
    return { ok: true, folder: resolved };
  }

  function removeFolder(folderPath) {
    const resolved = path.resolve(folderPath.trim().replace(/^["']|["']$/g, ''));
    config.folders = config.folders.filter((f) => f.toLowerCase() !== resolved.toLowerCase());
    saveConfig(config);
    return { ok: true };
  }

  function getStatus() {
    return { ...config };
  }

  return { start, setEnabled, addFolder, removeFolder, getStatus };
}
