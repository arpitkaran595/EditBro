import fs from 'fs';
import path from 'path';

const CONTACTS_FILE = path.resolve('./contacts.json');
const SCHEDULED_FILE = path.resolve('./scheduled_messages.json');

export function loadContacts() {
  try {
    if (fs.existsSync(CONTACTS_FILE)) {
      const parsed = JSON.parse(fs.readFileSync(CONTACTS_FILE, 'utf8'));
      if (parsed && typeof parsed === 'object') return parsed;
    }
  } catch {}
  return {};
}

export function saveContacts(map) {
  fs.writeFileSync(CONTACTS_FILE, JSON.stringify(map, null, 2), 'utf8');
}

export function addContact(name, rawNumber) {
  const key = name.toLowerCase().trim();
  const digits = rawNumber.replace(/\D/g, '');
  if (digits.length < 10) {
    return { ok: false, error: 'Please provide a valid phone number with country code (e.g. 919876543210).' };
  }
  const map = loadContacts();
  map[key] = digits;
  saveContacts(map);
  return { ok: true, key, number: digits };
}

export function resolveRecipient(target) {
  const clean = target.trim();
  const map = loadContacts();
  const key = clean.toLowerCase();
  if (map[key]) {
    return { name: clean, number: map[key], jid: `${map[key]}@s.whatsapp.net` };
  }
  const digits = clean.replace(/\D/g, '');
  if (digits.length >= 10) {
    return { name: digits, number: digits, jid: `${digits}@s.whatsapp.net` };
  }
  return { error: `Unknown contact "${clean}". Save it first with:\ncontact add ${key} 91XXXXXXXXXX` };
}

function loadScheduled() {
  try {
    if (fs.existsSync(SCHEDULED_FILE)) {
      const parsed = JSON.parse(fs.readFileSync(SCHEDULED_FILE, 'utf8'));
      if (Array.isArray(parsed)) return parsed;
    }
  } catch {}
  return [];
}

function saveScheduled(list) {
  fs.writeFileSync(SCHEDULED_FILE, JSON.stringify(list, null, 2), 'utf8');
}

export function parseScheduleTime(dateOrTimeStr) {
  const s = dateOrTimeStr.trim();
  // Format 1: YYYY-MM-DD HH:MM
  const dtMatch = s.match(/^(\d{4})-(\d{2})-(\d{2})\s+(\d{1,2}):(\d{2})$/);
  if (dtMatch) {
    const [, y, mo, d, h, mi] = dtMatch.map(Number);
    const dt = new Date(y, mo - 1, d, h, mi, 0, 0);
    if (isNaN(dt.getTime())) return { error: 'Invalid date/time.' };
    return { timestamp: dt.getTime() };
  }
  // Format 2: HH:MM (today, or tomorrow if already passed)
  const tMatch = s.match(/^(\d{1,2}):(\d{2})$/);
  if (tMatch) {
    const [, h, mi] = tMatch.map(Number);
    const now = new Date();
    const dt = new Date(now);
    dt.setHours(h, mi, 0, 0);
    if (dt.getTime() <= now.getTime()) {
      dt.setDate(dt.getDate() + 1);
    }
    return { timestamp: dt.getTime() };
  }
  return { error: 'Use time as "HH:MM" or "YYYY-MM-DD HH:MM" (24-hour format).' };
}

export function createScheduledMessageManager({ onSendScheduled }) {
  let list = loadScheduled();
  let intervalId = null;

  function scheduleMessage({ toName, toNumber, jid, sendAt, message }) {
    const item = {
      id: String(Date.now()),
      toName,
      toNumber,
      jid,
      sendAt,
      message,
    };
    list.push(item);
    saveScheduled(list);
    return item;
  }

  function getScheduledList() {
    return list.slice().sort((a, b) => a.sendAt - b.sendAt);
  }

  function removeByIndex(oneBasedIndex) {
    const sorted = getScheduledList();
    const idx = oneBasedIndex - 1;
    if (idx < 0 || idx >= sorted.length) return { ok: false, error: 'Invalid index.' };
    const target = sorted[idx];
    list = list.filter((x) => x.id !== target.id);
    saveScheduled(list);
    return { ok: true, removed: target };
  }

  async function tick() {
    const now = Date.now();
    const due = list.filter((x) => x.sendAt <= now);
    if (due.length === 0) return;

    list = list.filter((x) => x.sendAt > now);
    saveScheduled(list);

    for (const item of due) {
      try {
        await onSendScheduled(item);
      } catch (err) {
        console.error('[ScheduledMsg] Send error:', err.message);
      }
    }
  }

  function start() {
    if (!intervalId) {
      intervalId = setInterval(tick, 15000);
    }
  }

  return { start, scheduleMessage, getScheduledList, removeByIndex };
}
