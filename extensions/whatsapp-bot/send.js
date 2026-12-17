import 'dotenv/config';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const FILTERS_PATH = path.join(__dirname, 'send_filters.json');
const BRIDGE_PORT = Number(process.env.BRIDGE_PORT || 3847);
const BASE_URL = `http://127.0.0.1:${BRIDGE_PORT}`;

function loadBlockedPatterns() {
  try {
    if (!fs.existsSync(FILTERS_PATH)) return [];
    const parsed = JSON.parse(fs.readFileSync(FILTERS_PATH, 'utf8'));
    return Array.isArray(parsed?.requireExplicitAsk)
      ? parsed.requireExplicitAsk.map((p) => String(p).toLowerCase()).filter(Boolean)
      : [];
  } catch {
    return [];
  }
}

function findBlockedMatch(opts, patterns) {
  if (!patterns.length) return null;
  const targets = [opts.text || '', ...(opts.files || [])].map((s) => String(s).toLowerCase());
  for (const pattern of patterns) {
    if (targets.some((t) => t.includes(pattern))) {
      return pattern;
    }
  }
  return null;
}

function parseArgs(argv) {
  const args = {
    text: '',
    files: [],
    waitReply: false,
    timeoutMs: 1800000,
    health: false,
    explicit: false,
  };
  for (let i = 0; i < argv.length; i++) {
    const token = argv[i];
    if (token === '--health') {
      args.health = true;
    } else if (token === '--explicit' || token === '--force') {
      args.explicit = true;
    } else if (token === '--text' || token === '-t') {
      args.text = argv[++i] || '';
    } else if (token === '--file' || token === '-f') {
      const f = argv[++i];
      if (f) args.files.push(path.resolve(f));
    } else if (token === '--wait-reply' || token === '-w') {
      args.waitReply = true;
    } else if (token === '--timeout-min') {
      const mins = Number(argv[++i] || 30);
      args.timeoutMs = Math.max(1, mins) * 60 * 1000;
    }
  }
  return args;
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));

  if (opts.health) {
    const res = await fetch(`${BASE_URL}/health`);
    const data = await res.json();
    console.log(JSON.stringify(data));
    process.exit(data.ok ? 0 : 1);
  }

  if (!opts.text && opts.files.length === 0) {
    console.error(
      'Usage:\n  node send.js --text "Message" [--file "C:\\path\\file.mp4"] [--wait-reply] [--timeout-min 30] [--explicit]'
    );
    process.exit(1);
  }

  if (!opts.explicit) {
    const matched = findBlockedMatch(opts, loadBlockedPatterns());
    if (matched) {
      console.error(
        `Blocked by user preference (${FILTERS_PATH}): "${matched}" messages/videos must NOT be auto-sent to WhatsApp unless the user explicitly asks in their latest message. Only pass --explicit if the user specifically asked to send this to WhatsApp.`
      );
      process.exit(2);
    }
  }

  const res = await fetch(`${BASE_URL}/send`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      text: opts.text,
      files: opts.files,
      waitReply: opts.waitReply,
      timeoutMs: opts.timeoutMs,
    }),
  });

  const data = await res.json();
  if (!res.ok || !data.ok) {
    console.error('WhatsApp send failed:', data.error || res.statusText);
    process.exit(1);
  }

  if (opts.waitReply) {
    console.log(data.reply || '');
  } else {
    console.log('Sent to WhatsApp successfully.');
  }
}

main().catch((err) => {
  console.error('Could not reach local WhatsApp bot bridge. Is bot.js running?', err.message);
  process.exit(1);
});
