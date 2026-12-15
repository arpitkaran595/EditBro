import fs from 'fs';
import path from 'path';

const REMINDERS_FILE = path.resolve('./reminders.json');

function loadData() {
  try {
    if (fs.existsSync(REMINDERS_FILE)) {
      const parsed = JSON.parse(fs.readFileSync(REMINDERS_FILE, 'utf8'));
      return {
        reminders: Array.isArray(parsed.reminders) ? parsed.reminders : [],
        dailySummary: parsed.dailySummary || { enabled: false, time: '21:00', lastSentDate: '' },
      };
    }
  } catch {}
  return {
    reminders: [],
    dailySummary: { enabled: false, time: '21:00', lastSentDate: '' },
  };
}

function saveData(data) {
  try {
    fs.writeFileSync(REMINDERS_FILE, JSON.stringify(data, null, 2), 'utf8');
  } catch (err) {
    console.error('[Reminders] Failed to save:', err.message);
  }
}

export function createReminderManager({ onReminderFire, onDailySummary }) {
  let data = loadData();
  let intervalId = null;

  function addReminderIn(delayMs, message) {
    const fireAt = Date.now() + delayMs;
    const item = { id: String(Date.now()), fireAt, message };
    data.reminders.push(item);
    saveData(data);
    return item;
  }

  function addReminderAt(hhmm, message) {
    const [h, m] = hhmm.split(':').map(Number);
    const now = new Date();
    const target = new Date(now);
    target.setHours(h, m, 0, 0);
    if (target.getTime() <= now.getTime()) {
      target.setDate(target.getDate() + 1);
    }
    const item = { id: String(Date.now()), fireAt: target.getTime(), message };
    data.reminders.push(item);
    saveData(data);
    return item;
  }

  function listReminders() {
    return data.reminders
      .slice()
      .sort((a, b) => a.fireAt - b.fireAt);
  }

  function setDailySummary(enabled, timeStr) {
    data.dailySummary.enabled = Boolean(enabled);
    if (timeStr) data.dailySummary.time = timeStr;
    saveData(data);
    return data.dailySummary;
  }

  async function tick() {
    const now = Date.now();
    const due = data.reminders.filter((r) => r.fireAt <= now);
    if (due.length > 0) {
      data.reminders = data.reminders.filter((r) => r.fireAt > now);
      saveData(data);
      for (const item of due) {
        try {
          await onReminderFire(item);
        } catch (err) {
          console.error('[Reminders] Fire error:', err.message);
        }
      }
    }

    if (data.dailySummary.enabled && data.dailySummary.time) {
      const d = new Date();
      const todayKey = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
      const curHHMM = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
      if (curHHMM === data.dailySummary.time && data.dailySummary.lastSentDate !== todayKey) {
        data.dailySummary.lastSentDate = todayKey;
        saveData(data);
        try {
          await onDailySummary();
        } catch (err) {
          console.error('[Reminders] Daily summary error:', err.message);
        }
      }
    }
  }

  function start() {
    if (!intervalId) {
      intervalId = setInterval(tick, 15000);
    }
  }

  return { start, addReminderIn, addReminderAt, listReminders, setDailySummary, getDailySummary: () => data.dailySummary };
}
