import fs from 'fs';
import path from 'path';

const SETTINGS_FILE = path.resolve('./bot_settings.json');

export const ANIMATION_STYLES = {
  pacman: [
    'ᗧ · · · · · 🍒',
    '  ᗧ · · · · 🍒',
    '    ᗧ · · · 🍒',
    '      ᗧ · · 🍒',
    '        ᗧ · 🍒',
    '          ᗧ 🍒',
    '          😋 ✨',
  ],
  wave: [
    '▁▂▃▅▇▅▃▂',
    '▂▃▅▇▅▃▂▁',
    '▃▅▇▅▃▂▁▂',
    '▅▇▅▃▂▁▂▃',
    '▇▅▃▂▁▂▃▅',
    '▅▃▂▁▂▃▅▇',
  ],
  rocket: [
    '🌍🚀······🪐',
    '🌍·🚀·····🪐',
    '🌍··🚀····🪐',
    '🌍···🚀···🪐',
    '🌍····🚀··🪐',
    '🌍·····🚀·🪐',
    '🌍······🚀🪐',
  ],
  cinema: [
    '🎬 Action!',
    '🎞️ Cutting scenes...',
    '🎨 Color grading...',
    '✨ Final polish...',
  ],
  minimal: [
    '⚡ Thinking.',
    '⚡ Thinking..',
    '⚡ Thinking...',
  ],
};

export function loadLiveSettings(defaults) {
  try {
    if (fs.existsSync(SETTINGS_FILE)) {
      const parsed = JSON.parse(fs.readFileSync(SETTINGS_FILE, 'utf8'));
      return { ...defaults, ...parsed };
    }
  } catch {}
  return { ...defaults };
}

export function saveLiveSettings(settings) {
  try {
    fs.writeFileSync(SETTINGS_FILE, JSON.stringify(settings, null, 2), 'utf8');
  } catch (err) {
    console.error('[Settings] Save error:', err.message);
  }
}
