/**
 * EditBro Parametric Motion Components Engine (v3.1)
 * Deterministic window.seek(t) motion presets built from 12 high-craft creator/SaaS patterns.
 * Zero rAF drift; scales cleanly across 16:9 (1920x1080), 4:5 (1080x1350), 9:16 (1080x1920), 1:1 (1080x1080).
 */
import { clamp, lerp, seg, easeInOut, easeOutExpo, easeOutCubic, spring } from '/__editbro_engines__/motion_core.js';

export const COMPONENT_CATALOG = {
  karaoke_captions: {
    title: 'Karaoke Captions (Bold Reels)',
    defaultAspect: '9:16',
    defaults: { text: 'THIS CHANGED EVERYTHING.', highlightBg: '#FACC15', highlightText: '#0A0B0E', bgImage: '' },
  },
  liquid_glass_follow: {
    title: 'Follow Button (Liquid Glass)',
    defaultAspect: '4:5',
    defaults: { labelIdle: 'Follow', labelActive: 'Following \u2713', accentA: '#38BDF8', accentB: '#F472B6' },
  },
  swiss_title_slam: {
    title: 'Title Slam (Swiss Poster)',
    defaultAspect: '4:5',
    defaults: { words: ['STOP.', 'SCROLLING.', 'NOW.'], gridColor: '#DC2626', paperBg: '#F5F1E8' },
  },
  creator_card_3d: {
    title: 'Creator Card (3D Shine)',
    defaultAspect: '4:5',
    defaults: { handle: '@arpit_ak', metric: '120K', unit: 'followers', badge: 'VERIFIED CREATOR' },
  },
  stats_bento_dark: {
    title: 'Stats Bento (Dark Dashboard)',
    defaultAspect: '4:5',
    defaults: {
      mainLabel: 'Views', mainTarget: 482000, mainSuffix: 'K', mainDivisor: 1000,
      tiles: [
        { label: 'Saves', target: 18400, suffix: 'K', div: 1000 },
        { label: 'Shares', target: 6200, suffix: 'K', div: 1000 },
        { label: 'Follows', target: 4920, suffix: '', div: 1 },
      ],
    },
  },
  glass_music_card: {
    title: 'Now Playing (Glass Music Card)',
    defaultAspect: '4:5',
    defaults: { track: 'Late Night Edit', artist: 'EditBro Studio Bed', bpm: '118 BPM' },
  },
  before_after_slider: {
    title: 'Before / After (Split Slider)',
    defaultAspect: '4:5',
    defaults: {
      beforeTitle: 'RAW DRAFT v1', beforeSub: 'Flat cut · No captions · -24 LUFS',
      afterTitle: 'EDITBRO MASTER', afterSub: 'Behind-subject · 688px Subs · -14.5 LUFS',
    },
  },
  comment_to_dm: {
    title: 'Comment to DM (Instagram Style)',
    defaultAspect: '4:5',
    defaults: {
      user: 'maya.creates', comment: 'SEND IT',
      dmText: "Here's your link \u{1F447}", linkTitle: 'EditBro Free AI Video Studio', linkSub: 'arpitkaran595.github.io/EditBro',
    },
  },
  timeline_editor_ui: {
    title: 'Timeline Edit (Video Editor)',
    defaultAspect: '4:5',
    defaults: { clipA: 'Hook', clipB: 'B-roll', clipC: 'Music' },
  },
  glass_lower_third: {
    title: 'Name Tag (Glass Lower Third)',
    defaultAspect: '16:9',
    defaults: { name: 'Arpit Ak', title: 'AI video systems builder', initials: 'AA' },
  },
  gradient_logo_draw: {
    title: 'Logo Draw (Gradient Line)',
    defaultAspect: '1:1',
    defaults: { letter: 'E', gradStart: '#2563EB', gradEnd: '#8B5CF6', dark: false },
  },
  terminal_build_ui: {
    title: 'Terminal Build (Claude Code)',
    defaultAspect: '4:5',
    defaults: {
      cmd: 'make my intro video',
      step1: 'Writing scene.html',
      step2: 'Rendering 1080p',
      done: 'Done · intro.mp4',
    },
  },
};

const LETTER_PATHS = {
  E: 'M72 24 H32 V50 H64 M32 50 V76 H74',
  R: 'M32 78 V22 H60 C74 22 76 48 58 48 H32 M54 48 L74 78',
  A: 'M24 78 L50 20 L76 78 M35 58 H65',
  S: 'M70 28 C58 18 32 20 32 36 C32 50 70 48 70 64 C70 80 42 82 28 70',
};

let cssInjected = false;
function ensureStyles() {
  if (cssInjected) return;
  cssInjected = true;
  const st = document.createElement('style');
  st.textContent = `
    .eb-comp { position:relative; width:100%; height:100%; overflow:hidden; display:flex; align-items:center; justify-content:center; font-family:'Inter Tight','Poppins',system-ui,sans-serif; user-select:none; }
    .eb-kara-wrap { display:flex; flex-wrap:wrap; justify-content:center; align-items:center; gap:14px 18px; padding:0 6%; text-align:center; z-index:4; }
    .eb-kara-w { display:inline-block; padding:6px 18px; border-radius:14px; font-family:'Poppins',sans-serif; font-weight:800; text-transform:uppercase; color:#FFFFFF; -webkit-text-stroke:3px #0A0B0E; paint-order:stroke fill; text-shadow:0 8px 24px rgba(0,0,0,0.85); }
    .eb-glass { backdrop-filter:blur(22px) saturate(150%); -webkit-backdrop-filter:blur(22px) saturate(150%); background:rgba(255,255,255,0.14); border:1.5px solid rgba(255,255,255,0.34); box-shadow:0 24px 60px rgba(0,0,0,0.32), inset 0 1px 0 rgba(255,255,255,0.45); }
    .eb-swiss-grid { position:absolute; inset:0; background-image:linear-gradient(rgba(220,38,38,0.18) 1.5px,transparent 1.5px),linear-gradient(90deg,rgba(220,38,38,0.18) 1.5px,transparent 1.5px); background-size:64px 64px; }
    .eb-card3d { transform-style:preserve-3d; position:relative; border-radius:26px; overflow:hidden; background:linear-gradient(135deg,#1A1F2E 0%,#0E111A 52%,#1F2638 100%); border:1.5px solid rgba(255,255,255,0.22); box-shadow:0 36px 80px rgba(0,0,0,0.65); }
    .eb-sheen { position:absolute; inset:-40%; background:linear-gradient(115deg,transparent 35%,rgba(255,255,255,0.32) 50%,transparent 65%); pointer-events:none; }
    .eb-bento { width:84%; display:grid; grid-template-columns:repeat(3,1fr); grid-template-rows:1.3fr 1fr; gap:18px; z-index:3; }
    .eb-tile { border-radius:22px; background:#141822; border:1px solid rgba(255,255,255,0.11); padding:24px; display:flex; flex-direction:column; justify-content:space-between; }
    .eb-tile-big { grid-column:1 / -1; position:relative; overflow:hidden; }
    .eb-cursor-ring { position:absolute; width:44px; height:44px; border-radius:50%; background:rgba(255,255,255,0.28); border:2px solid #FFF; box-shadow:0 8px 24px rgba(0,0,0,0.4); pointer-events:none; z-index:20; transform:translate(-50%,-50%); }
  `;
  document.head.appendChild(st);
}

export function mountMotionComponent(type, containerEl, rawProps = {}) {
  ensureStyles();
  const spec = COMPONENT_CATALOG[type] || COMPONENT_CATALOG.swiss_title_slam;
  const p = { ...spec.defaults, ...rawProps };
  containerEl.innerHTML = '';

  const root = document.createElement('div');
  root.className = 'eb-comp';
  root.dataset.ebComp = type;

  if (type === 'karaoke_captions') {
    const words = String(p.text).trim().split(/\s+/);
    root.style.background = p.bgImage
      ? `linear-gradient(180deg,rgba(8,9,13,0.45),rgba(8,9,13,0.75))`
      : 'radial-gradient(circle at 50% 35%, #1E293B 0%, #090A0F 78%)';
    const bgBlur = p.bgImage
      ? `<img src="${p.bgImage}" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;filter:blur(16px) brightness(0.6);transform:scale(1.1);">`
      : `<div style="position:absolute;inset:0;background:radial-gradient(circle at 30% 40%,rgba(56,189,248,0.22),transparent 55%),radial-gradient(circle at 75% 65%,rgba(229,169,59,0.2),transparent 55%);filter:blur(40px);"></div>`;
    const spans = words.map((w, i) => `<span class="eb-kara-w" data-kw="${i}" style="font-size:clamp(42px,7.2vw,84px);">${w}</span>`).join('');
    root.innerHTML = `${bgBlur}<div class="eb-kara-wrap">${spans}</div>`;
  } else if (type === 'liquid_glass_follow') {
    root.style.background = '#0A0D16';
    root.innerHTML = `
      <div data-blob="a" style="position:absolute;width:62%;height:62%;border-radius:50%;background:radial-gradient(circle,${p.accentA},transparent 65%);filter:blur(75px);opacity:0.7;"></div>
      <div data-blob="b" style="position:absolute;width:58%;height:58%;border-radius:50%;background:radial-gradient(circle,${p.accentB},transparent 65%);filter:blur(75px);opacity:0.65;"></div>
      <div data-pill class="eb-glass" style="position:relative;padding:28px 68px;border-radius:999px;font-family:'Poppins',sans-serif;font-weight:700;font-size:clamp(30px,4vw,52px);color:#FFFFFF;letter-spacing:-0.01em;z-index:5;">${p.labelIdle}</div>
      <div data-finger class="eb-cursor-ring" style="left:65%;top:72%;opacity:0;"></div>`;
  } else if (type === 'swiss_title_slam') {
    root.style.background = p.paperBg;
    const wds = Array.isArray(p.words) ? p.words : ['STOP.', 'SCROLLING.', 'NOW.'];
    root.innerHTML = `
      <div class="eb-swiss-grid"></div>
      <div data-stage style="position:relative;display:flex;flex-direction:column;align-items:flex-start;gap:14px;z-index:4;padding:0 10%;">
        ${wds.map((w, i) => `
          <div style="position:relative;display:inline-block;">
            <div data-sw="${i}" style="font-family:'Poppins',sans-serif;font-weight:800;font-size:clamp(48px,7.5vw,98px);line-height:0.95;letter-spacing:-0.04em;color:#111111;opacity:0;">${w}</div>
            ${i === wds.length - 1 ? `<div data-bar style="height:12px;width:0%;background:${p.gridColor};margin-top:8px;"></div>` : ''}
          </div>`).join('')}
      </div>`;
  } else if (type === 'creator_card_3d') {
    root.style.background = 'radial-gradient(circle at 50% 40%, #171B2B 0%, #07080D 80%)';
    root.style.perspective = '1200px';
    root.innerHTML = `
      <div data-card class="eb-card3d" style="width:76%;max-width:680px;aspect-ratio:1.58/1;padding:38px;display:flex;flex-direction:column;justify-content:space-between;">
        <div class="eb-sheen" data-sheen></div>
        <div style="display:flex;justify-content:space-between;align-items:center;position:relative;z-index:3;">
          <span style="font-family:'JetBrains Mono',monospace;font-size:16px;letter-spacing:0.14em;color:#E5A93B;font-weight:700;">${p.badge}</span>
          <span style="width:42px;height:28px;border-radius:6px;background:linear-gradient(135deg,#FDE68A,#D97706);"></span>
        </div>
        <div style="position:relative;z-index:3;">
          <div style="font-family:'Poppins',sans-serif;font-size:clamp(38px,5.2vw,68px);font-weight:700;color:#FFF;">${p.metric} <span style="font-size:0.46em;color:#9BA3B4;font-weight:500;">${p.unit}</span></div>
          <div style="font-family:'JetBrains Mono',monospace;font-size:24px;color:#38BDF8;margin-top:6px;">${p.handle}</div>
        </div>
      </div>`;
  } else if (type === 'stats_bento_dark') {
    root.style.background = '#07080C';
    const tiles = p.tiles || [];
    root.innerHTML = `
      <div class="eb-bento">
        <div data-bt="0" class="eb-tile eb-tile-big">
          <div>
            <div style="font-size:18px;color:#9BA3B4;font-weight:600;text-transform:uppercase;letter-spacing:0.08em;">${p.mainLabel}</div>
            <div data-num="0" style="font-family:'Poppins',sans-serif;font-size:clamp(40px,5.5vw,72px);font-weight:700;color:#F5EFE6;margin-top:4px;">0</div>
          </div>
          <svg viewBox="0 0 500 100" style="width:100%;height:96px;overflow:visible;">
            <path data-line d="M 10 82 Q 95 72, 160 55 T 310 38 T 490 12" fill="none" stroke="#38BDF8" stroke-width="5" stroke-linecap="round" pathLength="100" stroke-dasharray="100" stroke-dashoffset="100"/>
          </svg>
        </div>
        ${tiles.map((t, i) => `
          <div data-bt="${i + 1}" class="eb-tile">
            <div style="font-size:16px;color:#9BA3B4;font-weight:600;">${t.label}</div>
            <div data-num="${i + 1}" style="font-family:'Poppins',sans-serif;font-size:clamp(26px,3.6vw,44px);font-weight:700;color:#E5A93B;margin-top:12px;">0</div>
          </div>`).join('')}
      </div>`;
  } else if (type === 'glass_music_card') {
    root.style.background = '#0E0A16';
    root.innerHTML = `
      <div style="position:absolute;inset:-20%;background:radial-gradient(circle at 30% 30%,#EC4899,transparent 50%),radial-gradient(circle at 70% 70%,#6366F1,transparent 50%);filter:blur(70px);opacity:0.65;"></div>
      <div data-mcard class="eb-glass" style="width:76%;max-width:640px;padding:34px;border-radius:28px;color:#FFF;position:relative;z-index:4;">
        <div style="display:flex;gap:22px;align-items:center;">
          <div style="width:128px;height:128px;border-radius:18px;background:linear-gradient(135deg,#F43F5E,#8B5CF6,#38BDF8);display:grid;place-items:center;font-size:44px;box-shadow:0 16px 36px rgba(0,0,0,0.4);">🎵</div>
          <div style="flex:1;">
            <div style="font-family:'Poppins',sans-serif;font-size:30px;font-weight:700;">${p.track}</div>
            <div style="font-size:18px;color:rgba(255,255,255,0.72);margin-top:4px;">${p.artist}</div>
            <div data-eq style="display:flex;align-items:flex-end;gap:5px;height:28px;margin-top:14px;">
              ${Array.from({ length: 12 }, (_, i) => `<div data-eqb="${i}" style="width:7px;height:8px;border-radius:4px;background:#38BDF8;"></div>`).join('')}
            </div>
          </div>
        </div>
        <div style="margin-top:26px;height:8px;border-radius:99px;background:rgba(255,255,255,0.18);overflow:hidden;">
          <div data-prog style="height:100%;width:15%;background:#FFFFFF;border-radius:99px;"></div>
        </div>
        <div style="margin-top:22px;display:flex;justify-content:center;align-items:center;gap:28px;">
          <div data-playbtn style="width:68px;height:68px;border-radius:50%;background:#FFF;color:#111;display:grid;place-items:center;font-size:26px;font-weight:700;">▶</div>
        </div>
      </div>`;
  } else if (type === 'before_after_slider') {
    root.style.background = '#111319';
    root.innerHTML = `
      <div style="position:relative;width:82%;height:72%;border-radius:24px;overflow:hidden;border:2px solid rgba(255,255,255,0.16);box-shadow:0 28px 70px rgba(0,0,0,0.6);">
        <!-- BEFORE layer -->
        <div style="position:absolute;inset:0;background:#D4D4D8;color:#3F3F46;padding:42px;display:flex;flex-direction:column;justify-content:center;filter:grayscale(1);">
          <div style="position:absolute;top:24px;right:28px;font-family:'JetBrains Mono',monospace;font-size:15px;font-weight:700;padding:5px 12px;border:2px solid #52525B;border-radius:8px;">BEFORE</div>
          <div style="font-family:'JetBrains Mono',monospace;font-size:16px;padding:6px 14px;border:2px solid #52525B;width:fit-content;border-radius:8px;">BEFORE</div>
          <div style="font-family:'Poppins',sans-serif;font-size:clamp(34px,4.5vw,58px);font-weight:700;margin-top:18px;">${p.beforeTitle}</div>
          <div style="font-size:22px;margin-top:10px;opacity:0.8;">${p.beforeSub}</div>
        </div>
        <!-- AFTER clipped layer -->
        <div data-after style="position:absolute;inset:0;background:linear-gradient(135deg,#0F172A 0%,#1E1B4B 60%,#312E81 100%);color:#F8FAFC;padding:42px;display:flex;flex-direction:column;justify-content:center;clip-path:inset(0 100% 0 0);">
          <div style="font-family:'JetBrains Mono',monospace;font-size:16px;padding:6px 14px;background:#34D399;color:#052E16;font-weight:700;width:fit-content;border-radius:8px;">AFTER • EDITBRO</div>
          <div style="font-family:'Poppins',sans-serif;font-size:clamp(34px,4.5vw,58px);font-weight:700;margin-top:18px;color:#FACC15;">${p.afterTitle}</div>
          <div style="font-size:22px;margin-top:10px;color:#38BDF8;">${p.afterSub}</div>
        </div>
        <!-- Divider handle -->
        <div data-div style="position:absolute;top:0;bottom:0;left:0%;width:4px;background:#FFFFFF;box-shadow:0 0 24px rgba(0,0,0,0.6);z-index:10;">
          <div style="position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);width:48px;height:48px;border-radius:50%;background:#FFF;color:#111;display:grid;place-items:center;font-weight:700;box-shadow:0 8px 24px rgba(0,0,0,0.4);">↔</div>
        </div>
      </div>`;
  } else if (type === 'comment_to_dm') {
    root.style.background = '#F8FAFC';
    root.innerHTML = `
      <div style="width:82%;max-width:740px;display:flex;flex-direction:column;gap:18px;color:#0F172A;z-index:3;">
        <div data-cmt style="background:#FFF;border:1.5px solid #E2E8F0;border-radius:20px;padding:22px 26px;box-shadow:0 16px 40px rgba(15,23,42,0.08);opacity:0;">
          <div style="font-size:15px;color:#64748B;font-weight:600;">Instagram Comment</div>
          <div style="font-size:24px;margin-top:8px;"><strong>@${p.user}</strong> commented <span style="background:#FEF08A;padding:2px 10px;border-radius:8px;font-weight:700;">"${p.comment}"</span></div>
        </div>
        <svg viewBox="0 0 200 76" style="width:160px;height:66px;align-self:center;overflow:visible;">
          <path data-arrow d="M 30 6 C 30 46, 165 20, 165 62" fill="none" stroke="#2563EB" stroke-width="5" stroke-linecap="round" pathLength="100" stroke-dasharray="100" stroke-dashoffset="100"/>
          <polygon data-tip points="157,54 173,54 165,70" fill="#2563EB" opacity="0"/>
        </svg>
        <div data-dm style="background:#2563EB;color:#FFF;border-radius:22px;padding:22px 28px;align-self:flex-end;box-shadow:0 18px 42px rgba(37,99,235,0.3);opacity:0;">
          <div style="font-family:'Poppins',sans-serif;font-size:24px;font-weight:600;">${p.dmText}</div>
        </div>
        <div data-link class="card" style="background:#FFF;border:1.5px solid #CBD5E1;border-radius:18px;padding:18px 22px;display:flex;justify-content:space-between;align-items:center;opacity:0;">
          <div>
            <div style="font-weight:700;font-size:20px;">${p.linkTitle}</div>
            <div style="font-family:'JetBrains Mono',monospace;font-size:14px;color:#2563EB;">${p.linkSub}</div>
          </div>
          <span style="font-size:26px;">🔗</span>
        </div>
      </div>`;
  } else if (type === 'timeline_editor_ui') {
    root.style.background = '#090A0F';
    root.innerHTML = `
      <div style="width:86%;max-width:860px;background:#131620;border:1.5px solid rgba(255,255,255,0.14);border-radius:24px;padding:22px;display:flex;flex-direction:column;gap:18px;box-shadow:0 30px 75px rgba(0,0,0,0.65);">
        <div data-prev style="aspect-ratio:16/9;border-radius:14px;background:linear-gradient(135deg,#1E293B,#0F172A);display:grid;place-items:center;position:relative;overflow:hidden;">
          <div style="font-family:'Poppins',sans-serif;font-size:34px;font-weight:700;color:#FFF;">PROGRAM MONITOR · 60 FPS</div>
        </div>
        <div style="position:relative;background:#090B10;border-radius:14px;padding:16px;display:flex;flex-direction:column;gap:10px;border:1px solid rgba(255,255,255,0.08);">
          <div data-tr="0" style="width:36%;height:34px;border-radius:8px;background:#F43F5E;display:grid;place-items:center;font-weight:700;font-size:15px;color:#FFF;opacity:0;">${p.clipA}</div>
          <div data-tr="1" style="margin-left:22%;width:52%;height:34px;border-radius:8px;background:#38BDF8;display:grid;place-items:center;font-weight:700;font-size:15px;color:#08090D;opacity:0;">${p.clipB}</div>
          <div data-tr="2" style="width:88%;height:34px;border-radius:8px;background:#34D399;display:grid;place-items:center;font-weight:700;font-size:15px;color:#052E16;opacity:0;">${p.clipC}</div>
          <div data-head style="position:absolute;top:6px;bottom:6px;left:6%;width:3px;background:#FACC15;box-shadow:0 0 14px #FACC15;"></div>
        </div>
      </div>`;
  } else if (type === 'glass_lower_third') {
    root.style.background = 'linear-gradient(135deg,#1F1812 0%,#0E0F14 100%)';
    root.innerHTML = `
      <div style="position:absolute;inset:0;background:radial-gradient(circle at 25% 75%,rgba(229,169,59,0.28),transparent 55%);filter:blur(50px);"></div>
      <div data-lt class="eb-glass" style="position:absolute;left:7%;bottom:14%;padding:20px 34px 20px 22px;border-radius:22px;display:flex;align-items:center;gap:20px;color:#FFF;">
        <div style="width:74px;height:74px;border-radius:50%;background:linear-gradient(135deg,#E5A93B,#F59E0B);color:#090A0D;display:grid;place-items:center;font-family:'Poppins',sans-serif;font-size:28px;font-weight:800;">${p.initials}</div>
        <div>
          <div data-name style="font-family:'Poppins',sans-serif;font-size:34px;font-weight:700;min-height:42px;"></div>
          <div data-role style="font-size:20px;color:#FDE68A;opacity:0;">${p.title}</div>
        </div>
      </div>`;
  } else if (type === 'gradient_logo_draw') {
    root.style.background = p.dark ? '#090A0F' : '#FFFFFF';
    const ch = String(p.letter || 'E').toUpperCase().slice(0, 2);
    const dPath = LETTER_PATHS[ch] || null;
    root.innerHTML = dPath ? `
      <svg data-svg viewBox="0 0 100 100" style="width:52%;max-width:460px;overflow:visible;">
        <defs>
          <linearGradient id="eb-lgrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="${p.gradStart}"/>
            <stop offset="100%" stop-color="${p.gradEnd}"/>
          </linearGradient>
        </defs>
        <path data-stroke d="${dPath}" fill="none" stroke="${p.dark ? '#FFF' : '#0F172A'}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" pathLength="100" stroke-dasharray="100" stroke-dashoffset="100"/>
        <path data-fill d="${dPath}" fill="none" stroke="url(#eb-lgrad)" stroke-width="11" stroke-linecap="round" stroke-linejoin="round" opacity="0"/>
      </svg>` : `
      <svg data-svg viewBox="0 0 120 120" style="width:52%;max-width:460px;overflow:visible;">
        <defs>
          <linearGradient id="eb-lgrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="${p.gradStart}"/>
            <stop offset="100%" stop-color="${p.gradEnd}"/>
          </linearGradient>
        </defs>
        <text data-stroke x="60" y="88" text-anchor="middle" font-family="Poppins" font-weight="800" font-size="88" fill="none" stroke="${p.dark ? '#FFF' : '#0F172A'}" stroke-width="2.5" pathLength="100" stroke-dasharray="100" stroke-dashoffset="100">${ch}</text>
        <text data-fill x="60" y="88" text-anchor="middle" font-family="Poppins" font-weight="800" font-size="88" fill="url(#eb-lgrad)" opacity="0">${ch}</text>
      </svg>`;
  } else if (type === 'terminal_build_ui') {
    root.style.background = '#090A0E';
    root.innerHTML = `
      <div style="width:84%;max-width:780px;background:#0F1118;border:1.5px solid rgba(234,88,12,0.45);border-radius:20px;overflow:hidden;box-shadow:0 32px 80px rgba(0,0,0,0.7);">
        <div style="padding:14px 20px;background:#181B25;display:flex;align-items:center;gap:10px;border-bottom:1px solid rgba(255,255,255,0.08);">
          <span style="width:12px;height:12px;border-radius:50%;background:#FB7185;"></span>
          <span style="width:12px;height:12px;border-radius:50%;background:#FACC15;"></span>
          <span style="width:12px;height:12px;border-radius:50%;background:#34D399;"></span>
          <span style="margin-left:8px;font-family:'JetBrains Mono',monospace;font-size:14px;color:#EA580C;font-weight:700;">claude-code — video-studio</span>
        </div>
        <div style="padding:32px;font-family:'JetBrains Mono',monospace;font-size:clamp(18px,2.5vw,26px);line-height:1.8;color:#F8FAFC;min-height:300px;">
          <div><span style="color:#EA580C;">❯</span> <span data-cmd></span></div>
          <div data-l1 style="color:#FDE68A;margin-top:14px;opacity:0;"><span data-sp1>◐</span> ${p.step1}</div>
          <div data-l2 style="color:#38BDF8;opacity:0;"><span data-sp2>◐</span> ${p.step2}</div>
          <div data-done style="color:#34D399;margin-top:16px;font-weight:700;opacity:0;">✓ ${p.done}</div>
        </div>
      </div>`;
  }

  containerEl.appendChild(root);
  return root;
}

export function seekMotionComponent(type, containerEl, t, duration = 4.0, rawProps = {}) {
  const root = containerEl.firstElementChild;
  if (!root) return;
  const p = { ...(COMPONENT_CATALOG[type]?.defaults || {}), ...rawProps };
  const dur = Math.max(0.5, duration);
  const u = clamp(t / dur, 0, 1);

  if (type === 'karaoke_captions') {
    const els = [...root.querySelectorAll('[data-kw]')];
    const n = Math.max(1, els.length);
    const activeIdx = Math.min(n - 1, Math.floor(u * n));
    els.forEach((el, i) => {
      const enter = spring(t - i * (dur / n) * 0.45, 16, 0.7);
      const isAct = i === activeIdx;
      el.style.transform = `scale(${lerp(0.6, isAct ? 1.12 : 1.0, enter)})`;
      el.style.opacity = String(seg(t, i * 0.14, i * 0.14 + 0.18));
      el.style.background = isAct ? p.highlightBg : 'transparent';
      el.style.color = isAct ? p.highlightText : '#FFFFFF';
      el.style.WebkitTextStroke = isAct ? '0px transparent' : '3px #0A0B0E';
    });
  } else if (type === 'liquid_glass_follow') {
    const ba = root.querySelector('[data-blob="a"]');
    const bb = root.querySelector('[data-blob="b"]');
    const pill = root.querySelector('[data-pill]');
    const fin = root.querySelector('[data-finger]');
    if (ba) ba.style.transform = `translate(${Math.sin(t * 1.4) * 90}px, ${Math.cos(t * 1.1) * 70}px)`;
    if (bb) bb.style.transform = `translate(${Math.cos(t * 1.3) * -90}px, ${Math.sin(t * 1.2) * 80}px)`;
    const tap = seg(u, 0.35, 0.48);
    const springDone = spring(Math.max(0, (u - 0.48) * dur), 15, 0.65);
    const pressScale = u < 0.48 ? lerp(1.0, 0.86, tap) : lerp(0.86, 1.0, springDone);
    if (pill) {
      pill.style.transform = `scale(${pressScale})`;
      if (u >= 0.48) {
        pill.style.background = '#FFFFFF';
        pill.style.color = '#0B0D14';
        pill.textContent = p.labelActive;
      } else {
        pill.style.background = 'rgba(255,255,255,0.14)';
        pill.style.color = '#FFFFFF';
        pill.textContent = p.labelIdle;
      }
    }
    if (fin) {
      const fIn = seg(u, 0.15, 0.35), fOut = 1 - seg(u, 0.52, 0.68);
      fin.style.opacity = String(fIn * fOut);
      fin.style.left = `${lerp(66, 52, easeOutCubic(fIn))}%`;
      fin.style.top = `${lerp(72, 52, easeOutCubic(fIn))}%`;
      fin.style.transform = `translate(-50%,-50%) scale(${u > 0.35 && u < 0.5 ? 0.78 : 1.0})`;
    }
  } else if (type === 'swiss_title_slam') {
    const stage = root.querySelector('[data-stage]');
    const wds = [...root.querySelectorAll('[data-sw]')];
    let sx = 0, sy = 0;
    wds.forEach((w, i) => {
      const st = i * 0.22;
      const pSlam = seg(u, st, st + 0.14);
      const scale = lerp(2.35, 1.0, easeOutExpo(pSlam));
      w.style.opacity = String(seg(u, st, st + 0.05));
      w.style.transform = `scale(${scale})`;
      const hitDelta = u - (st + 0.12);
      if (hitDelta >= 0 && hitDelta < 0.08) {
        sx += Math.sin(t * 140) * 10 * (1 - hitDelta / 0.08);
        sy += Math.cos(t * 110) * 8 * (1 - hitDelta / 0.08);
      }
    });
    if (stage) stage.style.transform = `translate(${sx}px, ${sy}px)`;
    const bar = root.querySelector('[data-bar]');
    if (bar) bar.style.width = `${easeOutExpo(seg(u, 0.58, 0.85)) * 100}%`;
  } else if (type === 'creator_card_3d') {
    const card = root.querySelector('[data-card]');
    const sheen = root.querySelector('[data-sheen]');
    const turn = spring(t, 10, 0.74);
    if (card) card.style.transform = `rotateY(${lerp(-42, 6, turn)}deg) rotateX(${lerp(18, 4, turn)}deg) scale(${lerp(0.82, 1.0, turn)})`;
    if (sheen) sheen.style.transform = `translateX(${lerp(-90, 120, easeInOut(seg(u, 0.25, 0.85)))}%)`;
  } else if (type === 'stats_bento_dark') {
    [...root.querySelectorAll('[data-bt]')].forEach((tile, i) => {
      const pT = spring(t - i * 0.22, 14, 0.8);
      tile.style.opacity = String(seg(t, i * 0.22, i * 0.22 + 0.2));
      tile.style.transform = `translateY(${lerp(36, 0, pT)}px)`;
    });
    const numMain = root.querySelector('[data-num="0"]');
    const kMain = easeOutCubic(seg(u, 0.1, 0.72));
    if (numMain) {
      const v = Math.round((p.mainTarget * kMain) / (p.mainDivisor || 1));
      numMain.textContent = `${v.toLocaleString()}${p.mainSuffix || ''}`;
    }
    (p.tiles || []).forEach((tl, idx) => {
      const nel = root.querySelector(`[data-num="${idx + 1}"]`);
      const kk = easeOutCubic(seg(u, 0.22 + idx * 0.1, 0.82));
      if (nel) {
        const val = (tl.div && tl.div > 1) ? (tl.target * kk / tl.div).toFixed(1) : Math.round(tl.target * kk);
        nel.textContent = `${val}${tl.suffix || ''}`;
      }
    });
    const lp = root.querySelector('[data-line]');
    if (lp) lp.style.strokeDashoffset = String(lerp(100, 0, easeOutExpo(seg(u, 0.25, 0.82))));
  } else if (type === 'glass_music_card') {
    const mc = root.querySelector('[data-mcard]');
    const sp = spring(t, 12, 0.78);
    if (mc) {
      mc.style.opacity = String(seg(u, 0, 0.18));
      mc.style.transform = `translateY(${lerp(56, 0, sp)}px)`;
    }
    const playing = u >= 0.34;
    const pb = root.querySelector('[data-playbtn]');
    if (pb) pb.textContent = playing ? '⏸' : '▶';
    const pr = root.querySelector('[data-prog]');
    if (pr) pr.style.width = `${playing ? lerp(15, 78, seg(u, 0.34, 1.0)) : 15}%`;
    root.querySelectorAll('[data-eqb]').forEach((b, i) => {
      const h = playing ? 8 + Math.abs(Math.sin(t * 11 + i * 0.85)) * 20 : 6;
      b.style.height = `${h}px`;
    });
  } else if (type === 'before_after_slider') {
    const pct = u < 0.7
      ? lerp(8, 86, easeInOut(seg(u, 0.1, 0.65)))
      : lerp(86, 50, easeOutCubic(seg(u, 0.68, 0.92)));
    const af = root.querySelector('[data-after]');
    const dv = root.querySelector('[data-div]');
    if (af) af.style.clipPath = `inset(0 ${100 - pct}% 0 0)`;
    if (dv) dv.style.left = `${pct}%`;
  } else if (type === 'comment_to_dm') {
    const c = root.querySelector('[data-cmt]');
    const arr = root.querySelector('[data-arrow]');
    const tip = root.querySelector('[data-tip]');
    const dm = root.querySelector('[data-dm]');
    const lnk = root.querySelector('[data-link]');
    const p1 = easeOutCubic(seg(u, 0.05, 0.25));
    if (c) { c.style.opacity = String(p1); c.style.transform = `translateY(${lerp(28, 0, p1)}px)`; }
    if (arr) arr.style.strokeDashoffset = String(lerp(100, 0, easeOutExpo(seg(u, 0.24, 0.5))));
    if (tip) tip.style.opacity = String(seg(u, 0.44, 0.52));
    const p2 = spring(Math.max(0, t - dur * 0.48), 15, 0.72);
    if (dm) { dm.style.opacity = String(seg(u, 0.48, 0.58)); dm.style.transform = `scale(${lerp(0.75, 1.0, p2)})`; }
    const p3 = easeOutCubic(seg(u, 0.64, 0.82));
    if (lnk) { lnk.style.opacity = String(p3); lnk.style.transform = `translateY(${lerp(22, 0, p3)}px)`; }
  } else if (type === 'timeline_editor_ui') {
    root.querySelectorAll('[data-tr]').forEach((tr, i) => {
      const k = spring(Math.max(0, t - i * 0.32), 16, 0.76);
      tr.style.opacity = String(seg(t, i * 0.32, i * 0.32 + 0.16));
      tr.style.transform = `translateY(${lerp(-28, 0, k)}px)`;
    });
    const head = root.querySelector('[data-head]');
    const prev = root.querySelector('[data-prev]');
    const sweep = seg(u, 0.35, 0.96);
    if (head) head.style.left = `${lerp(6, 88, sweep)}%`;
    if (prev) {
      prev.style.background = sweep < 0.35
        ? 'linear-gradient(135deg,#1E293B,#0F172A)'
        : sweep < 0.68
          ? 'linear-gradient(135deg,#1E3A8A,#0284C7)'
          : 'linear-gradient(135deg,#4C1D95,#DB2777)';
    }
  } else if (type === 'glass_lower_third') {
    const lt = root.querySelector('[data-lt]');
    const nm = root.querySelector('[data-name]');
    const rl = root.querySelector('[data-role]');
    const inP = spring(t, 14, 0.8);
    if (lt) {
      lt.style.opacity = String(seg(u, 0, 0.16));
      lt.style.transform = `translateX(${lerp(-80, 0, inP)}px)`;
    }
    const chars = Math.floor(seg(u, 0.16, 0.56) * p.name.length);
    if (nm) nm.textContent = p.name.slice(0, chars);
    if (rl) rl.style.opacity = String(seg(u, 0.55, 0.75));
  } else if (type === 'gradient_logo_draw') {
    const st = root.querySelector('[data-stroke]');
    const fl = root.querySelector('[data-fill]');
    const svg = root.querySelector('[data-svg]');
    if (st) st.style.strokeDashoffset = String(lerp(100, 0, easeInOut(seg(u, 0.06, 0.58))));
    const fIn = seg(u, 0.55, 0.8);
    if (fl) fl.style.opacity = String(fIn);
    const bn = spring(Math.max(0, t - dur * 0.72), 14, 0.6);
    if (svg) svg.style.transform = `scale(${u > 0.72 ? lerp(0.92, 1.0, bn) : 1.0})`;
  } else if (type === 'terminal_build_ui') {
    const cmd = root.querySelector('[data-cmd]');
    const l1 = root.querySelector('[data-l1]');
    const l2 = root.querySelector('[data-l2]');
    const dn = root.querySelector('[data-done]');
    const spChars = ['◐', '◓', '◑', '◒'];
    const ch = spChars[Math.floor(t * 10) % 4];
    if (cmd) cmd.textContent = p.cmd.slice(0, Math.floor(seg(u, 0.04, 0.35) * p.cmd.length));
    if (l1) l1.style.opacity = String(seg(u, 0.36, 0.44));
    if (l2) l2.style.opacity = String(seg(u, 0.52, 0.6));
    const s1 = root.querySelector('[data-sp1]');
    const s2 = root.querySelector('[data-sp2]');
    if (s1) s1.textContent = u >= 0.76 ? '✓' : ch;
    if (s2) s2.textContent = u >= 0.76 ? '✓' : ch;
    if (dn) dn.style.opacity = String(seg(u, 0.76, 0.86));
  }
}
