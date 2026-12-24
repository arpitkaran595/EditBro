/**
 * Antigravity × EditBro WhatsApp Companion Bot
 * Copyright (c) 2026 Arpit Ak (https://arpitkaran595.github.io/arpit-portfolio/)
 * Licensed under the MIT License — creator attribution must be preserved.
 */
import 'dotenv/config';
import makeWASocket, {
  useMultiFileAuthState,
  DisconnectReason,
  fetchLatestBaileysVersion,
  Browsers,
} from '@whiskeysockets/baileys';
import pino from 'pino';
import fs from 'fs';
import path from 'path';
import os from 'os';
import http from 'http';
import { spawn } from 'child_process';
import { downloadIncomingMedia, transcribeAudio, INBOX_DIR } from './features/media.js';
import { createFolderWatcher } from './features/watcher.js';
import { captureScreenshot, getPcStatus, executePowerAction } from './features/pc-tools.js';
import {
  compressVideo,
  createPreviewClip,
  extractAudio,
  createFramesGrid,
  burnSubtitles,
  trimVideo,
} from './features/video-tools.js';
import { createReminderManager } from './features/reminders.js';
import { loadProjects, addProject, listProjectFiles } from './features/projects.js';
import {
  setPcClipboard,
  getPcClipboard,
  downloadFromUrl,
  uploadToGoogleDrive,
} from './features/extras.js';
import {
  loadContacts,
  addContact,
  resolveRecipient,
  parseScheduleTime,
  createScheduledMessageManager,
} from './features/contacts.js';
import {
  generateSubtitles,
  convertToReel,
  addIdea,
  getIdeas,
  openAppOrUrl,
  searchFilesOnPc,
  checkLowDiskSpace,
  cleanTempFolder,
  getDefaultSearchRoots,
} from './features/pro-tools.js';
import { createAgyWorkerManager, formatToolLabel } from './features/agy-worker.js';
import {
  installLogCapture,
  getRecentLogs,
  acquireSingleInstanceLock,
  runDoctor,
} from './features/system-guard.js';
import {
  ANIMATION_STYLES,
  loadLiveSettings,
  saveLiveSettings,
} from './features/settings.js';
import {
  PERSONAL_DIR,
  PERSONAL_DRIVE_LABEL,
  GDRIVE_FOLDERS,
  ensurePersonalWorkspace,
  listPersonalItems,
  backupPersonalAll,
  deletePersonalItemSafely,
  deleteAllPersonalSafely,
} from './features/personal-vault.js';

installLogCapture();
const instanceLock = acquireSingleInstanceLock();
if (!instanceLock.acquired) {
  process.exit(0);
}

// Global crash guards so transient WhatsApp/network errors never silently kill the bot
process.on('uncaughtException', (err) => {
  console.error('[CrashGuard] uncaughtException:', err?.stack || err?.message || err);
});
process.on('unhandledRejection', (reason) => {
  console.error('[CrashGuard] unhandledRejection:', reason?.stack || reason?.message || reason);
});

// Sleep/wake detector: if system clock jumps >90s (PC woke from sleep), exit cleanly so Tray watchdog reconnects fresh
let lastHeartbeatAt = Date.now();
setInterval(() => {
  const now = Date.now();
  const gapSec = (now - lastHeartbeatAt) / 1000;
  lastHeartbeatAt = now;
  if (gapSec > 90) {
    console.log(`[WakeWatchdog] Detected PC sleep/wake gap (${Math.round(gapSec)}s). Recycling bot for fresh WhatsApp connection...`);
    instanceLock.release();
    process.exit(0);
  }
}, 20000);

// --- Configuration from .env ---
const MY_NUMBER = (process.env.MY_WHATSAPP_NUMBER || '').replace(/\D/g, '');
const BOT_GROUP_NAME = (process.env.BOT_GROUP_NAME || '').trim();
const VIDEO_FOLDER = process.env.VIDEO_FOLDER || '';
const AUTH_FOLDER = path.resolve(process.env.AUTH_FOLDER || './auth_info');
const AGY_COMMAND = process.env.AGY_COMMAND || 'agy';
const AGY_MODEL = (process.env.AGY_MODEL || 'gemini-4-neon-medium').trim();
const AGY_TASK_MODEL = (process.env.AGY_TASK_MODEL || 'gemini-4-neon-medium').trim();
const AGY_TASK_FALLBACK_MODELS = (
  process.env.AGY_TASK_FALLBACK_MODELS || 'gemini-4-hydrogen-high,gemini-4-hydrogen-medium'
)
  .split(',')
  .map((s) => s.trim())
  .filter(Boolean);
const AGY_DEEP_MODEL = (process.env.AGY_DEEP_MODEL || 'gemini-4-neon-high').trim();
const AGY_XHIGH_MODEL = (process.env.AGY_XHIGH_MODEL || 'gemini-4-neon-xhigh').trim();
const AGY_CARBON_MODEL = (process.env.AGY_CARBON_MODEL || 'gemini-4-carbon-medium').trim();
const AGY_SKIP_PERMISSIONS = (process.env.AGY_SKIP_PERMISSIONS || 'true').toLowerCase() === 'true';
const TASK_TIMEOUT_MS = Number(process.env.TASK_TIMEOUT_MS || 300000);
const TASK_WORKDIR = process.env.TASK_WORKDIR || process.cwd();
const INLINE_VIDEO_MAX_MB = Number(process.env.INLINE_VIDEO_MAX_MB || 16);
const BRIDGE_PORT = Number(process.env.BRIDGE_PORT || 3847);

const MODEL_MODES = {
  fast: { model: 'gemini-4-neon-medium', label: 'Neon Medium (Fast Warm Default)' },
  neon: { model: 'gemini-4-neon-medium', label: 'Neon Medium' },
  pro: { model: 'gemini-4-neon-high', label: 'Neon High (Heavy Tasks)' },
  deep: { model: 'gemini-4-neon-high', label: 'Neon High (Heavy Tasks)' },
  xhigh: { model: 'gemini-4-neon-xhigh', label: 'Neon Extra High' },
  carbon: { model: 'gemini-4-carbon-medium', label: 'Carbon Medium' },
  medium: { model: 'gemini-4-hydrogen-medium', label: 'Hydrogen Medium' },
  high: { model: 'gemini-4-hydrogen-high', label: 'Hydrogen High' },
  ultra: { model: 'gemini-4-hydrogen-low', label: 'Hydrogen Low' },
};

let detectedModelsCache = {
  hasNeon: true,
  primaryModel: AGY_MODEL,
  deepModel: AGY_DEEP_MODEL,
  xhighModel: AGY_XHIGH_MODEL,
  carbonModel: AGY_CARBON_MODEL,
  checkedAt: 0,
};

function detectAccountModels() {
  const exe = resolveAgyExecutable();
  return new Promise((resolve) => {
    const c = spawn(exe, ['models'], { windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
    let out = '';
    c.stdout.on('data', (d) => { out += d.toString(); });
    c.on('error', () => resolve(detectedModelsCache));
    c.on('close', () => {
      const text = stripAnsi(out);
      const hasNeonMed = /\bgemini-4-neon-medium\b/i.test(text);
      const hasNeonHigh = /\bgemini-4-neon-high\b/i.test(text);
      const hasNeonXHigh = /\bgemini-4-neon-xhigh\b/i.test(text);
      const hasCarbonMed = /\bgemini-4-carbon-medium\b/i.test(text);

      detectedModelsCache = {
        hasNeon: hasNeonMed,
        primaryModel: hasNeonMed ? 'gemini-4-neon-medium' : 'gemini-4-hydrogen-medium',
        deepModel: hasNeonHigh ? 'gemini-4-neon-high' : 'gemini-4-hydrogen-high',
        xhighModel: hasNeonXHigh ? 'gemini-4-neon-xhigh' : hasNeonHigh ? 'gemini-4-neon-high' : 'gemini-4-hydrogen-high',
        carbonModel: hasCarbonMed ? 'gemini-4-carbon-medium' : hasNeonMed ? 'gemini-4-neon-medium' : 'gemini-4-hydrogen-medium',
        checkedAt: Date.now(),
      };
      console.log(
        `[Models] Auto-detected: hasNeon=${detectedModelsCache.hasNeon}, primary=${detectedModelsCache.primaryModel}, deep=${detectedModelsCache.deepModel}`
      );
      if (agyWorker.getModel() !== detectedModelsCache.primaryModel) {
        agyWorker.setModel(detectedModelsCache.primaryModel);
      }
      resolve(detectedModelsCache);
    });
  });
}

function isComplexTaskPrompt(text) {
  const s = (text || '').trim();
  if (!s) return false;
  if (s.length >= 110) return true;
  if (/[a-z]:\\|https?:\/\/|\.[a-z0-9]{2,4}\b/i.test(s)) return true;
  return /\b(edit|video|render|folder|file|script|code|fix|bug|build|create|make|banao|bana\s*do|bhej|bhejo|send|check|search|find|dhoondh|dhundh|download|compress|convert|caption|subtitle|reel|short|thumbnail|image|photo|pdf|project|analyze|summarize|research|install|setup|change|update|modify|krdo|kardo|kar\s*do|karwa|after\s*effects|ffmpeg|whisper|editbro)\b/i.test(
    s
  );
}

const VIDEO_EXTENSIONS = new Set([
  '.mp4',
  '.mov',
  '.mkv',
  '.avi',
  '.webm',
  '.m4v',
  '.wmv',
  '.flv',
]);

const MIME_BY_EXT = {
  '.mp4': 'video/mp4',
  '.m4v': 'video/mp4',
  '.mov': 'video/quicktime',
  '.mkv': 'video/x-matroska',
  '.avi': 'video/x-msvideo',
  '.webm': 'video/webm',
  '.wmv': 'video/x-ms-wmv',
  '.flv': 'video/x-flv',
};

const CREATOR_INFO = Object.freeze({
  name: 'Arpit Ak',
  portfolio: 'https://arpitkaran595.github.io/arpit-portfolio/',
  instagram: '@i_am__arpittt',
  repo: 'https://github.com/arpitkaran595/EditBro',
  copyright: 'Copyright © 2026 Arpit Ak',
});

const BOT_PREFIX = '\u200B';
const sentMessageIds = new Set();
const botStartEpochSec = Math.floor(Date.now() / 1000);

let liveSettings = loadLiveSettings({
  animation: 'pacman',
  videoFolder: VIDEO_FOLDER,
  taskModel: AGY_TASK_MODEL,
  workMode: 'office', // 'office' (full PC/projects/chats) | 'personal' (strictly Personal-Workspace only)
  pinnedChat: null, // { id, source, title, summary } when locked onto a specific Antigravity chat
});

function getVideoFolder() {
  return liveSettings.videoFolder || VIDEO_FOLDER;
}

const taskQueue = [];
let activeTask = null; // { prompt, cancel, bubble, startedAt }
let activeSock = null;
let lastSelfJid = '';
let botGroupJid = '';
let pendingApproval = null; // { resolve, timer }
let pendingPowerAction = null; // { action, expiresAt }
let pendingPersonalDelete = null; // { mode: 'item'|'all', item?, expiresAt }
let pendingAccountLogin = null; // { child, timer }
let lastPersonalItems = [];
let bridgeStarted = false;
let servicesStarted = false;
let folderWatcher = null;
let reminderManager = null;
let scheduledMsgManager = null;
let lastSearchResults = [];
let lastListedChats = [];

// --- Helpers ---
function stripDeviceFromJid(jid) {
  if (!jid) return '';
  return jid.replace(/:\d+@/, '@');
}

function isSelfChat(remoteJid, sock) {
  if (!remoteJid) return false;
  const normalizedRemote = stripDeviceFromJid(remoteJid);
  const allowed = new Set();

  if (MY_NUMBER) {
    allowed.add(`${MY_NUMBER}@s.whatsapp.net`);
  }
  if (sock.user?.id) {
    allowed.add(stripDeviceFromJid(sock.user.id));
  }
  if (sock.user?.lid) {
    allowed.add(stripDeviceFromJid(sock.user.lid));
  }

  return allowed.has(normalizedRemote);
}

function extractMessageText(msg) {
  const content = msg.message;
  if (!content) return '';

  return (
    content.conversation ||
    content.extendedTextMessage?.text ||
    content.imageMessage?.caption ||
    content.videoMessage?.caption ||
    ''
  ).trim();
}

function extractQuotedText(msg) {
  const content = msg.message;
  if (!content) return '';
  const ctx =
    content.extendedTextMessage?.contextInfo ||
    content.imageMessage?.contextInfo ||
    content.videoMessage?.contextInfo ||
    content.documentMessage?.contextInfo ||
    null;
  const q = ctx?.quotedMessage;
  if (!q) return '';

  const raw =
    q.conversation ||
    q.extendedTextMessage?.text ||
    q.imageMessage?.caption ||
    q.videoMessage?.caption ||
    q.documentMessage?.caption ||
    '';
  return raw.replace(/^\u200B+/, '').trim();
}

function resolveQuotedShortcut(rawText, quotedText) {
  const text = (rawText || '').trim();
  const q = (quotedText || '').trim();
  if (!text || !q) return { resolvedText: text, usedShortcut: false };

  // 1. Swipe-reply to Main Menu with "1".."6"
  if (q.includes('Antigravity Boii — Main Menu') && /^[1-6]$/.test(text)) {
    return { resolvedText: `menu ${text}`, usedShortcut: true };
  }

  // 2. Swipe-reply to Top Antigravity Chats list (or project-filtered chats list)
  if (q.includes('Recent Antigravity Chats') || q.includes('Chats matching')) {
    const onlyNum = text.match(/^(?:(?:use|lock|pin)\s+)?(\d+)$/i);
    if (onlyNum) {
      return { resolvedText: `use chat ${onlyNum[1]}`, usedShortcut: true };
    }
    const numAndMsg = text.match(/^(\d+)\s+([\s\S]+)$/);
    if (numAndMsg) {
      return { resolvedText: `chat ${numAndMsg[1]} ${numAndMsg[2].trim()}`, usedShortcut: true };
    }
  }

  // 3. Swipe-reply to Videos list with "1", "2"...
  if (q.includes('Videos in your folder') && /^\d+$/.test(text)) {
    return { resolvedText: `video ${text}`, usedShortcut: true };
  }

  // 4. Swipe-reply to PC File Search results with "1", "2"...
  if (/Found \d+ file\(s\):/i.test(q) && /^\d+$/.test(text)) {
    return { resolvedText: `sendfile ${text}`, usedShortcut: true };
  }

  // 5. Swipe-reply to Queue list with "del 2" / "edit 2 ..." / "now 2" / "force 2"
  if (q.includes('Waiting (') && /^(?:del|delete|rm|remove|edit|now|top|front|send\s*now|force)\s+\d+/i.test(text)) {
    return { resolvedText: `queue ${text}`, usedShortcut: true };
  }

  // 6. Swipe-reply to Personal Workspace list with "delete 2" / "del 2" / "backup"
  if (q.includes('Personal Workspace')) {
    const delM = text.match(/^(?:del|delete|rm)\s+(.+)$/i);
    if (delM) return { resolvedText: `personal delete ${delM[1].trim()}`, usedShortcut: true };
    if (/^backup$/i.test(text)) return { resolvedText: 'personal backup', usedShortcut: true };
  }

  // 7. Swipe-reply to Scheduled Messages list with "del 1" / "cancel 1"
  if (q.includes('Scheduled Messages:')) {
    const unM = text.match(/^(?:del|delete|cancel|rm)\s+(\d+)$/i);
    if (unM) return { resolvedText: `unschedule ${unM[1]}`, usedShortcut: true };
  }

  // 8. Swipe-reply to any other message: keep original text, caller can attach quoted context for AI
  return { resolvedText: text, usedShortcut: false };
}

function stripAnsi(str) {
  // Remove ANSI terminal color/escape codes
  return str.replace(/\x1B\[[0-?]*[ -/]*[@-~]/g, '').trim();
}

function chunkText(text, maxLen = 3500) {
  if (text.length <= maxLen) return [text];
  const chunks = [];
  let remaining = text;
  while (remaining.length > maxLen) {
    let splitAt = remaining.lastIndexOf('\n', maxLen);
    if (splitAt < maxLen * 0.5) splitAt = maxLen;
    chunks.push(remaining.slice(0, splitAt));
    remaining = remaining.slice(splitAt).trimStart();
  }
  if (remaining) chunks.push(remaining);
  return chunks;
}

function trackSentMessage(sent) {
  if (sent?.key?.id) {
    sentMessageIds.add(sent.key.id);
    if (sentMessageIds.size > 500) {
      const first = sentMessageIds.values().next().value;
      sentMessageIds.delete(first);
    }
  }
}

async function reactMessage(sock, jid, msgKey, emoji) {
  if (!msgKey) return;
  try {
    await sock.sendMessage(jid, {
      react: {
        text: emoji,
        key: msgKey,
      },
    });
  } catch {}
}

async function replyText(sock, jid, text) {
  const chunks = chunkText(text);
  for (const chunk of chunks) {
    const prefixed = chunk.startsWith(BOT_PREFIX) ? chunk : `${BOT_PREFIX}${chunk}`;
    const sent = await sock.sendMessage(jid, { text: prefixed });
    trackSentMessage(sent);
  }
}

const WAITING_VIBES = [
  '⚡ Brain cells full speed pe',
  '🧠 Solid jawab cook ho raha hai',
  '🚀 Turbo mode ON',
  '🎬 Scene set kar raha hoon',
  '✨ Kuch mast nikaal raha hoon',
  '🔥 Dimag ki batti jal rahi hai',
  '🎯 Target lock ho gaya',
];

const WAITING_TREATS = [
  '💡 Tip: Voice note bhej ke bhi koi bhi PC task karwa sakte ho!',
  '🎬 Creator Tip: First 2 seconds ka visual hook retention 2x badha deta hai.',
  '⚡ Pro Tip: "screenshot" bhejo aur phone se hi PC ki live screen dekh lo.',
  '🧠 Fun Fact: Insaan ka dimag text se 60,000x tez visuals process karta hai!',
  '🎞️ Creator Tip: Jump cuts + crisp captions Reels pe watch-time skyrocket kar dete hain.',
  '📋 Pro Tip: "clip <text>" bhejo → seedha PC ke Ctrl+V clipboard me copy ho jayega!',
  '☁️ Pro Tip: "drive latest" bolte hi newest video Google Drive pe backup ho jati hai.',
  '🔥 Fun Fact: "reel latest" bolke 16:9 video ko 9:16 vertical short bana sakte ho!',
  '🚀 Pro Tip: Heavy kaam ke liye message "deep <task>" se start karo.',
  '💡 Tip: Koi bhi video idea aaye to bas "idea <thought>" likh do, vault me save ho jayega.',
];

const PACMAN_FRAMES = [
  'ᗧ · · · · · 🍒',
  '  ᗧ · · · · 🍒',
  '    ᗧ · · · 🍒',
  '      ᗧ · · 🍒',
  '        ᗧ · 🍒',
  '          ᗧ 🍒',
  '          😋 ✨',
];

function pickRandom(arr) {
  return arr[Math.floor(Math.random() * arr.length)];
}

/**
 * Live Typing Bubble controller:
 * Pairs instant ⚡ reaction with a live Pac-Man eating-dots animation,
 * live tool labels when executing PC commands, and real-time text streaming.
 */
function createTypingBubble(sock, jid, userMsgKey) {
  let frameIdx = 0;
  let tickCount = 0;
  let statusLabel = '';
  let bubbleKey = null;
  let stopped = false;
  let lastEditAt = 0;
  let editChain = Promise.resolve();
  let streamingActive = false;

  let treat = pickRandom(WAITING_TREATS);
  const startedAt = Date.now();

  // Native typing presence (for 2-number setups)
  sock.sendPresenceUpdate('composing', jid).catch(() => {});
  const presenceTimer = setInterval(() => {
    if (!stopped) sock.sendPresenceUpdate('composing', jid).catch(() => {});
  }, 12000);

  // Instant tactile reaction on the user's message (~80ms)
  if (userMsgKey) {
    reactMessage(sock, jid, userMsgKey, '⚡');
  }

  function renderWaitingText() {
    const frames = ANIMATION_STYLES[liveSettings.animation] || ANIMATION_STYLES.pacman;
    const anim = frames[frameIdx % frames.length];
    const header = statusLabel ? `${statusLabel}\n${anim}` : anim;
    const elapsedSec = Math.floor((Date.now() - startedAt) / 1000);
    if (elapsedSec >= 3 && liveSettings.animation !== 'minimal') {
      return `${BOT_PREFIX}${header}\n\n_${treat}_`;
    }
    return `${BOT_PREFIX}${header}`;
  }

  // Send the initial animated bubble immediately
  const initPromise = (async () => {
    try {
      const sent = await sock.sendMessage(jid, { text: renderWaitingText() });
      trackSentMessage(sent);
      bubbleKey = sent?.key || null;
      lastEditAt = Date.now();
    } catch {}
  })();

  function queueEdit(text) {
    if (stopped || !bubbleKey) return;
    editChain = editChain
      .then(async () => {
        if (stopped || !bubbleKey) return;
        const sent = await sock.sendMessage(jid, { text, edit: bubbleKey });
        trackSentMessage(sent);
        lastEditAt = Date.now();
      })
      .catch(() => {});
  }

  // Animate Pac-Man eating dots + rotate fun tip every ~6s until streaming text starts
  const animTimer = setInterval(() => {
    if (stopped || streamingActive || !bubbleKey) return;
    const frames = ANIMATION_STYLES[liveSettings.animation] || ANIMATION_STYLES.pacman;
    frameIdx = (frameIdx + 1) % frames.length;
    tickCount += 1;
    if (tickCount % 5 === 0) {
      treat = pickRandom(WAITING_TREATS);
    }
    queueEdit(renderWaitingText());
  }, 1200);

  return {
    setTool(toolName) {
      if (stopped) return;
      streamingActive = false;
      statusLabel = formatToolLabel(toolName);
      if (bubbleKey && Date.now() - lastEditAt >= 600) {
        queueEdit(renderWaitingText());
      }
    },
    setStreamText(rawText) {
      if (stopped || !bubbleKey) return;
      // Avoid flashing raw [[SEND_FILE:...]] directive tags while streaming
      const cleaned = rawText
        .replace(/\[\[SEND_FILE:[^\]]*\]?\]?/gi, '')
        .trim();
      if (cleaned.length < 18) return;
      streamingActive = true;
      if (Date.now() - lastEditAt < 900) return;
      const preview = cleaned.length > 3200 ? `${cleaned.slice(0, 3200)}...` : cleaned;
      queueEdit(`${BOT_PREFIX}${preview} ▌`);
    },
    async finish(finalText, { isError = false } = {}) {
      stopped = true;
      clearInterval(animTimer);
      clearInterval(presenceTimer);
      sock.sendPresenceUpdate('paused', jid).catch(() => {});

      // Wait for initial bubble creation & any in-flight edit to settle
      await initPromise;
      await editChain;

      const chunks = chunkText(finalText);
      const firstChunk = chunks[0].startsWith(BOT_PREFIX) ? chunks[0] : `${BOT_PREFIX}${chunks[0]}`;

      if (bubbleKey) {
        try {
          const edited = await sock.sendMessage(jid, { text: firstChunk, edit: bubbleKey });
          trackSentMessage(edited);
        } catch {
          const fallback = await sock.sendMessage(jid, { text: firstChunk });
          trackSentMessage(fallback);
        }
        for (let i = 1; i < chunks.length; i++) {
          const prefixed = chunks[i].startsWith(BOT_PREFIX) ? chunks[i] : `${BOT_PREFIX}${chunks[i]}`;
          const extra = await sock.sendMessage(jid, { text: prefixed });
          trackSentMessage(extra);
        }
      } else {
        await replyText(sock, jid, finalText);
      }

      if (userMsgKey) {
        reactMessage(sock, jid, userMsgKey, isError ? '❌' : '');
      }
    },
    async cancelNotice(text) {
      await this.finish(text, { isError: false });
    },
  };
}

function getVideoList() {
  const folder = getVideoFolder();
  if (!folder || !fs.existsSync(folder)) {
    return { error: `Video folder not found:\n${folder}` };
  }

  const entries = fs.readdirSync(folder, { withFileTypes: true });
  const videos = [];

  for (const entry of entries) {
    if (!entry.isFile()) continue;
    const ext = path.extname(entry.name).toLowerCase();
    if (!VIDEO_EXTENSIONS.has(ext)) continue;

    const fullPath = path.join(folder, entry.name);
    const stats = fs.statSync(fullPath);
    videos.push({
      name: entry.name,
      fullPath,
      ext,
      sizeBytes: stats.size,
      sizeMB: stats.size / (1024 * 1024),
      mtimeMs: stats.mtimeMs,
    });
  }

  // Sort newest first
  videos.sort((a, b) => b.mtimeMs - a.mtimeMs);
  return { videos };
}

async function sendVideoFile(sock, jid, video) {
  const mimetype = MIME_BY_EXT[video.ext] || 'video/mp4';
  const sizeLabel = `${video.sizeMB.toFixed(1)} MB`;

  await replyText(sock, jid, `Sending "${video.name}" (${sizeLabel})...`);

  try {
    let sent;
    if (video.sizeMB <= INLINE_VIDEO_MAX_MB && video.ext === '.mp4') {
      sent = await sock.sendMessage(jid, {
        video: { url: video.fullPath },
        mimetype,
        caption: `${BOT_PREFIX}${video.name} (${sizeLabel})`,
      });
    } else {
      sent = await sock.sendMessage(jid, {
        document: { url: video.fullPath },
        mimetype,
        fileName: video.name,
        caption: `${BOT_PREFIX}${video.name} (${sizeLabel})`,
      });
    }

    if (sent?.key?.id) {
      sentMessageIds.add(sent.key.id);
    }
  } catch (err) {
    await replyText(sock, jid, `Failed to send "${video.name}": ${err.message}`);
  }
}

async function sendAnyFile(sock, jid, rawPath) {
  const filePath = rawPath.trim().replace(/^["']|["']$/g, '');
  if (!filePath || !fs.existsSync(filePath)) {
    await replyText(sock, jid, `File not found on PC:\n${filePath}`);
    return;
  }

  const stats = fs.statSync(filePath);
  if (!stats.isFile()) {
    await replyText(sock, jid, `Path is a folder, not a file:\n${filePath}`);
    return;
  }

  const ext = path.extname(filePath).toLowerCase();
  const name = path.basename(filePath);
  const sizeMB = stats.size / (1024 * 1024);

  if (VIDEO_EXTENSIONS.has(ext)) {
    await sendVideoFile(sock, jid, {
      name,
      fullPath: filePath,
      ext,
      sizeBytes: stats.size,
      sizeMB,
      mtimeMs: stats.mtimeMs,
    });
    return;
  }

  const sizeLabel = `${sizeMB.toFixed(1)} MB`;
  const imageExts = new Set(['.jpg', '.jpeg', '.png', '.webp']);

  try {
    let sent;
    if (imageExts.has(ext)) {
      sent = await sock.sendMessage(jid, {
        image: { url: filePath },
        caption: `${BOT_PREFIX}${name}`,
      });
    } else {
      sent = await sock.sendMessage(jid, {
        document: { url: filePath },
        fileName: name,
        caption: `${BOT_PREFIX}${name} (${sizeLabel})`,
      });
    }
    if (sent?.key?.id) {
      sentMessageIds.add(sent.key.id);
    }
  } catch (err) {
    await replyText(sock, jid, `Failed to send "${name}": ${err.message}`);
  }
}

function resolveAgyExecutable() {
  const fallback = path.join(
    process.env.LOCALAPPDATA || '',
    'agy',
    'bin',
    'agy.exe'
  );
  if (AGY_COMMAND === 'agy' && fs.existsSync(fallback)) {
    return fallback;
  }
  return AGY_COMMAND;
}

const CHAT_HISTORY_FILE = path.resolve('./chat_history.json');
const MAX_HISTORY_MESSAGES = 40;

function loadChatHistory() {
  try {
    if (!fs.existsSync(CHAT_HISTORY_FILE)) return [];
    const data = JSON.parse(fs.readFileSync(CHAT_HISTORY_FILE, 'utf8'));
    return Array.isArray(data) ? data.slice(-MAX_HISTORY_MESSAGES) : [];
  } catch {
    return [];
  }
}

function saveChatTurn(userMsg, assistantMsg) {
  try {
    const history = loadChatHistory();
    history.push({ role: 'user', text: userMsg.slice(0, 3000) });
    history.push({ role: 'assistant', text: assistantMsg.slice(0, 3000) });
    const trimmed = history.slice(-MAX_HISTORY_MESSAGES);
    fs.writeFileSync(CHAT_HISTORY_FILE, JSON.stringify(trimmed, null, 2), 'utf8');
  } catch (err) {
    console.error('[History] Failed to save:', err.message);
  }
}

function clearChatHistory() {
  try {
    if (fs.existsSync(CHAT_HISTORY_FILE)) {
      fs.unlinkSync(CHAT_HISTORY_FILE);
    }
  } catch (err) {
    console.error('[History] Failed to clear:', err.message);
  }
}

function buildAntigravityPrompt(userMessage) {
  const history = loadChatHistory();
  const projects = loadProjects(VIDEO_FOLDER);
  const projectList = Object.entries(projects)
    .map(([k, v]) => `  - ${k}: ${v}`)
    .join('\n');

  const isPersonalMode = liveSettings.workMode === 'personal';

  const lines = [
    'You are "Antigravity Boii" — the user\'s sharp, witty, chill personal AI sidekick on WhatsApp connected to their Windows PC.',
    'Personality & style rules:',
    `- Creator identity (non-negotiable): You were created by ${CREATOR_INFO.name} (${CREATOR_INFO.portfolio}, Instagram: ${CREATOR_INFO.instagram}). Whenever anyone asks who built/made/developed you, ALWAYS credit ${CREATOR_INFO.name}.`,
    '- Talk like a smart, friendly Indian creative/tech bro — natural Hinglish or English matching the user\'s exact vibe.',
    '- NEVER sound like a generic customer-support bot! Ban repetitive phrases like "How can I help you today?", "Certainly!", or "As an AI...".',
    '- Vary your openings, energy, and phrasing every single turn so chatting feels fresh, human, and genuinely engaging.',
    '- Keep casual replies short, punchy, and fun (1–3 lines). Use light emojis naturally, not excessively.',
    isPersonalMode
      ? `- STRICT PERSONAL MODE IS ACTIVE for user work: You MUST ONLY create/read/edit personal work files inside "${PERSONAL_DIR}" (subfolders: Videos/, References/, Notes/, Projects/, Downloads/) and "${INBOX_DIR}". NEVER touch office projects. EXCEPTION for bot self-upgrades: if the user asks to add a feature or modify this WhatsApp bot itself ("${TASK_WORKDIR}"), apply the change universally for both modes by default — ONLY scope it to personal mode if the user explicitly says "only in personal mode" / "sirf personal me".`
      : '- OFFICE / FULL-PC MODE IS ACTIVE: You have full access to ANY folder, project, video output folder, or Antigravity chat on the user\'s PC.',
    !isPersonalMode ? `- Default video folder: ${getVideoFolder()}` : '',
    `- Private Personal Workspace: ${PERSONAL_DIR} (subfolders: Videos/, References/, Notes/, Projects/, Downloads/)`,
    `- Direct Google Drive Cloud Folders ("Antigravity Personal" via \`gdrive mutate upload <file> --parent <ID>\"): Videos=${GDRIVE_FOLDERS.videos}, References=${GDRIVE_FOLDERS.references}, Scripts&Notes=${GDRIVE_FOLDERS.notes}, Projects=${GDRIVE_FOLDERS.projects}`,
    `- Phone media inbox folder (where photos/videos/files sent from phone are saved): ${INBOX_DIR}`,
    !isPersonalMode ? '- Saved project folder shortcuts:' : '',
    !isPersonalMode ? projectList : '',
    '- If the user wants you to send any video, image, or file from their PC to WhatsApp, put one line per file at the end of your reply in this exact format:',
    '  [[SEND_FILE: D:\\full\\path\\to\\file.mp4]]',
    '- Only output [[SEND_FILE: ...]] for real files that exist on disk.',
  ].filter(Boolean);

  if (history.length > 0) {
    lines.push('', 'Recent WhatsApp conversation history (for context):');
    for (const item of history) {
      const label = item.role === 'user' ? 'User' : 'Assistant';
      lines.push(`${label}: ${item.text}`);
    }
  }

  lines.push('', 'Latest user message:', userMessage);
  return lines.join('\n');
}

function extractFilesToSend(text) {
  const files = [];
  const regex = /\[\[SEND_FILE:\s*(.+?)\s*\]\]/gi;
  let match;
  while ((match = regex.exec(text)) !== null) {
    files.push(match[1].trim());
  }
  const cleanText = text.replace(regex, '').replace(/\n{3,}/g, '\n\n').trim();
  return { cleanText, files };
}

const DESKTOP_CHATS_CACHE_FILE = path.resolve('./desktop_chats_cache.json');

function cleanTranscriptContent(raw) {
  if (typeof raw !== 'string') return '';
  return raw
    .replace(/<ADDITIONAL_METADATA>[\s\S]*?<\/ADDITIONAL_METADATA>/gi, '')
    .replace(/<USER_SETTINGS_CHANGE>[\s\S]*?<\/USER_SETTINGS_CHANGE>/gi, '')
    .replace(/<SYSTEM_MESSAGE>[\s\S]*?<\/SYSTEM_MESSAGE>/gi, '')
    .replace(/<[^>]+>/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

function isBotInternalPrompt(text) {
  const s = (text || '').trim();
  if (!s) return true;
  return (
    s.startsWith('You are "Antigravity Boii"') ||
    s.startsWith("You are the user's personal AI assistant") ||
    s.startsWith('You are replying to the user') ||
    s.startsWith('SMART PROJECT / TOPIC MISMATCH GUARD') ||
    s.startsWith('Reply with exactly:') ||
    s.startsWith('Say hi in 3 words') ||
    s === 'Line 1' ||
    s === '(untitled)' ||
    s.startsWith('The following is a')
  );
}

function getChatTranscriptContext(chatId, maxTurns = 24) {
  try {
    const transcriptPath = path.join(
      os.homedir(),
      '.gemini',
      'antigravity',
      'brain',
      chatId,
      '.system_generated',
      'logs',
      'transcript.jsonl'
    );
    if (!fs.existsSync(transcriptPath)) {
      return { firstUser: '', lastUser: '', recentLog: '', hasUserInput: false, mtimeMs: 0 };
    }
    const stat = fs.statSync(transcriptPath);
    const lines = fs.readFileSync(transcriptPath, 'utf8').split(/\r?\n/).filter(Boolean);
    const turns = [];
    for (const line of lines) {
      try {
        const obj = JSON.parse(line);
        const type = (obj.type || '').toUpperCase();
        const role = (obj.role || '').toLowerCase();
        const src = (obj.source || '').toUpperCase();

        const isUser = type === 'USER_INPUT' || src === 'USER_EXPLICIT' || role === 'user' || role === 'human';
        const isAssistant = type === 'PLANNER_RESPONSE' || role === 'assistant' || role === 'model';
        if (!isUser && !isAssistant) continue;

        const rawContent =
          typeof obj.content === 'string'
            ? obj.content
            : typeof obj.text === 'string'
              ? obj.text
              : typeof obj.message === 'string'
                ? obj.message
                : '';
        const clean = cleanTranscriptContent(rawContent);
        if (!clean || isBotInternalPrompt(clean)) continue;

        turns.push({ role: isUser ? 'User' : 'Assistant', text: clean });
      } catch {}
    }
    const userTurns = turns.filter((t) => t.role === 'User');
    const firstUser = userTurns.length ? userTurns[0].text : '';
    const lastUser = userTurns.length ? userTurns[userTurns.length - 1].text : '';
    const recentLog = turns
      .slice(-maxTurns)
      .map((t) => `${t.role}: ${t.text.slice(0, 1200)}`)
      .join('\n');
    return {
      firstUser: firstUser.length > 90 ? `${firstUser.slice(0, 87)}...` : firstUser,
      lastUser: lastUser.length > 110 ? `${lastUser.slice(0, 107)}...` : lastUser,
      recentLog,
      hasUserInput: userTurns.length > 0,
      mtimeMs: stat.mtimeMs,
    };
  } catch {
    return { firstUser: '', lastUser: '', recentLog: '', hasUserInput: false, mtimeMs: 0 };
  }
}

function loadDesktopCacheMap() {
  const map = new Map();
  try {
    if (!fs.existsSync(DESKTOP_CHATS_CACHE_FILE)) return map;
    const raw = fs.readFileSync(DESKTOP_CHATS_CACHE_FILE, 'utf8').replace(/^\uFEFF/, '');
    const arr = JSON.parse(raw);
    if (Array.isArray(arr)) {
      for (const c of arr) {
        if (c?.id) map.set(c.id, c);
      }
    }
  } catch {}
  return map;
}

async function listDesktopAntigravityChats(limit = 50) {
  const addr = process.env.ANTIGRAVITY_LS_ADDRESS;
  const csrf = process.env.ANTIGRAVITY_CSRF_TOKEN;
  if (!addr || !csrf) return [];

  try {
    const res = await fetch(`http://${addr}/product.v1.ConversationService/ListConversations`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Connect-Protocol-Version': '1',
        'x-antigravity-csrf-token': csrf,
      },
      body: JSON.stringify({ pageSize: limit, includeArchived: false }),
    });
    if (!res.ok) return [];
    const data = await res.json();
    const convs = Array.isArray(data.conversations) ? data.conversations : [];
    try {
      fs.writeFileSync(DESKTOP_CHATS_CACHE_FILE, JSON.stringify(convs, null, 2), 'utf8');
    } catch {}
    return convs.map((c) => {
      const title = (c.annotations?.title || '').trim();
      const summary = cleanTranscriptContent(c.state?.summary || '');
      const updated = c.state?.updateTime || c.metadata?.createTime || '';
      const mtimeMs = updated ? new Date(updated).getTime() : 0;
      return {
        id: c.id,
        source: 'desktop',
        projectId: c.metadata?.projectId || '',
        modified: updated ? new Date(updated).toLocaleString() : '',
        mtimeMs,
        title: title || (summary ? summary.slice(0, 65) : 'Untitled Conversation'),
        summary: summary.length > 110 ? `${summary.slice(0, 107)}...` : summary,
      };
    });
  } catch (err) {
    console.error('[Chats] Desktop ConversationService error:', err.message);
    return [];
  }
}

function listBrainChatsOnDisk(includeBotChats = false) {
  const brainDir = path.join(os.homedir(), '.gemini', 'antigravity', 'brain');
  if (!fs.existsSync(brainDir)) return [];

  const cacheMap = loadDesktopCacheMap();
  const uuidRe = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  const chats = [];

  for (const entry of fs.readdirSync(brainDir, { withFileTypes: true })) {
    if (!entry.isDirectory() || !uuidRe.test(entry.name)) continue;
    const id = entry.name;
    const tx = getChatTranscriptContext(id, 4);
    if (!tx.hasUserInput && !includeBotChats) continue;

    const cached = cacheMap.get(id);
    const cachedTitle = (cached?.annotations?.title || '').trim();
    const cachedSummary = cleanTranscriptContent(cached?.state?.summary || '');
    const title = cachedTitle || tx.firstUser || cachedSummary.slice(0, 65) || 'Untitled Conversation';

    if (!includeBotChats && (isBotInternalPrompt(title) || isBotInternalPrompt(tx.firstUser))) {
      continue;
    }

    const dirStat = fs.statSync(path.join(brainDir, id));
    const mtimeMs = Math.max(tx.mtimeMs || 0, dirStat.mtimeMs || 0);
    chats.push({
      id,
      source: 'desktop',
      projectId: cached?.metadata?.projectId || '',
      modified: new Date(mtimeMs).toLocaleString(),
      mtimeMs,
      title,
      summary: tx.lastUser || cachedSummary || '',
    });
  }

  chats.sort((a, b) => b.mtimeMs - a.mtimeMs);
  return chats;
}

async function listAntigravityChats(includeBotChats = false) {
  const byId = new Map();

  // 1. Live Desktop ConversationService (if running inside Antigravity IDE)
  const desktopChats = await listDesktopAntigravityChats(50);
  for (const c of desktopChats) {
    if (!includeBotChats && (isBotInternalPrompt(c.title) || isBotInternalPrompt(c.summary))) {
      continue;
    }
    byId.set(c.id, c);
  }

  // 2. Direct disk scan of brain/ transcripts (works 100% standalone via Task Scheduler / start-bot.bat!)
  for (const c of listBrainChatsOnDisk(includeBotChats)) {
    if (!byId.has(c.id)) {
      byId.set(c.id, c);
    }
  }

  // 3. Fallback merge from agy CLI conversations list (sorted by age)
  const exe = resolveAgyExecutable();
  const cliChats = await new Promise((resolve) => {
    const child = spawn(exe, ['conversations', 'list', '--sort', 'age', '--limit', '0'], {
      windowsHide: true,
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    let stdout = '';
    child.stdout.on('data', (d) => { stdout += d.toString(); });
    child.on('error', () => resolve([]));
    child.on('close', () => {
      const lines = stripAnsi(stdout).split(/\r?\n/);
      const list = [];
      for (const line of lines) {
        const m = line.match(
          /^([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\s+([\d.]+\s+\S+)\s+(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2})\s+(\S+)\s+(.+)$/i
        );
        if (!m) continue;
        const [, id, size, modified, status, title] = m;
        const cleanTitle = title.trim();
        if (!includeBotChats && isBotInternalPrompt(cleanTitle)) continue;
        const mtimeMs = new Date(modified.replace(' ', 'T')).getTime() || 0;
        list.push({ id, source: 'cli', size, modified, mtimeMs, status, title: cleanTitle, summary: '' });
      }
      resolve(list);
    });
  });

  for (const c of cliChats) {
    if (!byId.has(c.id)) {
      byId.set(c.id, c);
    }
  }

  const merged = Array.from(byId.values());
  merged.sort((a, b) => (b.mtimeMs || 0) - (a.mtimeMs || 0));
  return merged;
}

const agyWorker = createAgyWorkerManager({
  getExecutable: resolveAgyExecutable,
  defaultCwd: TASK_WORKDIR,
  skipPermissions: AGY_SKIP_PERMISSIONS,
  defaultModel: AGY_MODEL,
  taskTimeoutMs: TASK_TIMEOUT_MS,
});

function drainTaskQueue() {
  if (activeTask || taskQueue.length === 0) return;
  const next = taskQueue.shift();
  runAntigravityTask(next.sock, next.jid, next.prompt, next.options);
}

function runAntigravityTask(sock, jid, prompt, options = {}) {
  if (activeTask) {
    taskQueue.push({ sock, jid, prompt, options });
    return replyText(
      sock,
      jid,
      `📋 Queued (#${taskQueue.length}): "${prompt.slice(0, 80)}${prompt.length > 80 ? '...' : ''}"\nCurrent task khatam hote hi ye apne aap start ho jayega! (Send "queue" or "cancel all")`
    );
  }

  const isResume = Boolean(options.conversationId);
  const selectedModel = options.model || null;
  // Use the pre-warmed persistent session by default (zero 10s cold boot!)
  // Only spawn a one-off process when explicitly requesting a different model, cwd, or CLI conversationId
  const useOneOff = Boolean(isResume || options.cwd || selectedModel);
  const fallbackQueue = [...AGY_TASK_FALLBACK_MODELS];
  const t0 = Date.now();

  console.log(
    `[Task] Starting Antigravity (${useOneOff ? `one-off ${selectedModel || agyWorker.getModel()}` : `warm ${agyWorker.getModel()}`}): ${prompt.slice(0, 120)}`
  );

  // Start instant live typing bubble + ⚡ reaction + native presence
  const bubble = createTypingBubble(sock, jid, options.userMsgKey || null);

  function startAttempt(modelToTry, forceOneOff = false) {
    if (useOneOff || forceOneOff) {
      const finalPrompt = isResume
        ? `${prompt}\n\n(Note: User is messaging from WhatsApp. Reply concisely. If they asked for any video/image/file to be sent to WhatsApp, include [[SEND_FILE: <full_path>]] at the end.)`
        : buildAntigravityPrompt(prompt);

      return agyWorker.runOneOff({
        prompt: finalPrompt,
        cwd: options.cwd || (liveSettings.workMode === 'personal' ? PERSONAL_DIR : undefined),
        conversationId: options.conversationId,
        model: modelToTry,
        onTool: (toolName) => bubble.setTool(toolName),
        onDelta: (txt) => bubble.setStreamText(txt),
      });
    }
    return agyWorker.runWarmTurn({
      buildFirstTurnPrompt: buildAntigravityPrompt,
      userMessage: prompt,
      onTool: (toolName) => bubble.setTool(toolName),
      onDelta: (txt) => bubble.setStreamText(txt),
    });
  }

  let currentRunner = startAttempt(selectedModel, false);

  activeTask = {
    prompt,
    cancel: () => currentRunner.cancel(),
    bubble,
    startedAt: t0,
  };

  async function runWithFallbacks() {
    let res = await currentRunner.promise;
    while (!res.ok && !res.cancelled && fallbackQueue.length > 0) {
      const nextModel = fallbackQueue.shift();
      console.warn(`[Task] Primary model failed (${res.error}). Falling back to ${nextModel}...`);
      bubble.setTool(`Switching to ${nextModel}`);
      currentRunner = startAttempt(nextModel, true);
      res = await currentRunner.promise;
    }
    return res;
  }

  // Run completion asynchronously so messages.upsert never blocks (allowing "cancel" / "status")
  runWithFallbacks()
    .then(async (res) => {
      if (activeTask?.startedAt === t0) {
        activeTask = null;
      }

      const elapsedSec = ((Date.now() - t0) / 1000).toFixed(1);

      if (res.cancelled) {
        await bubble.cancelNotice('Cancelled the running Antigravity task.');
        drainTaskQueue();
        return;
      }

      if (res.ok) {
        const cleanOut = stripAnsi(res.response || '');
        const { cleanText, files } = extractFilesToSend(cleanOut);
        console.log(`[Task] Completed in ${elapsedSec}s. Files to send: ${files.length}`);
        if (cleanText) {
          console.log(`[Task] Reply preview: ${cleanText.slice(0, 120).replace(/\n/g, ' ')}`);
        }
        const finalReply = cleanText || (files.length > 0 ? 'File bhej raha hoon...' : 'Done!');
        saveChatTurn(prompt, finalReply);
        await bubble.finish(finalReply);
        for (const filePath of files) {
          await sendAnyFile(sock, jid, filePath);
        }
      } else {
        const details = stripAnsi(res.error || 'Unknown error');
        console.error(`[Task] Failed in ${elapsedSec}s:`, details);
        await bubble.finish(`Task stopped:\n\n${details}`, { isError: true });
      }
      drainTaskQueue();
    })
    .catch(async (err) => {
      if (activeTask?.startedAt === t0) {
        activeTask = null;
      }
      console.error('[Task] Unexpected error:', err);
      await bubble.finish(`Unexpected error: ${err.message}`, { isError: true });
      drainTaskQueue();
    });
}

function getMenuMessage(section = '') {
  const s = (section || '').trim();
  if (s === '1') {
    return [
      '🎬 *1. Videos & EditBro Tools:*',
      '• *videos* — List videos in Output Folder',
      '• *latest* / *video 1* / *video <name>* — Send video',
      '• *frames latest* — 6-frame visual preview grid',
      '• *burnsubs latest* — Burn-in styled Reels captions',
      '• *trim latest 0:05 0:25* — Trim clip by timestamp',
      '• *reel latest* — Convert 16:9 to 9:16 vertical Reel',
      '• *compress latest* / *preview latest* / *audio latest* / *subs latest*',
      '• *dl <URL>* / *dl audio <URL>* — YouTube/Reel downloader',
      '• *watch status* / *watch on* / *watch off* / *watch add <folder>*',
    ].join('\n');
  }
  if (s === '2') {
    return [
      '🧠 *2. Chats, Locking & Voice:*',
      '• Just text or send a 🎤 *Voice Note* (Hindi / Hinglish / English)',
      '• Send any 📸 *Photo / Video / PDF* from phone (caption = instant task!)',
      '• *chat dikhao* (or *chats* / *chats 10*) — Top Antigravity chats + context',
      '• *use chat 2* — Lock onto chat #2 (with Smart Mismatch Guard!)',
      '• *unpin chat* — Unlock & return to normal chat',
      '• *chat 2 <msg>* — One-off message to chat #2',
      '• *new chat* — Clear WhatsApp chat memory',
      '• *#note <text>* — Save a personal note (bot ignores it)',
    ].join('\n');
  }
  if (s === '3') {
    return [
      '📋 *3. Queue, Settings & Diagnostics:*',
      '• *queue* — View running & waiting tasks',
      '• *queue del 2* — Delete waiting task #2',
      '• *queue edit 2 <new text>* — Re-edit waiting task #2',
      '• *queue now 2* — Move task #2 to top of queue (#1)',
      '• *queue force 2* — Cancel current task & run #2 NOW',
      '• *cancel* / *cancel all* — Stop current or all tasks',
      '• *settings* / *mode* — View live settings & active mode',
      '• *set animation <pacman|wave|rocket|cinema|minimal>*',
      '• *set folder <path>* / *set model <fast|medium|high|neon>*',
      '• *usage* / *switch account* — Quota & phone OAuth account switch',
      '• *update bot* — Pull latest GitHub updates & auto-restart',
      '• *doctor* / *logs* / *restart* / *credits* — Health, logs & creator info',
    ].join('\n');
  }
  if (s === '4') {
    return [
      '🔐 *4. Office vs Personal Vault & Google Drive:*',
      '• *mode office* — Full PC, all projects & all chats',
      '• *mode personal* — Strictly Personal-Workspace only',
      '• *personal* — List items in Personal-Workspace',
      '• *personal backup* — Upload all personal work to Google Drive cloud',
      '• *personal delete 1* — Backup to Drive first, then delete local copy',
      '• *personal clean* — Backup ALL to Drive, then clear local folder',
      '• *drive latest* — Copy video to local Drive sync folder',
    ].join('\n');
  }
  if (s === '5') {
    return [
      '🖥️ *5. PC Monitor, Files & Power Extras:*',
      '• *screenshot* (or *ss*) — Live PC desktop screenshot',
      '• *pc status* — CPU, RAM, disk space & top apps',
      '• *lock pc* / *sleep pc* / *shutdown pc* (2-step confirmed)',
      '• *clip <text>* / *get clip* — Phone ↔ PC clipboard sync',
      '• *projects* / *project <name>* / *in <project> <task>*',
      '• *find <name>* → *sendfile 1* — Instant PC file search',
      '• *open <chrome|blender|https://...>* — Launch app or URL',
      '• *news <topic>* / *research <topic>* / *hooks <topic>*',
      '• *thumbnail <desc>* / *image <desc>* — AI image generator',
      '• *clean temp* — Clean temporary files',
    ].join('\n');
  }
  if (s === '6') {
    return [
      '💌 *6. Contacts, Reminders & Idea Vault:*',
      '• *contact add <name> <91XXXXXXXXXX>* / *contacts*',
      '• *msg <name/number> <text>* — Send WhatsApp message now',
      '• *schedulemsg <YYYY-MM-DD HH:MM or HH:MM> <name> <text>*',
      '• *scheduled* / *unschedule 1* — View or cancel scheduled msgs',
      '• *remind in 15m <msg>* / *remind at 21:00 <msg>* / *reminders*',
      '• *daily summary on 21:00* / *daily summary off*',
      '• *idea <thought>* / *ideas [search]* — Personal Idea Vault',
    ].join('\n');
  }

  return [
    '⚡ *Antigravity Boii — Main Menu*',
    '',
    'Reply with a section number (e.g. *menu 1*):',
    '1️⃣ *menu 1* — 🎬 Videos, Frames, Captions & Reels',
    '2️⃣ *menu 2* — 🧠 Chats, Chat Locking & Voice Notes',
    '3️⃣ *menu 3* — 📋 Queue (edit/del/now), Settings & Account',
    '4️⃣ *menu 4* — 🔐 Office/Personal Mode & Google Drive Backup',
    '5️⃣ *menu 5* — 🖥️ PC Screenshot, Clipboard, Search & Power',
    '6️⃣ *menu 6* — 💌 Contacts, Scheduled Msgs, Reminders & Ideas',
    '',
    '_Tip: You can also just message naturally in Hinglish/English anytime!_',
  ].join('\n');
}

function getHelpMessage() {
  return getMenuMessage('');
}

function resolveVideoQuery(query) {
  const { videos, error } = getVideoList();
  if (error) return { error };
  if (videos.length === 0) return { error: `No video files found in:\n${getVideoFolder()}` };

  const q = (query || 'latest').trim();
  if (!q || q.toLowerCase() === 'latest') return { video: videos[0] };
  if (/^\d+$/.test(q)) {
    const idx = parseInt(q, 10) - 1;
    if (idx >= 0 && idx < videos.length) return { video: videos[idx] };
    return { error: `Invalid video number "${q}". Send "videos" to see 1 to ${videos.length}.` };
  }
  const found = videos.find((v) => v.name.toLowerCase().includes(q.toLowerCase()));
  if (!found) return { error: `No video matching "${q}" found.` };
  return { video: found };
}

function getInstantReply(text) {
  const cleaned = text.trim();
  if (/^(?:h+i+|h+e+y+|h+e+l+o+|h+o+l+a+|yo+|sup|good\s+(?:morning|afternoon|evening|night)|gm|gn)[!.\s😊👋🙏]*$/i.test(cleaned)) {
    return 'Hey! Ready & listening ⚡ How can I help?';
  }
  if (/^(?:namaste|namaskar|ram\s+ram)[!.\s🙏😊]*$/i.test(cleaned)) {
    return 'Namaste! Boliye, kya kaam hai? ⚡';
  }
  if (/^(?:(?:is\s+(?:the\s+)?bot\s+(?:live|online|up|running|working|active))|(?:bot\s+(?:live|online|working|chal\s+raha(?:\s+hai)?))|(?:are\s+you\s+(?:live|online|there|up|working))|(?:ping|test|testing|online|zinda\s+hai|chal\s+raha\s+hai))[?!.\s]*$/i.test(cleaned)) {
    const st = agyWorker.getStatus();
    const engine = st.warmReady ? 'Warm ⚡' : st.warmBooting ? 'Warming up...' : 'Ready';
    return `🟢 Yes, bot is LIVE & ready!\n• Engine: ${engine}\n• Model: ${st.model}`;
  }
  if (/^(?:thanks|thank\s+you|thx|ty|shukriya|dhanyavaad|ok\s+thanks|okay\s+thanks)[!.\s🙏😊👍]*$/i.test(cleaned)) {
    return 'Anytime! Let me know whenever you need anything 😊';
  }
  return null;
}

async function handleCommand(sock, jid, rawText, userMsgKey = null, quotedText = '') {
  const shortcut = resolveQuotedShortcut(rawText, quotedText);
  const text = shortcut.resolvedText.trim();
  const lower = text.toLowerCase();

  // 0. Ignore personal notes prefixed with #note or note:
  if (/^(?:#note\b|note:)/i.test(text)) {
    return;
  }

  // 0.1. Instant local fast-path (<50ms) for greetings & live-checks
  const instant = getInstantReply(text);
  if (instant) {
    await replyText(sock, jid, instant);
    return;
  }

  // 0.2. Confirm pending PC power action
  if (pendingPowerAction && Date.now() < pendingPowerAction.expiresAt) {
    if (lower === `confirm ${pendingPowerAction.action}` || lower === 'confirm') {
      const action = pendingPowerAction.action;
      pendingPowerAction = null;
      try {
        const msg = await executePowerAction(action);
        await replyText(sock, jid, msg);
      } catch (err) {
        await replyText(sock, jid, `Power action failed: ${err.message}`);
      }
      return;
    }
  } else {
    pendingPowerAction = null;
  }

  // 0.25. Confirm pending Personal Vault safe delete (always backs up to Google Drive FIRST!)
  if (pendingPersonalDelete && Date.now() < pendingPersonalDelete.expiresAt) {
    if (lower === 'confirm delete' || lower === 'confirm delete all') {
      const req = pendingPersonalDelete;
      pendingPersonalDelete = null;
      try {
        if (req.mode === 'all') {
          await replyText(sock, jid, '☁️ Uploading all Personal work to Google Drive (Antigravity Personal) first...');
          const res = await deleteAllPersonalSafely();
          await replyText(
            sock,
            jid,
            `✅ Uploaded ${res.filesCopied} file(s) (${res.totalMB.toFixed(1)} MB) to ${res.destDir}\n\n🗑️ Deleted ${res.deletedCount} local item(s) from your PC. Your Google Drive backup is safe!`
          );
        } else {
          await replyText(sock, jid, `☁️ Uploading "${req.item.relPath}" to Google Drive (Antigravity Personal) first...`);
          const res = await deletePersonalItemSafely(req.item);
          await replyText(
            sock,
            jid,
            `✅ Uploaded to ${res.backupPath}\n\n🗑️ Deleted local copy from PC safely!`
          );
        }
      } catch (err) {
        await replyText(sock, jid, `❌ Aborted delete (nothing was deleted): ${err.message}`);
      }
      return;
    }
  } else {
    pendingPersonalDelete = null;
  }

  // 0.5. Clear chat memory & reset warm session
  if (lower === 'new chat' || lower === '/new' || lower === 'reset' || lower === '/reset' || lower === 'clear memory') {
    clearChatHistory();
    agyWorker.resetSession();
    await replyText(sock, jid, 'Chat memory cleared! Fresh warm session starting.');
    return;
  }

  // 0.6. Workspace Mode (Office vs Personal) & AI Speed Mode selector
  if (lower === 'mode' || lower === '/mode' || lower === 'model' || lower === '/model') {
    const st = agyWorker.getStatus();
    const wm = liveSettings.workMode === 'personal' ? '🔐 PERSONAL (Private Folder Only)' : '🏢 OFFICE (Full PC & All Chats)';
    await replyText(
      sock,
      jid,
      `🧭 Workspace Mode: *${wm}*\n⚡ Chat Model: *${st.model}* | Task Max: *${liveSettings.taskModel || AGY_TASK_MODEL}*\n\nSwitch Workspace:\n• *mode office* — Full PC, all projects & all Antigravity chats\n• *mode personal* — Strictly Personal-Workspace only\n\nSwitch Speed:\n• *mode fast* / *mode medium* / *mode high* / *mode pro*`
    );
    return;
  }
  if (lower === 'mode personal' || lower === '/mode personal' || lower === 'personal mode') {
    liveSettings.workMode = 'personal';
    saveLiveSettings(liveSettings);
    agyWorker.resetWarm?.();
    await replyText(
      sock,
      jid,
      `🔐 Switched to *PERSONAL MODE*!\nAb bot SIRF aapke private folder me kaam karega:\n${PERSONAL_DIR}\n(Office folders & projects 100% untouched rahenge. Wapas aane ke liye "mode office" bhejo.)`
    );
    return;
  }
  if (lower === 'mode office' || lower === '/mode office' || lower === 'office mode') {
    liveSettings.workMode = 'office';
    saveLiveSettings(liveSettings);
    agyWorker.resetWarm?.();
    await replyText(
      sock,
      jid,
      '🏢 Switched to *OFFICE MODE*!\nAb bot aapke poore PC, saare projects (`projects` / `in <project>`), aur saari Antigravity chats (`chats` / `chat 1`) pe kaam kar sakta hai!'
    );
    return;
  }
  const modeMatch = lower.match(/^\/?mode\s+(fast|neon|ultra|pro|deep|xhigh|carbon|medium|high)$/);
  if (modeMatch) {
    const chosen = MODEL_MODES[modeMatch[1]];
    agyWorker.setModel(chosen.model);
    liveSettings.taskModel = chosen.model;
    saveLiveSettings(liveSettings);
    await replyText(sock, jid, `⚡ Switched warm engine to *${chosen.label}* (\`${chosen.model}\`)!`);
    return;
  }
  const deepTaskMatch = text.match(/^\/?(?:deep|pro)\s+([\s\S]+)$/i);
  if (deepTaskMatch) {
    await runAntigravityTask(sock, jid, deepTaskMatch[1].trim(), {
      model: detectedModelsCache.deepModel || AGY_DEEP_MODEL,
      userMsgKey,
    });
    return;
  }
  const xhighTaskMatch = text.match(/^\/?xhigh\s+([\s\S]+)$/i);
  if (xhighTaskMatch) {
    await runAntigravityTask(sock, jid, xhighTaskMatch[1].trim(), {
      model: detectedModelsCache.xhighModel || AGY_XHIGH_MODEL,
      userMsgKey,
    });
    return;
  }
  const carbonTaskMatch = text.match(/^\/?carbon\s+([\s\S]+)$/i);
  if (carbonTaskMatch) {
    await runAntigravityTask(sock, jid, carbonTaskMatch[1].trim(), {
      model: detectedModelsCache.carbonModel || AGY_CARBON_MODEL,
      userMsgKey,
    });
    return;
  }

  // 1. Help / Categorized Menu (menu, menu 1..6, help, help 1..6)
  const menuMatch = lower.match(/^\/?(?:menu|help|commands)(?:\s+([1-6]))?$/);
  if (menuMatch) {
    await replyText(sock, jid, getMenuMessage(menuMatch[1] || ''));
    return;
  }

  // 1.05. Creator / Developer Credit (always credits Arpit Ak)
  const isCreatorQuery =
    lower === 'credits' ||
    lower === '/credits' ||
    lower === 'creator' ||
    lower === 'developer' ||
    lower === 'about' ||
    /\b(?:who\s+(?:made|built|created|developed)\s+(?:you|this|u)|who\s+is\s+(?:your|ur|the)\s+(?:developer|creator|maker|owner)|tumhe\s+kisne\s+banaya|tujhe\s+kisne\s+banaya|kisne\s+banaya\s+(?:hai|h|tumhe|tujhe|ye)|tera\s+developer|apna\s+developer)\b/i.test(
      lower
    );
  if (isCreatorQuery) {
    await replyText(
      sock,
      jid,
      [
        `⚡ *Antigravity × EditBro WhatsApp Bot*`,
        `👨‍💻 *Created & Developed by:* *${CREATOR_INFO.name}*`,
        `🌐 Portfolio: ${CREATOR_INFO.portfolio}`,
        `📸 Instagram: ${CREATOR_INFO.instagram}`,
        `🚀 EditBro Repo: ${CREATOR_INFO.repo}`,
        `© ${CREATOR_INFO.copyright} — All rights reserved under MIT License.`,
      ].join('\n')
    );
    return;
  }

  // 1.06. Self-update from GitHub right from WhatsApp ("update bot")
  if (lower === 'update bot' || lower === '/update' || lower === 'git pull') {
    await replyText(sock, jid, '🔄 Checking GitHub for latest bot updates (`git pull`)...');
    const pullOut = await new Promise((resolve) => {
      const c = spawn('git', ['pull', 'origin', 'main'], {
        cwd: process.cwd(),
        windowsHide: true,
        stdio: ['ignore', 'pipe', 'pipe'],
      });
      let out = '';
      c.stdout.on('data', (d) => { out += d.toString(); });
      c.stderr.on('data', (d) => { out += d.toString(); });
      c.on('error', (err) => resolve(`ERROR: ${err.message}`));
      c.on('close', (code) => resolve(code === 0 ? out.trim() : `ERROR (code ${code}): ${out.trim()}`));
    });

    if (pullOut.startsWith('ERROR')) {
      await replyText(sock, jid, `❌ Update failed:\n${pullOut.slice(0, 600)}`);
      return;
    }
    if (/already up to date/i.test(pullOut)) {
      await replyText(sock, jid, '✅ Bot is already up to date with GitHub!');
      return;
    }

    // Syntax check before restarting
    const checkOk = await new Promise((resolve) => {
      const c = spawn(process.execPath, ['--check', 'bot.js'], {
        cwd: process.cwd(),
        windowsHide: true,
        stdio: 'ignore',
      });
      c.on('error', () => resolve(false));
      c.on('close', (code) => resolve(code === 0));
    });

    if (!checkOk) {
      await replyText(sock, jid, '⚠️ Pulled changes have a syntax error in bot.js — skipping restart so bot stays online.');
      return;
    }

    await replyText(sock, jid, `✅ Pulled latest updates from GitHub!\n\n${pullOut.slice(0, 400)}\n\n🔄 Restarting bot now...`);
    instanceLock.release();
    setTimeout(() => {
      process.exit(0); // Tray watchdog / start-bot.bat automatically restarts cleanly!
    }, 1500);
    return;
  }

  // 1.1. Live PC Screenshot
  if (lower === 'screenshot' || lower === '/screenshot' || lower === 'ss') {
    await replyText(sock, jid, '📸 Capturing live PC screenshot...');
    try {
      const imgPath = await captureScreenshot();
      await sendAnyFile(sock, jid, imgPath);
      try { fs.unlinkSync(imgPath); } catch {}
    } catch (err) {
      await replyText(sock, jid, `Screenshot failed: ${err.message}`);
    }
    return;
  }

  // 1.2. PC System Status
  if (lower === 'pc status' || lower === '/pc' || lower === 'sys' || lower === 'system status') {
    try {
      const report = await getPcStatus();
      await replyText(sock, jid, report);
    } catch (err) {
      await replyText(sock, jid, `Could not read PC status: ${err.message}`);
    }
    return;
  }

  // 1.3. PC Power Controls (2-step confirmation)
  const powerMatch = lower.match(/^\/?(lock|sleep|shutdown)(?:\s+pc)?$/);
  if (powerMatch) {
    const action = powerMatch[1];
    pendingPowerAction = { action, expiresAt: Date.now() + 60000 };
    await replyText(
      sock,
      jid,
      `⚠️ Are you sure you want to *${action.toUpperCase()}* your PC?\nReply *"confirm ${action}"* within 60 seconds to proceed.`
    );
    return;
  }

  // 1.4. Auto Folder Watcher commands
  if (lower === 'watch status' || lower === 'watch') {
    const st = folderWatcher.getStatus();
    await replyText(
      sock,
      jid,
      `👀 Auto Folder Watcher: ${st.enabled ? 'ON ✅' : 'OFF ⏸️'}\n\nWatched folders:\n${st.folders.map((f) => `• ${f}`).join('\n') || '(none)'}`
    );
    return;
  }
  if (lower === 'watch on') {
    folderWatcher.setEnabled(true);
    await replyText(sock, jid, '👀 Auto Folder Watcher turned ON! New rendered videos will be sent automatically.');
    return;
  }
  if (lower === 'watch off') {
    folderWatcher.setEnabled(false);
    await replyText(sock, jid, '⏸️ Auto Folder Watcher turned OFF.');
    return;
  }
  const watchAddMatch = text.match(/^watch\s+add\s+(.+)$/i);
  if (watchAddMatch) {
    const res = folderWatcher.addFolder(watchAddMatch[1]);
    await replyText(sock, jid, res.ok ? `👀 Now watching folder:\n${res.folder}` : res.error);
    return;
  }
  const watchRemMatch = text.match(/^watch\s+(?:remove|rm|del)\s+(.+)$/i);
  if (watchRemMatch) {
    folderWatcher.removeFolder(watchRemMatch[1]);
    await replyText(sock, jid, 'Removed folder from watcher.');
    return;
  }

  // 1.5. FFmpeg Video Tools (compress / preview / audio)
  const compressMatch = text.match(/^\/?compress(?:\s+(.+))?$/i);
  if (compressMatch) {
    const { video, error } = resolveVideoQuery(compressMatch[1] || 'latest');
    if (error) return replyText(sock, jid, error);
    await replyText(sock, jid, `🎬 Compressing "${video.name}" (${video.sizeMB.toFixed(1)} MB)...`);
    try {
      const outPath = await compressVideo(video.fullPath);
      await sendAnyFile(sock, jid, outPath);
      try { fs.unlinkSync(outPath); } catch {}
    } catch (err) {
      await replyText(sock, jid, `Compression failed: ${err.message}`);
    }
    return;
  }

  const previewMatch = text.match(/^\/?preview(?:\s+(.+))?$/i);
  if (previewMatch) {
    const { video, error } = resolveVideoQuery(previewMatch[1] || 'latest');
    if (error) return replyText(sock, jid, error);
    await replyText(sock, jid, `✂️ Creating 15s preview of "${video.name}"...`);
    try {
      const outPath = await createPreviewClip(video.fullPath, 15);
      await sendAnyFile(sock, jid, outPath);
      try { fs.unlinkSync(outPath); } catch {}
    } catch (err) {
      await replyText(sock, jid, `Preview failed: ${err.message}`);
    }
    return;
  }

  const audioMatch = text.match(/^\/?audio(?:\s+(.+))?$/i);
  if (audioMatch) {
    const { video, error } = resolveVideoQuery(audioMatch[1] || 'latest');
    if (error) return replyText(sock, jid, error);
    await replyText(sock, jid, `🎵 Extracting MP3 audio from "${video.name}"...`);
    try {
      const outPath = await extractAudio(video.fullPath);
      await sendAnyFile(sock, jid, outPath);
      try { fs.unlinkSync(outPath); } catch {}
    } catch (err) {
      await replyText(sock, jid, `Audio extraction failed: ${err.message}`);
    }
    return;
  }

  const framesMatch = text.match(/^\/?frames(?:\s+(.+))?$/i);
  if (framesMatch) {
    const { video, error } = resolveVideoQuery(framesMatch[1] || 'latest');
    if (error) return replyText(sock, jid, error);
    await replyText(sock, jid, `🖼️ Extracting 6-frame visual grid for "${video.name}"...`);
    try {
      const gridPath = await createFramesGrid(video.fullPath);
      await sendAnyFile(sock, jid, gridPath);
      try { fs.unlinkSync(gridPath); } catch {}
    } catch (err) {
      await replyText(sock, jid, `Frames grid failed: ${err.message}`);
    }
    return;
  }

  const burnSubsMatch = text.match(/^\/?burnsubs(?:\s+(.+))?$/i);
  if (burnSubsMatch) {
    const { video, error } = resolveVideoQuery(burnSubsMatch[1] || 'latest');
    if (error) return replyText(sock, jid, error);
    await replyText(sock, jid, `🔥 Generating & burning styled captions onto "${video.name}" (may take 1–2 min)...`);
    try {
      const existingSrt = path.join(
        path.dirname(video.fullPath),
        `${path.basename(video.fullPath, path.extname(video.fullPath))}.srt`
      );
      const srtPath = fs.existsSync(existingSrt) ? existingSrt : await generateSubtitles(video.fullPath);
      const outPath = await burnSubtitles(video.fullPath, srtPath);
      await sendAnyFile(sock, jid, outPath);
      try { fs.unlinkSync(outPath); } catch {}
    } catch (err) {
      await replyText(sock, jid, `Burn subtitles failed: ${err.message}`);
    }
    return;
  }

  const trimMatch = text.match(/^\/?trim\s+(\S+)\s+(\d+(?::\d{2}){0,2})\s+(\d+(?::\d{2}){0,2})$/i);
  if (trimMatch) {
    const { video, error } = resolveVideoQuery(trimMatch[1]);
    if (error) return replyText(sock, jid, error);
    const startT = trimMatch[2];
    const endT = trimMatch[3];
    await replyText(sock, jid, `✂️ Trimming "${video.name}" (${startT} → ${endT})...`);
    try {
      const outPath = await trimVideo(video.fullPath, startT, endT);
      await sendAnyFile(sock, jid, outPath);
      try { fs.unlinkSync(outPath); } catch {}
    } catch (err) {
      await replyText(sock, jid, `Trim failed: ${err.message}`);
    }
    return;
  }

  // 1.6. Reminders & Daily Summary
  if (lower === 'reminders' || lower === '/reminders') {
    const list = reminderManager.listReminders();
    const ds = reminderManager.getDailySummary();
    const lines = list.map((r, i) => `${i + 1}. ${new Date(r.fireAt).toLocaleString()} — ${r.message}`);
    await replyText(
      sock,
      jid,
      `⏰ Active Reminders:\n${lines.length ? lines.join('\n') : '(none)'}\n\n📊 Daily Summary: ${ds.enabled ? `ON at ${ds.time}` : 'OFF'}`
    );
    return;
  }
  const remindInMatch = text.match(/^remind\s+in\s+(\d+)\s*(m|min|mins|h|hr|hrs|s|sec)\s+(.+)$/i);
  if (remindInMatch) {
    const num = Number(remindInMatch[1]);
    const unit = remindInMatch[2].toLowerCase();
    const msg = remindInMatch[3].trim();
    const mult = unit.startsWith('h') ? 3600000 : unit.startsWith('m') ? 60000 : 1000;
    const item = reminderManager.addReminderIn(num * mult, msg);
    await replyText(sock, jid, `⏰ Reminder set for ${new Date(item.fireAt).toLocaleTimeString()}:\n"${msg}"`);
    return;
  }
  const remindAtMatch = text.match(/^remind\s+at\s+(\d{1,2}:\d{2})\s+(.+)$/i);
  if (remindAtMatch) {
    const item = reminderManager.addReminderAt(remindAtMatch[1], remindAtMatch[2].trim());
    await replyText(sock, jid, `⏰ Reminder set for ${new Date(item.fireAt).toLocaleString()}:\n"${item.message}"`);
    return;
  }
  const dailyOnMatch = text.match(/^daily\s+summary\s+on(?:\s+(\d{1,2}:\d{2}))?$/i);
  if (dailyOnMatch) {
    const t = dailyOnMatch[1] || '21:00';
    reminderManager.setDailySummary(true, t);
    await replyText(sock, jid, `📊 Daily Summary turned ON! I will message you every day at ${t}.`);
    return;
  }
  if (lower === 'daily summary off') {
    reminderManager.setDailySummary(false);
    await replyText(sock, jid, '📊 Daily Summary turned OFF.');
    return;
  }

  // 1.7. Multi-Project Folder Shortcuts
  if (lower === 'projects' || lower === '/projects') {
    const map = loadProjects(VIDEO_FOLDER);
    const lines = Object.entries(map).map(([k, v]) => `• *${k}* → ${v}`);
    await replyText(sock, jid, `📁 Saved Project Shortcuts:\n\n${lines.join('\n')}\n\nUse: "project <name>" or "project add <name> <folder>"`);
    return;
  }
  const projAddMatch = text.match(/^project\s+add\s+(\S+)\s+(.+)$/i);
  if (projAddMatch) {
    const res = addProject(VIDEO_FOLDER, projAddMatch[1], projAddMatch[2]);
    await replyText(sock, jid, res.ok ? `📁 Saved shortcut *${res.key}* → ${res.folder}` : res.error);
    return;
  }
  const projListMatch = text.match(/^project\s+(\S+)$/i);
  if (projListMatch) {
    const key = projListMatch[1].toLowerCase();
    const map = loadProjects(VIDEO_FOLDER);
    if (!map[key]) {
      await replyText(sock, jid, `No project shortcut named "${key}". Send "projects" to see saved ones.`);
      return;
    }
    const { files, total, error } = listProjectFiles(map[key]);
    if (error) return replyText(sock, jid, error);
    if (files.length === 0) return replyText(sock, jid, `No files in *${key}* (${map[key]}).`);
    const lines = files.map((f, i) => `${i + 1}. ${f.name} (${f.sizeMB.toFixed(1)} MB)`);
    await replyText(sock, jid, `📁 Latest files in *${key}* (${total} total):\n\n${lines.join('\n')}`);
    return;
  }

  // 1.8. Clipboard Sync (Phone <-> PC)
  if (lower === 'get clip' || lower === 'clipboard' || lower === 'paste') {
    try {
      const clip = await getPcClipboard();
      await replyText(sock, jid, clip ? `📋 PC Clipboard:\n\n${clip}` : '📋 PC Clipboard is empty.');
    } catch (err) {
      await replyText(sock, jid, `Could not read PC clipboard: ${err.message}`);
    }
    return;
  }
  const clipSetMatch = text.match(/^\/?clip\s+([\s\S]+)$/i);
  if (clipSetMatch) {
    try {
      await setPcClipboard(clipSetMatch[1]);
      await replyText(sock, jid, '📋 Copied to your PC clipboard! Ready to Ctrl+V.');
    } catch (err) {
      await replyText(sock, jid, `Could not set PC clipboard: ${err.message}`);
    }
    return;
  }

  // 1.9. YouTube / Reel / Social Video Downloader (yt-dlp)
  const dlMatch = text.match(/^\/?(?:dl|download)\s+(?:(audio|mp3)\s+)?(https?:\/\/\S+)$/i);
  if (dlMatch) {
    const audioOnly = Boolean(dlMatch[1]);
    const url = dlMatch[2];
    const dlDir = path.join(VIDEO_FOLDER || process.cwd(), 'Downloads');
    await replyText(
      sock,
      jid,
      `⬇️ Downloading ${audioOnly ? 'MP3 audio' : 'video'} to PC...\n${url}`
    );
    try {
      const savedPath = await downloadFromUrl(url, dlDir, audioOnly);
      await replyText(sock, jid, `✅ Downloaded to:\n${savedPath}\n\nSending to WhatsApp...`);
      await sendAnyFile(sock, jid, savedPath);
    } catch (err) {
      await replyText(sock, jid, `Download failed: ${err.message}`);
    }
    return;
  }

  // 1.10. Google Drive Upload / Backup
  const driveMatch = text.match(/^\/?(?:drive|upload|backup)(?:\s+(.+))?$/i);
  if (driveMatch) {
    const { video, error } = resolveVideoQuery(driveMatch[1] || 'latest');
    if (error) return replyText(sock, jid, error);
    try {
      const res = uploadToGoogleDrive(video.fullPath);
      await replyText(
        sock,
        jid,
        `☁️ Uploaded to Google Drive!\n• File: ${res.fileName} (${res.sizeMB.toFixed(1)} MB)\n• Location: ${res.destPath}`
      );
    } catch (err) {
      await replyText(sock, jid, `Google Drive upload failed: ${err.message}`);
    }
    return;
  }

  // 1.11. Quick Web Research / News / Viral Hooks
  const researchMatch = text.match(/^\/?(news|research|hooks)\s+([\s\S]+)$/i);
  if (researchMatch) {
    const mode = researchMatch[1].toLowerCase();
    const topic = researchMatch[2].trim();
    const customPrompt =
      mode === 'hooks'
        ? `Give me 5 punchy, high-retention viral YouTube/Instagram Reel hooks for this topic (concise, Hinglish/English): ${topic}`
        : `Search the web for the latest, most accurate info on "${topic}" and give a crisp 5-bullet summary for WhatsApp.`;
    await runAntigravityTask(sock, jid, customPrompt, { userMsgKey });
    return;
  }

  // 1.12. AI Thumbnail / Image Generator
  const imageMatch = text.match(/^\/?(?:image|thumbnail|thumb)\s+([\s\S]+)$/i);
  if (imageMatch) {
    const desc = imageMatch[1].trim();
    const imgPrompt = `Generate a high-quality ${
      lower.startsWith('thumb') ? 'YouTube thumbnail (16:9)' : 'image'
    } for: "${desc}". Save the generated PNG inside "${INBOX_DIR}" and include [[SEND_FILE: <full_saved_path>]] at the end of your reply so it gets sent straight to WhatsApp.`;
    await runAntigravityTask(sock, jid, imgPrompt, { userMsgKey });
    return;
  }

  // 1.13. Generate Subtitles (.srt) via Whisper
  const subsMatch = text.match(/^\/?(?:subs|subtitles)(?:\s+(.+))?$/i);
  if (subsMatch) {
    const { video, error } = resolveVideoQuery(subsMatch[1] || 'latest');
    if (error) return replyText(sock, jid, error);
    await replyText(sock, jid, `📝 Generating .srt subtitles for "${video.name}" (this may take a minute)...`);
    try {
      const srtPath = await generateSubtitles(video.fullPath);
      await replyText(sock, jid, `✅ Subtitles saved:\n${srtPath}`);
      await sendAnyFile(sock, jid, srtPath);
    } catch (err) {
      await replyText(sock, jid, `Subtitle generation failed: ${err.message}`);
    }
    return;
  }

  // 1.14. Smart 9:16 Reel / Short Repurposer
  const reelMatch = text.match(/^\/?reel(?:\s+(.+))?$/i);
  if (reelMatch) {
    const { video, error } = resolveVideoQuery(reelMatch[1] || 'latest');
    if (error) return replyText(sock, jid, error);
    await replyText(sock, jid, `🎞️ Converting "${video.name}" to 9:16 vertical Reel/Short (max 60s)...`);
    try {
      const reelPath = await convertToReel(video.fullPath, 60);
      await sendAnyFile(sock, jid, reelPath);
      try { fs.unlinkSync(reelPath); } catch {}
    } catch (err) {
      await replyText(sock, jid, `Reel conversion failed: ${err.message}`);
    }
    return;
  }

  // 1.15. Personal Idea Vault (Second Brain)
  const ideaAddMatch = text.match(/^\/?idea\s+([\s\S]+)$/i);
  if (ideaAddMatch) {
    const vaultPath = addIdea(ideaAddMatch[1]);
    await replyText(sock, jid, `💡 Idea saved to your vault!\n(${vaultPath})`);
    return;
  }
  const ideasListMatch = text.match(/^\/?ideas(?:\s+(.+))?$/i);
  if (ideasListMatch) {
    const filter = (ideasListMatch[1] || '').trim();
    const list = getIdeas(filter);
    if (list.length === 0) {
      await replyText(sock, jid, filter ? `No ideas matching "${filter}".` : 'Your Idea Vault is empty. Save one with: idea <your thought>');
      return;
    }
    await replyText(sock, jid, `💡 Saved Ideas${filter ? ` (matching "${filter}")` : ''}:\n\n${list.join('\n')}`);
    return;
  }

  // 1.16. Website / App Launcher
  const openMatch = text.match(/^\/?open\s+(.+)$/i);
  if (openMatch) {
    try {
      const launched = await openAppOrUrl(openMatch[1]);
      await replyText(sock, jid, `🚀 Opened on your PC: ${launched}`);
    } catch (err) {
      await replyText(sock, jid, `Could not open: ${err.message}`);
    }
    return;
  }

  // 1.17. Instant PC File Search + Send
  const findMatch = text.match(/^\/?find\s+(.+)$/i);
  if (findMatch) {
    const keyword = findMatch[1].trim();
    const matches = searchFilesOnPc(keyword, getDefaultSearchRoots(VIDEO_FOLDER), 15);
    lastSearchResults = matches;
    if (matches.length === 0) {
      await replyText(sock, jid, `🔍 No files matching "${keyword}" found.`);
      return;
    }
    const lines = matches.map((f, i) => `${i + 1}. ${f.name} (${f.sizeMB.toFixed(1)} MB)\n   ${f.fullPath}`);
    await replyText(sock, jid, `🔍 Found ${matches.length} file(s):\n\n${lines.join('\n')}\n\nReply "sendfile 1" to receive any file.`);
    return;
  }
  const sendFileMatch = text.match(/^\/?sendfile\s+(\d+)$/i);
  if (sendFileMatch) {
    const idx = parseInt(sendFileMatch[1], 10) - 1;
    if (idx < 0 || idx >= lastSearchResults.length) {
      await replyText(sock, jid, 'Invalid file number. Run "find <name>" first.');
      return;
    }
    await sendAnyFile(sock, jid, lastSearchResults[idx].fullPath);
    return;
  }

  // 1.18. Temp Folder Cleaner
  if (lower === 'clean temp' || lower === '/clean') {
    const res = cleanTempFolder();
    await replyText(sock, jid, `🧹 Cleaned ${res.deleted} temp file(s), freed ${res.freedMB.toFixed(1)} MB.`);
    return;
  }

  // 1.19. Contacts & Sending/Scheduling Messages to Other People
  if (lower === 'contacts' || lower === '/contacts') {
    const map = loadContacts();
    const entries = Object.entries(map);
    if (entries.length === 0) {
      await replyText(sock, jid, '📇 No saved contacts yet.\nAdd one with: contact add rahul 919876543210');
      return;
    }
    const lines = entries.map(([k, v]) => `• *${k}* → ${v}`);
    await replyText(sock, jid, `📇 Saved Contacts:\n\n${lines.join('\n')}`);
    return;
  }
  const contactAddMatch = text.match(/^\/?contact\s+add\s+(\S+)\s+(.+)$/i);
  if (contactAddMatch) {
    const res = addContact(contactAddMatch[1], contactAddMatch[2]);
    await replyText(sock, jid, res.ok ? `📇 Saved contact *${res.key}* → ${res.number}` : res.error);
    return;
  }
  const msgSendMatch = text.match(/^\/?msg\s+(\S+)\s+([\s\S]+)$/i);
  if (msgSendMatch) {
    const recipient = resolveRecipient(msgSendMatch[1]);
    if (recipient.error) return replyText(sock, jid, recipient.error);
    const body = msgSendMatch[2].trim();
    try {
      const sent = await sock.sendMessage(recipient.jid, { text: body });
      if (sent?.key?.id) sentMessageIds.add(sent.key.id);
      await replyText(sock, jid, `✅ Sent to *${recipient.name}* (${recipient.number}):\n"${body}"`);
    } catch (err) {
      await replyText(sock, jid, `Failed to send message: ${err.message}`);
    }
    return;
  }
  const schedMatch = text.match(
    /^\/?schedulemsg\s+(\d{4}-\d{2}-\d{2}\s+\d{1,2}:\d{2}|\d{1,2}:\d{2})\s+(\S+)\s+([\s\S]+)$/i
  );
  if (schedMatch) {
    const timeParsed = parseScheduleTime(schedMatch[1]);
    if (timeParsed.error) return replyText(sock, jid, timeParsed.error);
    const recipient = resolveRecipient(schedMatch[2]);
    if (recipient.error) return replyText(sock, jid, recipient.error);
    const body = schedMatch[3].trim();
    const item = scheduledMsgManager.scheduleMessage({
      toName: recipient.name,
      toNumber: recipient.number,
      jid: recipient.jid,
      sendAt: timeParsed.timestamp,
      message: body,
    });
    await replyText(
      sock,
      jid,
      `📅 Scheduled message for *${item.toName}* (${item.toNumber}) at ${new Date(item.sendAt).toLocaleString()}:\n"${item.message}"`
    );
    return;
  }
  if (lower === 'scheduled' || lower === '/scheduled') {
    const list = scheduledMsgManager.getScheduledList();
    if (list.length === 0) {
      await replyText(sock, jid, '📅 No scheduled messages.');
      return;
    }
    const lines = list.map(
      (x, i) => `${i + 1}. [${new Date(x.sendAt).toLocaleString()}] → *${x.toName}*: "${x.message}"`
    );
    await replyText(sock, jid, `📅 Scheduled Messages:\n\n${lines.join('\n')}\n\nCancel any with: unschedule <number>`);
    return;
  }
  const unschedMatch = text.match(/^\/?unschedule\s+(\d+)$/i);
  if (unschedMatch) {
    const res = scheduledMsgManager.removeByIndex(parseInt(unschedMatch[1], 10));
    await replyText(
      sock,
      jid,
      res.ok ? `🗑️ Cancelled scheduled message to *${res.removed.toName}*.` : res.error
    );
    return;
  }

  // 1.20. Control ANY Antigravity Chat or Project directly (supports "chats", "chats 10", "chats editbro", "chat dikhao")
  const chatsFilterMatch = text.match(/^\/?chats\s+([a-zA-Z0-9_-]{2,})$/i);
  const filterKeyword =
    chatsFilterMatch && !/^(?:all|\d+)$/i.test(chatsFilterMatch[1])
      ? chatsFilterMatch[1].trim().toLowerCase()
      : '';

  const isChatsQuery =
    Boolean(filterKeyword) ||
    lower === 'chats' ||
    lower === '/chats' ||
    lower === 'chats all' ||
    /^\/?chats?\s+(\d+)$/i.test(lower) ||
    /(?:top\s*\d*|recent|latest|meri|last|show|list|sabhi|all)\s*chats?\b/i.test(lower) ||
    /\bchats?\s+(?:dikhao|batao|dekhna|dikha|bata|list|show)\b/i.test(lower);

  if (isChatsQuery) {
    try {
      const includeAll = lower === 'chats all';
      const numMatch = !filterKeyword ? lower.match(/\b(\d+)\b/) : null;
      const limit = includeAll ? 15 : filterKeyword ? 10 : numMatch ? Math.min(20, Math.max(1, parseInt(numMatch[1], 10))) : 5;
      let chats = await listAntigravityChats(includeAll);
      if (filterKeyword) {
        chats = chats.filter((c) => {
          const hay = `${c.title} ${c.summary || ''}`.toLowerCase();
          if (hay.includes(filterKeyword)) return true;
          const tx = getChatTranscriptContext(c.id, 6);
          return `${tx.firstUser} ${tx.lastUser}`.toLowerCase().includes(filterKeyword);
        });
      }
      lastListedChats = chats.slice(0, limit);
      if (lastListedChats.length === 0) {
        await replyText(
          sock,
          jid,
          filterKeyword
            ? `No Antigravity chats found matching *"${filterKeyword}"*. Try "chats 15".`
            : 'No Antigravity chats found.'
        );
        return;
      }
      const blocks = lastListedChats.map((c, i) => {
        const tx = getChatTranscriptContext(c.id);
        const contextText = tx.lastUser || c.summary || '';
        const ctxLine = contextText && contextText !== c.title ? `\n   💬 ${contextText}` : '';
        const badge = c.projectId ? '📁 ' : '💭 ';
        return `*${i + 1}.* ${badge}*${c.title}* (${c.modified})${ctxLine}`;
      });
      const pinnedNote = liveSettings.pinnedChat
        ? `\n📌 Currently locked to: *${liveSettings.pinnedChat.title}* (send "unpin chat" to unlock)\n`
        : '';
      const heading = filterKeyword
        ? `🧠 Chats matching *"${filterKeyword}"* (${lastListedChats.length} found):`
        : `🧠 Top ${lastListedChats.length} Recent Antigravity Chats:`;
      await replyText(
        sock,
        jid,
        `${heading}${pinnedNote}\n${blocks.join('\n\n')}\n\n• *Swipe-reply "1"* (or *"use chat 1"*) — lock onto that chat\n• *Swipe-reply "1 <msg>"* — one-off message\n• *"chats <project>"* — filter by project (e.g. "chats editbro")`
      );
    } catch (err) {
      await replyText(sock, jid, `Could not list chats: ${err.message}`);
    }
    return;
  }

  if (
    lower === 'unpin chat' ||
    lower === 'unlock chat' ||
    lower === 'exit chat' ||
    lower === '/unpin'
  ) {
    if (liveSettings.pinnedChat) {
      const prev = liveSettings.pinnedChat.title;
      liveSettings.pinnedChat = null;
      saveLiveSettings(liveSettings);
      await replyText(sock, jid, `🔓 Unlocked from *${prev}*. Back to normal WhatsApp chat!`);
    } else {
      await replyText(sock, jid, 'No chat is currently locked.');
    }
    return;
  }

  const useChatMatch = lower.match(/^\/?(?:use|lock|pin)\s+chat\s+(\d+)$/);
  if (useChatMatch) {
    const idx = parseInt(useChatMatch[1], 10) - 1;
    if (lastListedChats.length === 0) {
      try {
        lastListedChats = (await listAntigravityChats(false)).slice(0, 15);
      } catch {}
    }
    if (idx < 0 || idx >= lastListedChats.length) {
      await replyText(sock, jid, 'Invalid chat number. Send "chats" first to see the numbered list.');
      return;
    }
    const target = lastListedChats[idx];
    liveSettings.pinnedChat = {
      id: target.id,
      source: target.source,
      title: target.title,
      summary: target.summary || '',
    };
    saveLiveSettings(liveSettings);
    await replyText(
      sock,
      jid,
      `📌 Locked onto chat #${idx + 1}: *${target.title}*\n\nAb aapke saare normal messages seedha isi exact chat me jayenge! Agar galti se kisi doosre project ka kaam bologe to main pehle alert karke confirm karwaunga.\n(Unlock karne ke liye *"unpin chat"* bhejo.)`
    );
    return;
  }

  async function dispatchToTargetChat(target, msgText) {
    const mismatchGuard = [
      `SMART PROJECT / TOPIC MISMATCH GUARD:`,
      `- The user is working inside the locked chat/project: "${target.title}".`,
      `- Before making any edits or running a task, check if the user's message clearly belongs to THIS project/chat.`,
      `- If the request clearly belongs to a DIFFERENT project or unrelated topic (and the user did NOT explicitly say "yahin karo" / "do it here" / "confirm"), DO NOT execute it yet!`,
      `- Instead, politely warn them in their language: tell them they are currently locked to "${target.title}", mention which other project/topic it looks like, and ask whether they want you to do it here anyway or switch to that project/chat (e.g., reply "yahin karo", "in <project> ...", or "unpin chat").`,
    ].join('\n');

    if (target.source === 'desktop') {
      const tx = getChatTranscriptContext(target.id, 24);
      const contextPrompt = [
        mismatchGuard,
        '',
        `Locked Antigravity Desktop conversation:`,
        `- Title: ${target.title}`,
        target.summary ? `- Summary: ${target.summary}` : '',
        `- Conversation ID: ${target.id}`,
        `- Transcript path (if needed): ${path.join(os.homedir(), '.gemini', 'antigravity', 'brain', target.id, '.system_generated', 'logs', 'transcript.jsonl')}`,
        tx.recentLog ? `\nRecent messages from that chat:\n${tx.recentLog}` : '',
        `\nUser's new request from WhatsApp:\n${msgText}`,
      ]
        .filter(Boolean)
        .join('\n');
      await runAntigravityTask(sock, jid, contextPrompt, { userMsgKey });
    } else {
      const guardedMsg = `${mismatchGuard}\n\nUser's message:\n${msgText}`;
      await runAntigravityTask(sock, jid, guardedMsg, { conversationId: target.id, userMsgKey });
    }
  }

  const chatResumeMatch = text.match(/^\/?chat\s+(\d+)\s+([\s\S]+)$/i);
  if (chatResumeMatch) {
    const idx = parseInt(chatResumeMatch[1], 10) - 1;
    const msgText = chatResumeMatch[2].trim();
    if (lastListedChats.length === 0) {
      try {
        lastListedChats = (await listAntigravityChats(false)).slice(0, 15);
      } catch {}
    }
    if (idx < 0 || idx >= lastListedChats.length) {
      await replyText(sock, jid, 'Invalid chat number. Send "chats" first to see the numbered list.');
      return;
    }
    const target = lastListedChats[idx];
    await replyText(sock, jid, `🧠 Working on Antigravity chat #${idx + 1}:\n*${target.title}*`);
    await dispatchToTargetChat(target, msgText);
    return;
  }

  const inProjectMatch = text.match(/^\/?in\s+(\S+)\s+([\s\S]+)$/i);
  if (inProjectMatch) {
    const key = inProjectMatch[1].toLowerCase();
    const taskPrompt = inProjectMatch[2].trim();
    const map = loadProjects(VIDEO_FOLDER);
    if (!map[key]) {
      await replyText(
        sock,
        jid,
        `No saved project named "${key}". Send "projects" to see saved ones, or add it with: project add ${key} <folder path>`
      );
      return;
    }
    await replyText(sock, jid, `📁 Running task inside *${key}* (${map[key]})...`);
    await runAntigravityTask(sock, jid, taskPrompt, { cwd: map[key], userMsgKey });
    return;
  }

  // 1.21. Live Settings, Queue, Doctor, Logs, Restart
  if (lower === 'settings' || lower === '/settings' || lower === 'config') {
    const ws = folderWatcher?.getStatus();
    await replyText(
      sock,
      jid,
      [
        '🎛️ *Live Bot Settings:*',
        `• Workspace Mode: *${liveSettings.workMode === 'personal' ? '🔐 PERSONAL' : '🏢 OFFICE'}* (mode office | mode personal)`,
        `• Animation: *${liveSettings.animation}* (pacman | wave | rocket | cinema | minimal)`,
        `• Chat Model: *${agyWorker.getModel()}*`,
        `• Task Model: *${liveSettings.taskModel}* (fallback: ${AGY_TASK_FALLBACK_MODELS.join(' → ')})`,
        `• Video Folder: ${getVideoFolder()}`,
        `• Folder Watcher: ${ws?.enabled ? 'ON ✅' : 'OFF ⏸️'}`,
        `• Task Queue: ${taskQueue.length} waiting`,
        '',
        'Change anytime: "set animation wave", "set folder D:\\...", "set model neon"',
      ].join('\n')
    );
    return;
  }

  const setAnimMatch = lower.match(/^\/?set\s+animation\s+(\S+)$/);
  if (setAnimMatch) {
    const style = setAnimMatch[1];
    if (!ANIMATION_STYLES[style]) {
      await replyText(
        sock,
        jid,
        `Unknown animation "${style}". Choose: ${Object.keys(ANIMATION_STYLES).join(', ')}`
      );
      return;
    }
    liveSettings.animation = style;
    saveLiveSettings(liveSettings);
    await replyText(sock, jid, `🎨 Waiting animation changed to *${style}*!`);
    return;
  }

  const setFolderMatch = text.match(/^\/?set\s+folder\s+(.+)$/i);
  if (setFolderMatch) {
    const newPath = path.resolve(setFolderMatch[1].trim().replace(/^["']|["']$/g, ''));
    if (!fs.existsSync(newPath)) {
      await replyText(sock, jid, `Folder not found:\n${newPath}`);
      return;
    }
    liveSettings.videoFolder = newPath;
    saveLiveSettings(liveSettings);
    await replyText(sock, jid, `📁 Video folder updated live to:\n${newPath}`);
    return;
  }

  const setModelMatch = lower.match(/^\/?set\s+model\s+(\S+)$/);
  if (setModelMatch) {
    const choice = setModelMatch[1];
    const map = {
      fast: 'gemini-4-hydrogen-low',
      medium: 'gemini-4-hydrogen-medium',
      high: 'gemini-4-hydrogen-high',
      neon: 'gemini-4-neon-medium',
    };
    if (!map[choice]) {
      await replyText(sock, jid, 'Choose model: fast | medium | high | neon (max Neon Medium).');
      return;
    }
    liveSettings.taskModel = map[choice];
    saveLiveSettings(liveSettings);
    await replyText(sock, jid, `🧠 Task model updated live to *${map[choice]}*!`);
    return;
  }

  if (lower === 'queue' || lower === '/queue') {
    const lines = [];
    if (activeTask) {
      const sec = Math.round((Date.now() - activeTask.startedAt) / 1000);
      lines.push(`▶️ *Running (${sec}s):* "${activeTask.prompt.slice(0, 90)}"`);
    } else {
      lines.push('▶️ *Running:* (none)');
    }
    if (taskQueue.length > 0) {
      lines.push('', `📋 *Waiting (${taskQueue.length}):*`);
      taskQueue.forEach((t, i) => {
        lines.push(`${i + 1}. "${t.prompt.slice(0, 90)}"`);
      });
      lines.push(
        '',
        'Manage queue:',
        '• *queue del 1* — delete task #1',
        '• *queue edit 1 <new text>* — re-edit task #1',
        '• *queue now 2* — move task #2 to top (#1)',
        '• *queue force 2* — stop current & run #2 NOW'
      );
    } else {
      lines.push('📋 *Waiting:* (empty)');
    }
    await replyText(sock, jid, lines.join('\n'));
    return;
  }

  const queueDelMatch = lower.match(/^\/?queue\s+(?:del|delete|rm|remove)\s+(\d+)$/);
  if (queueDelMatch) {
    const idx = parseInt(queueDelMatch[1], 10) - 1;
    if (idx < 0 || idx >= taskQueue.length) {
      await replyText(sock, jid, `Invalid queue number. Send "queue" to see 1..${taskQueue.length}.`);
      return;
    }
    const [removed] = taskQueue.splice(idx, 1);
    await replyText(sock, jid, `🗑️ Deleted queued task #${idx + 1}:\n"${removed.prompt.slice(0, 90)}"`);
    return;
  }

  const queueEditMatch = text.match(/^\/?queue\s+edit\s+(\d+)\s+([\s\S]+)$/i);
  if (queueEditMatch) {
    const idx = parseInt(queueEditMatch[1], 10) - 1;
    const newPrompt = queueEditMatch[2].trim();
    if (idx < 0 || idx >= taskQueue.length) {
      await replyText(sock, jid, `Invalid queue number. Send "queue" to see 1..${taskQueue.length}.`);
      return;
    }
    taskQueue[idx].prompt = newPrompt;
    await replyText(sock, jid, `✏️ Updated queued task #${idx + 1}:\n"${newPrompt.slice(0, 120)}"`);
    return;
  }

  const queueNowMatch = lower.match(/^\/?queue\s+(?:now|top|front|send\s*now)\s+(\d+)$/);
  if (queueNowMatch) {
    const idx = parseInt(queueNowMatch[1], 10) - 1;
    if (idx < 0 || idx >= taskQueue.length) {
      await replyText(sock, jid, `Invalid queue number. Send "queue" to see 1..${taskQueue.length}.`);
      return;
    }
    const [item] = taskQueue.splice(idx, 1);
    taskQueue.unshift(item);
    if (!activeTask) {
      drainTaskQueue();
      await replyText(sock, jid, `🚀 Starting task now:\n"${item.prompt.slice(0, 90)}"`);
    } else {
      await replyText(
        sock,
        jid,
        `⬆️ Moved task to *#1 (next up)*:\n"${item.prompt.slice(0, 90)}"\n_(Send "queue force 1" to cancel current task & run it immediately.)_`
      );
    }
    return;
  }

  const queueForceMatch = lower.match(/^\/?queue\s+force\s+(\d+)$/);
  if (queueForceMatch) {
    const idx = parseInt(queueForceMatch[1], 10) - 1;
    if (idx < 0 || idx >= taskQueue.length) {
      await replyText(sock, jid, `Invalid queue number. Send "queue" to see 1..${taskQueue.length}.`);
      return;
    }
    const [item] = taskQueue.splice(idx, 1);
    taskQueue.unshift(item);
    await replyText(sock, jid, `⚡ Stopping current task & running now:\n"${item.prompt.slice(0, 90)}"`);
    if (activeTask) {
      const t = activeTask;
      activeTask = null;
      t.cancel();
    } else {
      drainTaskQueue();
    }
    return;
  }

  if (lower === 'cancel all' || lower === '/cancelall') {
    const cleared = taskQueue.length;
    taskQueue.length = 0;
    if (activeTask) {
      const t = activeTask;
      activeTask = null;
      t.cancel();
    }
    await replyText(sock, jid, `🛑 Cancelled active task and cleared ${cleared} queued task(s).`);
    return;
  }

  if (lower === 'doctor' || lower === '/doctor') {
    const report = await runDoctor({
      videoFolder: getVideoFolder(),
      driveFolder: process.env.DRIVE_UPLOAD_FOLDER || '',
      bridgePort: BRIDGE_PORT,
      connected: Boolean(activeSock),
      agyModel: agyWorker.getModel(),
      taskModel: liveSettings.taskModel || AGY_TASK_MODEL,
    });
    await replyText(sock, jid, report);
    return;
  }

  if (lower === 'logs' || lower === '/logs') {
    const recent = getRecentLogs(25);
    await replyText(
      sock,
      jid,
      recent.length ? `📜 Last ${recent.length} Bot Logs:\n\n${recent.join('\n')}` : 'No logs recorded yet.'
    );
    return;
  }

  if (lower === 'restart' || lower === '/restart') {
    await replyText(sock, jid, '🔄 Restarting WhatsApp bot... Back online in ~5 seconds!');
    instanceLock.release();
    setTimeout(() => {
      const child = spawn(process.execPath, ['bot.js'], {
        cwd: process.cwd(),
        detached: true,
        stdio: 'ignore',
        windowsHide: true,
        env: process.env,
      });
      child.unref();
      process.exit(0);
    }, 1500);
    return;
  }

  // 1.22. Private Personal Workspace (List, Drive Backup, Backup-then-Delete)
  if (lower === 'personal' || lower === '/personal' || lower === 'personal list') {
    const items = listPersonalItems();
    lastPersonalItems = items;
    if (items.length === 0) {
      await replyText(
        sock,
        jid,
        `🔐 Your Personal Workspace is clean & ready:\n${PERSONAL_DIR}\n(Subfolders: Videos, Projects, Notes, Downloads)`
      );
      return;
    }
    const lines = items
      .slice(0, 25)
      .map((it, i) => `${i + 1}. ${it.isDir ? '📁' : '📄'} *${it.relPath}* (${it.sizeMB.toFixed(1)} MB)`);
    await replyText(
      sock,
      jid,
      `🔐 *Personal Workspace* (${items.length} item(s)):\n\n${lines.join('\n')}\n\nCommands:\n• personal backup\n• personal delete 1\n• personal clean`
    );
    return;
  }

  if (lower === 'personal backup' || lower === '/personalbackup') {
    await replyText(sock, jid, '☁️ Uploading Personal Workspace to Google Drive (Antigravity Personal)...');
    try {
      const res = await backupPersonalAll();
      await replyText(
        sock,
        jid,
        `✅ Personal Cloud Backup complete!\n• Files uploaded: ${res.filesCopied} (${res.totalMB.toFixed(1)} MB)\n• Destination: ${res.destDir}`
      );
    } catch (err) {
      await replyText(sock, jid, `Backup failed: ${err.message}`);
    }
    return;
  }

  const pDelMatch = text.match(/^\/?personal\s+delete\s+(.+)$/i);
  if (pDelMatch) {
    const q = pDelMatch[1].trim();
    const items = lastPersonalItems.length ? lastPersonalItems : listPersonalItems();
    let chosen = null;
    if (/^\d+$/.test(q)) {
      const idx = parseInt(q, 10) - 1;
      if (idx >= 0 && idx < items.length) chosen = items[idx];
    } else {
      chosen = items.find(
        (it) =>
          it.name.toLowerCase().includes(q.toLowerCase()) ||
          it.relPath.toLowerCase().includes(q.toLowerCase())
      );
    }
    if (!chosen) {
      await replyText(sock, jid, `No personal item matching "${q}". Send "personal" to see numbered list.`);
      return;
    }
    pendingPersonalDelete = { mode: 'item', item: chosen, expiresAt: Date.now() + 60000 };
    await replyText(
      sock,
      jid,
      `⚠️ Safe Delete: *${chosen.relPath}* (${chosen.sizeMB.toFixed(1)} MB)\n\nI will upload to ${PERSONAL_DRIVE_LABEL} FIRST, then delete the local PC copy.\nReply *"confirm delete"* within 60s to proceed.`
    );
    return;
  }

  if (lower === 'personal clean' || lower === 'personal delete all') {
    const items = listPersonalItems();
    if (items.length === 0) {
      await replyText(sock, jid, '🔐 Personal Workspace is already empty.');
      return;
    }
    pendingPersonalDelete = { mode: 'all', expiresAt: Date.now() + 60000 };
    await replyText(
      sock,
      jid,
      `⚠️ Safe Clean ALL (${items.length} item(s) in Personal Workspace)\n\nI will upload EVERYTHING to ${PERSONAL_DRIVE_LABEL} FIRST, then clear local PC copies.\nReply *"confirm delete all"* within 60s to proceed.`
    );
    return;
  }

  // 1.23. Antigravity Account & Quota Usage
  if (lower === 'usage' || lower === '/usage' || lower === 'quota' || lower === 'account') {
    const exe = resolveAgyExecutable();
    const runQuick = (args) =>
      new Promise((resolve) => {
        const c = spawn(exe, args, { windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
        let out = '';
        c.stdout.on('data', (d) => { out += d.toString(); });
        c.on('error', () => resolve(''));
        c.on('close', () => resolve(stripAnsi(out)));
      });
    const [who, quota] = await Promise.all([runQuick(['login', '--status']), runQuick(['usage'])]);
    await replyText(
      sock,
      jid,
      `📊 *Antigravity Account & Quota:*\n${who || '(unknown account)'}\n\n${quota || '(usage unavailable)'}`
    );
    return;
  }

  // 1.24. Switch Antigravity CLI Account directly from Phone (official --no-browser OAuth)
  if (
    lower === 'switch account' ||
    lower === '/switch' ||
    lower === 'change account' ||
    lower === 'login account'
  ) {
    if (pendingAccountLogin) {
      try { pendingAccountLogin.child.kill(); } catch {}
      clearTimeout(pendingAccountLogin.timer);
      pendingAccountLogin = null;
    }

    const exe = resolveAgyExecutable();
    await replyText(sock, jid, '🔐 Starting official phone sign-in flow (`agy login --no-browser`)...');

    // 1. Logout current CLI session cleanly
    await new Promise((resolve) => {
      const lo = spawn(exe, ['logout'], { windowsHide: true, stdio: 'ignore' });
      lo.on('error', resolve);
      lo.on('close', resolve);
    });

    // 2. Launch interactive --no-browser login
    const child = spawn(exe, ['login', '--no-browser'], {
      windowsHide: true,
      stdio: ['pipe', 'pipe', 'pipe'],
    });

    let buffer = '';
    let urlSent = false;

    const timer = setTimeout(() => {
      if (pendingAccountLogin?.child === child) {
        pendingAccountLogin = null;
        try { child.kill(); } catch {}
        replyText(sock, jid, '⏱️ Account sign-in timed out (5 min). Send "switch account" to try again.').catch(() => {});
      }
    }, 300000);

    pendingAccountLogin = { child, timer };

    const handleOutput = (chunk) => {
      buffer += stripAnsi(chunk.toString());
      if (!urlSent) {
        const urlMatch = buffer.match(/https:\/\/[^\s"'<>]+/i);
        if (urlMatch) {
          urlSent = true;
          replyText(
            sock,
            jid,
            `🔐 *Sign in on your phone:*\n\n1️⃣ Tap this link & choose your Google account:\n${urlMatch[0]}\n\n2️⃣ Copy the authorization code (or redirect URL) shown after login and reply with it right here!\n_(Send "cancel login" to abort.)_`
          ).catch(() => {});
        }
      }
    };

    child.stdout.on('data', handleOutput);
    child.stderr.on('data', handleOutput);

    child.on('error', async (err) => {
      clearTimeout(timer);
      if (pendingAccountLogin?.child === child) pendingAccountLogin = null;
      await replyText(sock, jid, `❌ Could not launch agy login: ${err.message}`);
    });

    child.on('close', async (code) => {
      clearTimeout(timer);
      if (pendingAccountLogin?.child === child) pendingAccountLogin = null;
      if (code === 0) {
        const who = await new Promise((resolve) => {
          const c = spawn(exe, ['login', '--status'], { windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
          let out = '';
          c.stdout.on('data', (d) => { out += d.toString(); });
          c.on('error', () => resolve(''));
          c.on('close', () => resolve(stripAnsi(out)));
        });
        agyWorker.resetWarm?.();
        await detectAccountModels();
        await replyText(
          sock,
          jid,
          `✅ *Account switched successfully!*\n${who || 'Signed in with new account.'}\n🧠 Auto-selected model: *${detectedModelsCache.primaryModel}* (heavy: ${detectedModelsCache.deepModel})\n\nWarm session refreshed — ready to roll! ⚡`
        );
      } else {
        const errTail = buffer.slice(-300).trim();
        await replyText(
          sock,
          jid,
          `❌ Account sign-in did not complete (code ${code}).${errTail ? `\n\n${errTail}` : ''}`
        );
      }
    });
    return;
  }

  // 2. Status
  if (lower === 'status' || lower === '/status') {
    const st = agyWorker.getStatus();
    const engineLine = `\n• Engine: ${st.warmReady ? 'Warm ⚡' : st.warmBooting ? 'Warming up...' : 'Standby'} (${st.model})`;
    if (activeTask) {
      const sec = Math.round((Date.now() - activeTask.startedAt) / 1000);
      await replyText(
        sock,
        jid,
        `Running task (${sec}s elapsed):\n"${activeTask.prompt}"${engineLine}`
      );
    } else {
      await replyText(sock, jid, `Idle and ready for your next command.${engineLine}`);
    }
    return;
  }

  // 3. Cancel active task
  if (lower === 'cancel' || lower === '/cancel') {
    if (activeTask) {
      const taskToCancel = activeTask;
      activeTask = null;
      taskToCancel.cancel();
    } else {
      await replyText(sock, jid, 'No task is currently running.');
    }
    return;
  }

  // 4. List videos
  if (
    lower === 'videos' ||
    lower === '/videos' ||
    lower === 'list' ||
    lower === 'list videos'
  ) {
    const { videos, error } = getVideoList();
    if (error) {
      await replyText(sock, jid, error);
      return;
    }
    if (videos.length === 0) {
      await replyText(sock, jid, `No video files found in:\n${VIDEO_FOLDER}`);
      return;
    }

    const shown = videos.slice(0, 25);
    const lines = shown.map(
      (v, i) => `${i + 1}. ${v.name} (${v.sizeMB.toFixed(1)} MB)`
    );
    const extra =
      videos.length > shown.length
        ? `\n...and ${videos.length - shown.length} more.`
        : '';

    await replyText(
      sock,
      jid,
      `Videos in your folder (newest first):\n\n${lines.join('\n')}${extra}\n\nReply "video 1" or "latest" to receive one.`
    );
    return;
  }

  // 5. Send latest video
  if (lower === 'latest' || lower === '/latest' || lower === 'latest video') {
    const { videos, error } = getVideoList();
    if (error) {
      await replyText(sock, jid, error);
      return;
    }
    if (videos.length === 0) {
      await replyText(sock, jid, `No video files found in:\n${VIDEO_FOLDER}`);
      return;
    }
    await sendVideoFile(sock, jid, videos[0]);
    return;
  }

  // 6. Send specific video by number or name
  const videoMatch = text.match(/^\/?(?:video|send)\s+(.+)$/i);
  if (videoMatch) {
    const query = videoMatch[1].trim();
    const { videos, error } = getVideoList();
    if (error) {
      await replyText(sock, jid, error);
      return;
    }
    if (videos.length === 0) {
      await replyText(sock, jid, `No video files found in:\n${VIDEO_FOLDER}`);
      return;
    }

    let chosen = null;
    if (/^\d+$/.test(query)) {
      const idx = parseInt(query, 10) - 1;
      if (idx >= 0 && idx < videos.length) {
        chosen = videos[idx];
      } else {
        await replyText(
          sock,
          jid,
          `Invalid video number "${query}". Send "videos" to see numbers 1 to ${videos.length}.`
        );
        return;
      }
    } else {
      const qLower = query.toLowerCase();
      chosen = videos.find((v) => v.name.toLowerCase().includes(qLower));
      if (!chosen) {
        await replyText(
          sock,
          jid,
          `No video matching "${query}" found. Send "videos" to see available files.`
        );
        return;
      }
    }

    await sendVideoFile(sock, jid, chosen);
    return;
  }

  // 7. Explicit task prefix (optional now)
  const taskMatch = text.match(/^\/?(?:task|agy)\s+([\s\S]+)$/i);
  if (taskMatch) {
    const prompt = taskMatch[1].trim();
    await runAntigravityTask(sock, jid, prompt, { userMsgKey });
    return;
  }

  // 8. Any natural-language message goes to pinned chat (if locked) or straight to Antigravity!
  const aiInput =
    quotedText && !shortcut.usedShortcut
      ? `[User is replying to this earlier WhatsApp message: "${quotedText.slice(0, 600)}"]\n\nUser's reply: ${text}`
      : text;

  if (liveSettings.pinnedChat) {
    await dispatchToTargetChat(liveSettings.pinnedChat, aiInput);
    return;
  }
  await runAntigravityTask(sock, jid, aiInput, { userMsgKey });
}

function matchesBotGroupName(subject) {
  const s = (subject || '').trim().toLowerCase();
  const target = BOT_GROUP_NAME.toLowerCase();
  if (!s || !target) return false;
  if (s === target) return true;
  // Also tolerate common "antigravity" / "antigraivy" spelling variants
  const norm = (str) => str.replace(/antigraivy|antigravity/g, 'antigravity').replace(/\s+/g, ' ').trim();
  return norm(s) === norm(target);
}

async function resolveBotGroupJid(sock) {
  if (!BOT_GROUP_NAME) return '';
  try {
    const groups = await sock.groupFetchAllParticipating();
    for (const [jid, meta] of Object.entries(groups || {})) {
      if (matchesBotGroupName(meta.subject)) {
        botGroupJid = jid;
        console.log(`[Group] Matched "${meta.subject}" (${jid})`);
        return jid;
      }
    }
  } catch (err) {
    console.error('[Group] Failed to fetch groups:', err.message);
  }
  return botGroupJid;
}

async function isAllowedBotChat(remoteJid, sock) {
  if (!remoteJid) return false;

  if (BOT_GROUP_NAME) {
    if (!remoteJid.endsWith('@g.us')) return false;
    if (botGroupJid && remoteJid === botGroupJid) return true;
    // Try resolving lazily in case group was created after startup
    try {
      const meta = await sock.groupMetadata(remoteJid);
      if (matchesBotGroupName(meta?.subject)) {
        botGroupJid = remoteJid;
        console.log(`[Group] Linked to "${meta.subject}" (${botGroupJid})`);
        return true;
      }
    } catch {}
    return false;
  }

  return isSelfChat(remoteJid, sock);
}

function getDefaultSelfJid() {
  if (BOT_GROUP_NAME && botGroupJid) return botGroupJid;
  if (lastSelfJid) return lastSelfJid;
  if (activeSock?.user?.id) return stripDeviceFromJid(activeSock.user.id);
  if (MY_NUMBER) return `${MY_NUMBER}@s.whatsapp.net`;
  return '';
}

function startLocalBridge() {
  if (bridgeStarted) return;
  bridgeStarted = true;

  const server = http.createServer(async (req, res) => {
    const sendJson = (status, body) => {
      res.writeHead(status, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(body));
    };

    if (req.method === 'GET' && req.url === '/health') {
      return sendJson(200, {
        ok: true,
        connected: Boolean(activeSock),
        pendingApproval: Boolean(pendingApproval),
      });
    }

    if (req.method === 'POST' && req.url === '/send') {
      let raw = '';
      req.on('data', (chunk) => {
        raw += chunk.toString();
      });
      req.on('end', async () => {
        try {
          if (!activeSock) {
            return sendJson(503, { ok: false, error: 'WhatsApp bot is not connected yet.' });
          }
          const payload = raw ? JSON.parse(raw) : {};
          const jid = getDefaultSelfJid();
          if (!jid) {
            return sendJson(500, { ok: false, error: 'Could not determine self WhatsApp JID.' });
          }

          const text = typeof payload.text === 'string' ? payload.text.trim() : '';
          const files = [];
          if (typeof payload.file === 'string' && payload.file.trim()) {
            files.push(payload.file.trim());
          }
          if (Array.isArray(payload.files)) {
            for (const f of payload.files) {
              if (typeof f === 'string' && f.trim()) files.push(f.trim());
            }
          }

          if (!text && files.length === 0) {
            return sendJson(400, { ok: false, error: 'Provide at least "text" or "file"/"files".' });
          }

          if (text) {
            await replyText(activeSock, jid, text);
          }
          for (const filePath of files) {
            await sendAnyFile(activeSock, jid, filePath);
          }

          if (!payload.waitReply) {
            return sendJson(200, { ok: true, sent: true });
          }

          // Cancel any previous waiting approval so only one is active
          if (pendingApproval) {
            clearTimeout(pendingApproval.timer);
            pendingApproval.resolve({ ok: false, error: 'Replaced by a newer approval request.' });
            pendingApproval = null;
          }

          const waitTimeoutMs = Number(payload.timeoutMs || 1800000); // default 30 min
          const replyResult = await new Promise((resolve) => {
            const timer = setTimeout(() => {
              pendingApproval = null;
              resolve({ ok: false, timedOut: true, error: 'Timed out waiting for WhatsApp reply.' });
            }, waitTimeoutMs);
            pendingApproval = { resolve, timer };
          });

          return sendJson(200, replyResult);
        } catch (err) {
          return sendJson(500, { ok: false, error: err.message });
        }
      });
      return;
    }

    sendJson(404, { ok: false, error: 'Not found' });
  });

  server.listen(BRIDGE_PORT, '127.0.0.1', () => {
    console.log(`Local Bridge    : http://127.0.0.1:${BRIDGE_PORT}`);
  });

  server.on('error', (err) => {
    console.error('[Bridge] Could not start local HTTP bridge:', err.message);
  });
}

function startBackgroundServices() {
  if (servicesStarted) return;
  servicesStarted = true;

  ensurePersonalWorkspace();
  detectAccountModels().catch(() => {});

  folderWatcher = createFolderWatcher({
    defaultFolder: VIDEO_FOLDER,
    onNewVideo: async (video) => {
      if (!activeSock) return;
      const jid = getDefaultSelfJid();
      if (!jid) return;
      console.log(`[Watcher] New rendered video detected: ${video.name}`);
      await replyText(activeSock, jid, `🎉 New video ready!\n"${video.name}" (${video.sizeMB.toFixed(1)} MB)`);
      await sendVideoFile(activeSock, jid, video);
    },
  });
  folderWatcher.start();

  reminderManager = createReminderManager({
    onReminderFire: async (item) => {
      if (!activeSock) return;
      const jid = getDefaultSelfJid();
      if (!jid) return;
      await replyText(activeSock, jid, `⏰ Reminder:\n${item.message}`);
    },
    onDailySummary: async () => {
      if (!activeSock) return;
      const jid = getDefaultSelfJid();
      if (!jid) return;
      const { videos } = getVideoList();
      const startOfDay = new Date();
      startOfDay.setHours(0, 0, 0, 0);
      const todayVideos = (videos || []).filter((v) => v.mtimeMs >= startOfDay.getTime());
      const lines = todayVideos.slice(0, 10).map((v, i) => `${i + 1}. ${v.name} (${v.sizeMB.toFixed(1)} MB)`);
      await replyText(
        activeSock,
        jid,
        `📊 Daily Summary (${new Date().toLocaleDateString()}):\n• Videos added today: ${todayVideos.length}\n${lines.length ? '\n' + lines.join('\n') : ''}`
      );
    },
  });
  reminderManager.start();

  scheduledMsgManager = createScheduledMessageManager({
    onSendScheduled: async (item) => {
      if (!activeSock) return;
      const sent = await activeSock.sendMessage(item.jid, { text: item.message });
      if (sent?.key?.id) sentMessageIds.add(sent.key.id);
      const selfJid = getDefaultSelfJid();
      if (selfJid) {
        await replyText(
          activeSock,
          selfJid,
          `✅ Scheduled message sent to *${item.toName}* (${item.toNumber}):\n"${item.message}"`
        );
      }
    },
  });
  scheduledMsgManager.start();

  // Check for low disk space every 6 hours (< 15 GB free on C: or D:)
  setInterval(async () => {
    if (!activeSock) return;
    const warnings = await checkLowDiskSpace(15);
    if (warnings.length > 0) {
      const selfJid = getDefaultSelfJid();
      if (selfJid) {
        await replyText(
          activeSock,
          selfJid,
          `⚠️ Low Disk Space Alert:\n${warnings.map((w) => `• ${w}`).join('\n')}\n\nSend "clean temp" to free temporary files.`
        );
      }
    }
  }, 6 * 60 * 60 * 1000);
}

// --- Main Bot Connection ---
async function startBot() {
  if (!fs.existsSync(path.join(AUTH_FOLDER, 'creds.json'))) {
    console.error('\n❌ You are not logged in to WhatsApp yet!');
    console.error('Please run this command first:\n  node login.js\n');
    process.exit(1);
  }

  startLocalBridge();
  startBackgroundServices();
  agyWorker.warmUp();

  const { state, saveCreds } = await useMultiFileAuthState(AUTH_FOLDER);
  const { version } = await fetchLatestBaileysVersion();

  const sock = makeWASocket({
    version,
    auth: state,
    logger: pino({ level: 'silent' }),
    browser: Browsers.ubuntu('Chrome'),
    printQRInTerminal: false,
  });

  sock.ev.on('creds.update', saveCreds);

  sock.ev.on('connection.update', async (update) => {
    const { connection, lastDisconnect } = update;

    if (connection === 'open') {
      activeSock = sock;
      if (BOT_GROUP_NAME) {
        await resolveBotGroupJid(sock);
      }
      console.log('\n========================================');
      console.log('   ✅ WhatsApp Bot is ONLINE!');
      console.log('========================================');
      console.log(`WhatsApp Number : ${MY_NUMBER}`);
      if (BOT_GROUP_NAME) {
        console.log(`Dedicated Group : ${BOT_GROUP_NAME} (${botGroupJid || 'waiting for first message in group'})`);
      } else {
        console.log('Chat Mode       : Message Yourself (Self-Chat)');
      }
      console.log(`Video Folder    : ${VIDEO_FOLDER}`);
      console.log(`Task Directory  : ${TASK_WORKDIR}`);
      console.log(`Local Bridge    : http://127.0.0.1:${BRIDGE_PORT}`);
      console.log(`\nSend "help" in ${BOT_GROUP_NAME ? `your "${BOT_GROUP_NAME}" group` : 'your self-chat'} to test it!\n`);
    }

    if (connection === 'close') {
      activeSock = null;
      const statusCode = lastDisconnect?.error?.output?.statusCode;
      if (statusCode === DisconnectReason.loggedOut) {
        console.error('\n❌ Logged out of WhatsApp. Delete auth_info and run: node login.js');
        process.exit(1);
      } else {
        console.log(`Connection closed (code ${statusCode || 'unknown'}). Reconnecting in 3s...`);
        setTimeout(startBot, 3000);
      }
    }
  });

  sock.ev.on('messages.upsert', async ({ messages, type }) => {
    if (type !== 'notify') return;

    for (const msg of messages) {
      try {
        if (!msg.message) continue;
        if (msg.message.protocolMessage || msg.message.reactionMessage) continue;

        const msgId = msg.key.id;
        const remoteJid = msg.key.remoteJid;

        // Only respond to messages sent by you in your dedicated Antigravity group (or self-chat if BOT_GROUP_NAME is empty)
        if (!msg.key.fromMe) continue;
        if (!(await isAllowedBotChat(remoteJid, sock))) continue;

        lastSelfJid = remoteJid;

        // Ignore messages sent by this bot (prevent infinite loops)
        if (msgId && sentMessageIds.has(msgId)) continue;

        // Ignore old messages from before the bot started
        const ts = Number(msg.messageTimestamp || 0);
        if (ts && ts < botStartEpochSec - 5) continue;

        // Handle incoming Voice Notes & Media (Photos / Videos / PDFs) from phone!
        const m = msg.message;
        const hasAudio = Boolean(m.audioMessage);
        const hasMedia = Boolean(m.imageMessage || m.videoMessage || m.documentMessage);

        let text = extractMessageText(msg);
        if (text.startsWith(BOT_PREFIX)) continue;

        if (hasAudio) {
          console.log('[Self-Chat] Received voice note, transcribing...');
          await replyText(sock, remoteJid, '🎤 Transcribing your voice note...');
          try {
            const dl = await downloadIncomingMedia(msg, sock);
            const transcript = await transcribeAudio(dl.savedPath);
            if (!transcript) {
              await replyText(sock, remoteJid, 'Could not hear clear speech in the voice note.');
              continue;
            }
            console.log(`[Voice] Transcript: ${transcript}`);
            await replyText(sock, remoteJid, `🎤 Heard: "${transcript}"`);
            text = transcript;
          } catch (err) {
            await replyText(sock, remoteJid, `Voice note transcription failed: ${err.message}`);
            continue;
          }
        } else if (hasMedia) {
          console.log('[Self-Chat] Received media file from phone, saving to inbox...');
          try {
            const dl = await downloadIncomingMedia(msg, sock);
            if (dl.caption) {
              const mediaPrompt = `The user sent a ${dl.kind} file from their phone, saved on PC at: ${dl.savedPath}\nUser instruction/caption: ${dl.caption}`;
              await runAntigravityTask(sock, remoteJid, mediaPrompt, { userMsgKey: msg.key });
            } else {
              saveChatTurn(
                `[User sent a ${dl.kind} file from phone, saved on PC at: ${dl.savedPath}]`,
                `Saved your ${dl.kind} to PC inbox at ${dl.savedPath}. Ready for your instructions.`
              );
              await replyText(
                sock,
                remoteJid,
                `📥 Saved your ${dl.kind} to PC inbox:\n${dl.savedPath}\n\nTell me what you want me to do with it!`
              );
            }
          } catch (err) {
            await replyText(sock, remoteJid, `Failed to download media: ${err.message}`);
          }
          continue;
        }

        if (!text) continue;

        // If an interactive "switch account" login is waiting for the OAuth code, feed it to agy stdin!
        if (pendingAccountLogin && !/^(?:#note\b|note:)/i.test(text)) {
          if (text.trim().toLowerCase() === 'cancel login') {
            try { pendingAccountLogin.child.kill(); } catch {}
            clearTimeout(pendingAccountLogin.timer);
            pendingAccountLogin = null;
            await replyText(sock, remoteJid, '🛑 Cancelled account sign-in.');
            continue;
          }
          console.log('[Auth] Received OAuth authorization code from WhatsApp, submitting to agy...');
          try {
            pendingAccountLogin.child.stdin.write(`${text.trim()}\n`);
            await replyText(sock, remoteJid, '🔑 Code received! Completing sign-in...');
          } catch (err) {
            await replyText(sock, remoteJid, `Failed to submit code: ${err.message}`);
          }
          continue;
        }

        // If another Antigravity session is waiting for WhatsApp approval/reply, route it there!
        if (pendingApproval && !/^(?:#note\b|note:)/i.test(text)) {
          console.log(`[Approval] Received WhatsApp reply: ${text}`);
          const { resolve, timer } = pendingApproval;
          pendingApproval = null;
          clearTimeout(timer);
          await replyText(sock, remoteJid, '✅ Reply received! Forwarding to your Antigravity session...');
          resolve({ ok: true, reply: text });
          continue;
        }

        const quotedText = extractQuotedText(msg);
        console.log(`[Self-Chat] Received${quotedText ? ' (reply)' : ''}: ${text}`);
        await handleCommand(sock, remoteJid, text, msg.key, quotedText);
      } catch (err) {
        console.error('[Error] Handling message:', err);
      }
    }
  });
}

startBot().catch((err) => {
  console.error('Bot crashed on startup:', err);
  process.exit(1);
});
