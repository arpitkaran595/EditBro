/**
 * EditBro Addon — Viral Talking Head EDITS Motion Engine (v2.0)
 * Distilled from forensic 30fps/24fps frame-by-frame analysis of top viral
 * talking-head reels (including @creativeedits.mov).
 *
 * Deterministic & window.seek(t) compatible (zero setInterval/rAF drift).
 * Enforces anti-slop laws: zero fake gradients, zero fake glow, crisp optical
 * depth, real velocity blur, and non-repeating CC0 SFX cue planning.
 */

export const EASING = {
  // AE Speed Graph ~0% in / 85% out — snappy settle, zero robotic linearity
  expoOut(t) {
    const x = Math.max(0, Math.min(1, t));
    return x === 1 ? 1 : 1 - Math.pow(2, -10 * x);
  },
  // Snappy ease-in-out for camera reframes and editorial polarity transitions
  quartInOut(t) {
    const x = Math.max(0, Math.min(1, t));
    return x < 0.5 ? 8 * x * x * x * x : 1 - Math.pow(-2 * x + 2, 4) / 2;
  },
  // Subtle 4.5% spring pop for tactile pills, badges, and photo cards
  springPop(t) {
    const x = Math.max(0, Math.min(1, t));
    const c1 = 1.45;
    const c3 = c1 + 1;
    return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2);
  },
  // Smooth ease-out cubic for odometer counters and progress steppers
  cubicOut(t) {
    const x = Math.max(0, Math.min(1, t));
    return 1 - Math.pow(1 - x, 3);
  },
};

/**
 * Computes velocity-coupled directional blur in pixels (0px when settled).
 * Produces authentic After Effects shutter-angle motion blur on fast entrances.
 */
export function velocityBlurPx(localT, duration = 0.24, maxBlur = 14) {
  if (localT <= 0 || localT >= duration) return 0;
  const dt = 0.004;
  const p0 = EASING.expoOut(localT / duration);
  const p1 = EASING.expoOut(Math.min(1, (localT + dt) / duration));
  const vel = Math.abs(p1 - p0) / dt; // normalized units/sec
  return Math.min(maxBlur, Math.max(0, (vel - 1.2) * 1.15));
}

/**
 * Formats an animated odometer counter locked to [startT, endT].
 */
export function odometerValue(t, startT, endT, fromVal, toVal, opts = {}) {
  const { prefix = "", suffix = "", decimals = 0, separator = "," } = opts;
  const u = EASING.cubicOut((t - startT) / Math.max(0.05, endT - startT));
  const raw = fromVal + (toVal - fromVal) * u;
  const fixed = raw.toFixed(decimals);
  const [intPart, decPart] = fixed.split(".");
  const formatted = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, separator);
  return `${prefix}${formatted}${decPart ? "." + decPart : ""}${suffix}`;
}

/**
 * 1. Behind-Subject Monumental Typography (Rotoscope Depth Layer)
 * Renders giant display letters physically behind foreground subject matte,
 * with per-letter stagger, velocity blur-in, and crisp setup micro-caption.
 */
export function renderBehindSubjectType(ctx, t, cfg) {
  const {
    word = "EDITOR",
    setupText = "",
    startT = 0,
    endT = 2.0,
    x = 540,
    y = 430,
    fontSize = 188,
    fontFamily = "'Inter Tight', sans-serif",
    color = "#F5F5F4",
    setupColor = "#A1A1AA",
    letterStagger = 0.028,
    enterDur = 0.24,
  } = cfg;

  if (t < startT || t > endT) return;
  const localT = t - startT;
  const exitFade = t > endT - 0.14 ? Math.max(0, (endT - t) / 0.14) : 1;

  ctx.save();
  ctx.globalAlpha = exitFade;

  if (setupText) {
    const su = EASING.expoOut(localT / 0.22);
    ctx.font = `600 ${Math.round(fontSize * 0.2)}px ${fontFamily}`;
    ctx.fillStyle = setupColor;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.globalAlpha = exitFade * su;
    ctx.fillText(setupText, x, y - fontSize * 0.62 + (1 - su) * 16);
  }

  ctx.font = `900 ${fontSize}px ${fontFamily}`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  const chars = [...word];
  const widths = chars.map((ch) => ctx.measureText(ch).width);
  const totalW = widths.reduce((a, b) => a + b, 0);
  let cursorX = x - totalW / 2;

  chars.forEach((ch, idx) => {
    const lt = localT - idx * letterStagger;
    if (lt <= 0) {
      cursorX += widths[idx];
      return;
    }
    const u = EASING.expoOut(lt / enterDur);
    const blur = velocityBlurPx(lt, enterDur, 10);
    const dy = (1 - u) * 44;
    const sc = 0.86 + 0.14 * u;

    ctx.save();
    ctx.translate(cursorX + widths[idx] / 2, y + dy);
    ctx.scale(sc, sc);
    ctx.globalAlpha = exitFade * Math.min(1, u * 1.4);
    if (blur > 0.6) ctx.filter = `blur(${blur.toFixed(1)}px)`;
    ctx.fillStyle = color;
    ctx.fillText(ch, 0, 0);
    ctx.restore();

    cursorX += widths[idx];
  });

  ctx.restore();
}

/**
 * 2. Editorial Polarity Cutaway (Light Paper / Obsidian Serif Progressive Reveal)
 * Words lock to exact Whisper timestamps; past words subtly dim while active word snaps crisp.
 */
export function renderEditorialPolarityCutaway(ctx, t, cfg) {
  const {
    words = [], // [{ text, start, end, highlight?: boolean }]
    startT = 0,
    endT = 3.0,
    theme = "paper", // "paper" | "obsidian"
    width = 1080,
    height = 1920,
    fontSize = 68,
    fontFamily = "'Playfair Display', serif",
    accentBg = "#E8F553",
  } = cfg;

  if (t < startT || t > endT) return;
  const bg = theme === "paper" ? "#F7F6F2" : "#0D0E12";
  const fg = theme === "paper" ? "#141518" : "#F5F5F4";
  const dim = theme === "paper" ? "rgba(20,21,24,0.28)" : "rgba(245,245,244,0.28)";

  ctx.save();
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, width, height);

  ctx.font = `italic 700 ${fontSize}px ${fontFamily}`;
  ctx.textBaseline = "middle";
  ctx.textAlign = "left";

  const spaceW = ctx.measureText(" ").width;
  const visible = words.filter((w) => t >= w.start);
  const totalW =
    visible.reduce((acc, w) => acc + ctx.measureText(w.text).width, 0) +
    Math.max(0, visible.length - 1) * spaceW;

  let cx = (width - totalW) / 2;
  const cy = height * 0.5;

  visible.forEach((w) => {
    const wW = ctx.measureText(w.text).width;
    const isActive = t >= w.start && t <= w.end + 0.12;
    const u = EASING.expoOut((t - w.start) / 0.18);

    ctx.save();
    ctx.translate(cx, cy + (1 - u) * 14);
    if (w.highlight) {
      ctx.fillStyle = accentBg;
      ctx.fillRect(-6, -fontSize * 0.55, wW * u + 12, fontSize * 1.1);
    }
    ctx.fillStyle = isActive || w.highlight ? fg : dim;
    ctx.fillText(w.text, 0, 0);
    ctx.restore();

    cx += wW + spaceW;
  });

  ctx.restore();
}

/**
 * 3. Bracketed 3-Node Horizontal Stepper (Podcast / Explainer Breakdown)
 * Draws a crisp hairline vector bracket splitting into Whisper-timed nodes.
 */
export function renderBracketedStepper(ctx, t, cfg) {
  const {
    nodes = [], // [{ label, start }]
    startT = 0,
    endT = 4.0,
    x = 540,
    y = 1320,
    spanW = 820,
    accent = "#E53935",
    textColor = "#F5F5F4",
    fontFamily = "'Inter Tight', sans-serif",
  } = cfg;

  if (t < startT || t > endT || nodes.length === 0) return;
  const lineU = EASING.expoOut((t - startT) / 0.32);

  ctx.save();
  ctx.strokeStyle = "rgba(255,255,255,0.45)";
  ctx.lineWidth = 2;
  const half = (spanW / 2) * lineU;
  ctx.beginPath();
  ctx.moveTo(x, y - 42);
  ctx.lineTo(x, y - 18);
  ctx.moveTo(x - half, y - 18);
  ctx.lineTo(x + half, y - 18);
  ctx.stroke();

  const step = nodes.length > 1 ? spanW / (nodes.length - 1) : 0;
  nodes.forEach((node, i) => {
    if (t < node.start) return;
    const u = EASING.springPop((t - node.start) / 0.24);
    const nx = nodes.length === 1 ? x : x - spanW / 2 + i * step;

    ctx.save();
    ctx.translate(nx, y + 22);
    ctx.scale(u, u);
    // Clean dark pill with hairline border (zero fake glow)
    ctx.fillStyle = "rgba(18,20,25,0.92)";
    ctx.strokeStyle = "rgba(255,255,255,0.16)";
    ctx.lineWidth = 1.5;
    roundRect(ctx, -118, -24, 236, 48, 24);
    ctx.fill();
    ctx.stroke();

    // Accent dot
    ctx.beginPath();
    ctx.arc(-92, 0, 6, 0, Math.PI * 2);
    ctx.fillStyle = accent;
    ctx.fill();

    // Label
    ctx.font = `700 22px ${fontFamily}`;
    ctx.fillStyle = textColor;
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(node.label.toUpperCase(), -76, 1);
    ctx.restore();
  });

  ctx.restore();
}

/**
 * 4. Cascading Diagonal Photo/Reel Fan (Walking/Studio Talking Head)
 * Pops tilted visual cards along an arc beside the speaker with subtle spring pop.
 */
export function renderCascadingCardFan(ctx, t, cfg) {
  const {
    cards = [], // [{ img, start, borderColor }]
    originX = 835,
    originY = 760,
    cardW = 210,
    cardH = 260,
    dyStep = 128,
    endT = 6.0,
  } = cfg;

  if (t > endT) return;
  cards.forEach((c, idx) => {
    if (t < c.start) return;
    const lt = t - c.start;
    const u = EASING.springPop(lt / 0.24);
    const blur = velocityBlurPx(lt, 0.2, 8);
    const angle = (-10 + idx * 5.5) * (Math.PI / 180);
    const cx = originX + Math.sin(idx * 0.7) * 28;
    const cy = originY + idx * dyStep;

    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(angle);
    ctx.scale(u, u);
    if (blur > 0.6) ctx.filter = `blur(${blur.toFixed(1)}px)`;

    ctx.shadowColor = "rgba(0,0,0,0.28)";
    ctx.shadowBlur = 24;
    ctx.shadowOffsetY = 12;

    roundRect(ctx, -cardW / 2, -cardH / 2, cardW, cardH, 18);
    ctx.fillStyle = "#16181E";
    ctx.fill();

    if (c.img) {
      ctx.save();
      roundRect(ctx, -cardW / 2, -cardH / 2, cardW, cardH, 18);
      ctx.clip();
      ctx.drawImage(c.img, -cardW / 2, -cardH / 2, cardW, cardH);
      ctx.restore();
    }

    ctx.lineWidth = 4;
    ctx.strokeStyle = c.borderColor || "#F5F5F4";
    roundRect(ctx, -cardW / 2, -cardH / 2, cardW, cardH, 18);
    ctx.stroke();
    ctx.restore();
  });
}

/**
 * 5. Clean Native Odometer Metric Card (Zero Fake Glow)
 */
export function renderOdometerMetricCard(ctx, t, cfg) {
  const {
    label = "REVENUE",
    fromVal = 0,
    toVal = 50000,
    prefix = "$",
    suffix = "",
    startT = 0,
    countEndT = 1.4,
    endT = 3.0,
    x = 540,
    y = 1280,
    accent = "#22C55E",
    fontFamily = "'Inter Tight', sans-serif",
  } = cfg;

  if (t < startT || t > endT) return;
  const u = EASING.springPop((t - startT) / 0.24);
  const valStr = odometerValue(t, startT + 0.08, countEndT, fromVal, toVal, {
    prefix,
    suffix,
  });

  ctx.save();
  ctx.translate(x, y);
  ctx.scale(u, u);
  ctx.shadowColor = "rgba(0,0,0,0.32)";
  ctx.shadowBlur = 32;
  ctx.shadowOffsetY = 14;

  roundRect(ctx, -220, -78, 440, 156, 22);
  ctx.fillStyle = "rgba(17,19,24,0.94)";
  ctx.fill();
  ctx.lineWidth = 1.5;
  ctx.strokeStyle = "rgba(255,255,255,0.14)";
  ctx.stroke();

  ctx.shadowColor = "transparent";
  ctx.font = `600 22px ${fontFamily}`;
  ctx.fillStyle = "rgba(255,255,255,0.58)";
  ctx.textAlign = "left";
  ctx.fillText(label.toUpperCase(), -186, -32);

  ctx.font = `800 58px ${fontFamily}`;
  ctx.fillStyle = accent;
  ctx.fillText(valStr, -186, 30);
  ctx.restore();
}

/**
 * 6. White Horizontal Editorial Wipe-Bar Transition (6-8 frames)
 */
export function renderWhiteBarWipe(ctx, t, startT, duration = 0.22, w = 1080, h = 1920, color = "#F7F7F8") {
  if (t < startT || t > startT + duration) return;
  const p = (t - startT) / duration;
  const u = EASING.quartInOut(p);
  const barW = w * 0.42;
  const bx = -barW + u * (w + barW * 1.4);

  ctx.save();
  ctx.fillStyle = color;
  ctx.fillRect(bx, 0, barW, h);
  ctx.restore();
}

/**
 * 7. Non-Repeating SFX Cue Planner (Maps visual events -> EditBro CC0 SFX kit)
 * Implements @creativeedits.mov's 14-SFX grammar without audio fatigue.
 */
export function planSfxCues(events) {
  const pools = {
    behind_type: ["whoosh_air.ogg", "whoosh_organic.ogg", "whoosh_chop.ogg"],
    card_fan: ["pop_drop1.ogg", "pop_drop2.ogg", "pop_drop3.ogg", "pop_plop.ogg"],
    toast: ["pop_soft.ogg", "pop_in.ogg", "pop_mouth.ogg"],
    odometer: ["tick_crisp.ogg", "tick_soft.ogg", "tick_ui.ogg"],
    stepper: ["select_1.ogg", "select_2.ogg", "click_classic.ogg"],
    wipe: ["swipe_clean.ogg", "whoosh_air.ogg"],
    impact: ["impact_soft.ogg", "impact_cine.ogg"],
    cta_click: ["click_classic.ogg", "toggle_1.ogg"],
    riser: ["riser_short.ogg", "riser_chromatic.ogg"],
  };
  const counters = {};
  return events
    .slice()
    .sort((a, b) => a.time - b.time)
    .map((ev) => {
      const pool = pools[ev.type] || pools.toast;
      const idx = (counters[ev.type] || 0) % pool.length;
      counters[ev.type] = idx + 1;
      return {
        time: Number(ev.time.toFixed(3)),
        type: ev.type,
        asset: `assets/sfx_cc0/${pool[idx]}`,
        gain_db: ev.gain_db ?? (ev.type === "impact" ? -6.0 : -9.5),
      };
    });
}

/**
 * 8. Moonshot Boldface — Rotoscope Color-Wall Swap + Giant Scrolling Outline Marquee
 * Placed BEHIND foreground subject matte to replace a plain wall with high-energy editorial color.
 */
export function renderRotoscopeColorWallMarquee(ctx, t, cfg) {
  const {
    word = "DISCIPLINE",
    startT = 0,
    endT = 3.5,
    bgColor = "#D9381E",
    width = 1080,
    height = 1920,
    fontFamily = "'Inter Tight', sans-serif",
  } = cfg;

  if (t < startT || t > endT) return;
  const lt = t - startT;
  const dur = Math.max(0.4, endT - startT);
  const enterU = EASING.expoOut(lt / 0.24);
  const exitU = t > endT - 0.22 ? EASING.expoOut((endT - t) / 0.22) : 1;

  ctx.save();
  ctx.globalAlpha = Math.max(0, Math.min(1, enterU * exitU));
  ctx.fillStyle = bgColor;
  ctx.fillRect(0, 0, width, height);

  const text = `${word.toUpperCase()}   `;
  // Row 1 (top solid white kinetic marquee)
  ctx.font = `900 124px ${fontFamily}`;
  ctx.fillStyle = "#FFFFFF";
  ctx.textBaseline = "middle";
  const w1 = ctx.measureText(text).width;
  const off1 = -((lt * 210) % w1);
  for (let x = off1 - w1; x < width + w1; x += w1) {
    ctx.fillText(text, x, 130);
  }

  // Row 2 (hollow thin outline marquee moving opposite direction)
  ctx.font = `900 132px ${fontFamily}`;
  ctx.strokeStyle = "rgba(255,255,255,0.68)";
  ctx.lineWidth = 2.5;
  const w2 = ctx.measureText(text).width;
  const off2 = (lt * 165) % w2;
  for (let x = off2 - w2; x < width + w2; x += w2) {
    ctx.strokeText(text, x, 275);
  }

  // Row 3 (monumental hollow outline marquee behind torso)
  ctx.font = `900 340px ${fontFamily}`;
  ctx.strokeStyle = "rgba(255,255,255,0.38)";
  ctx.lineWidth = 3.5;
  const w3 = ctx.measureText(text).width;
  const off3 = -((lt * 130) % w3);
  for (let x = off3 - w3; x < width + w3; x += w3) {
    ctx.strokeText(text, x, 640);
  }
  ctx.restore();
}

/**
 * 9. Moonshot Blue Muse — 3-Tier Editorial Mixed-Font Stacked Captions
 * Line 1: Accent Bold Caps | Line 2: Crisp White Bold Caps | Line 3: Playfair Italic Lowercase
 */
export function renderBlueMuseThreeTierCaption(ctx, t, cfg) {
  const {
    tier1 = "CREATE",
    tier2 = "CLARITY",
    tier3 = "first",
    t1Start = 0,
    t2Start = 0.28,
    t3Start = 0.56,
    endT = 2.2,
    x = 540,
    y = 1420,
    accent = "#5EB8FF",
    sansFamily = "'Inter Tight', sans-serif",
    serifFamily = "'Playfair Display', Georgia, serif",
  } = cfg;

  if (t < t1Start || t > endT) return;
  const exitFade = t > endT - 0.16 ? Math.max(0, (endT - t) / 0.16) : 1;

  const drawTier = (txt, start, dy, font, col, ox) => {
    if (!txt || t < start) return;
    const lt = t - start;
    const u = EASING.expoOut(lt / 0.22);
    const blur = velocityBlurPx(lt, 0.2, 8);
    ctx.save();
    ctx.globalAlpha = exitFade * Math.min(1, u * 1.4);
    ctx.translate(x + ox, y + dy + (1 - u) * 24);
    if (blur > 0.6) ctx.filter = `blur(${blur.toFixed(1)}px)`;
    ctx.font = font;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.shadowColor = "rgba(0,0,0,0.65)";
    ctx.shadowBlur = 16;
    ctx.shadowOffsetY = 4;
    ctx.fillStyle = col;
    ctx.fillText(txt, 0, 0);
    ctx.restore();
  };

  drawTier(tier1.toUpperCase(), t1Start, -58, `900 58px ${sansFamily}`, accent, -28);
  drawTier(tier2.toUpperCase(), t2Start, 0, `900 62px ${sansFamily}`, "#FFFFFF", 0);
  drawTier(tier3, t3Start, 58, `italic 700 72px ${serifFamily}`, "#FFFFFF", 24);
}

/**
 * 10. Moonshot Agent Story — Giant Hollow-Stroke Outline Figure Spanning Frame
 * Ideal for spoken prices, percentages, or timelines ($600,000 / 3 WEEKS / 97%).
 */
export function renderHollowOutlineGiantFigure(ctx, t, cfg) {
  const {
    text = "$600,000",
    startT = 0,
    endT = 2.2,
    x = 540,
    y = 1040,
    strokeColor = "#F5E97E",
    fontSize = 196,
    fontFamily = "'Inter Tight', sans-serif",
  } = cfg;

  if (t < startT || t > endT) return;
  const lt = t - startT;
  const u = EASING.expoOut(lt / 0.26);
  const blur = velocityBlurPx(lt, 0.24, 12);
  const exitFade = t > endT - 0.16 ? Math.max(0, (endT - t) / 0.16) : 1;

  ctx.save();
  ctx.globalAlpha = exitFade * Math.min(1, u * 1.3);
  ctx.translate(x + (1 - u) * 140, y);
  if (blur > 0.6) ctx.filter = `blur(${blur.toFixed(1)}px)`;
  ctx.font = `italic 900 ${fontSize}px ${fontFamily}`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.lineWidth = 3.5;
  ctx.strokeStyle = strokeColor;
  ctx.strokeText(text, 0, 0);
  ctx.restore();
}

/**
 * 11. Moonshot Blackboard — Crisp Concentric Editorial Rings Behind Rotoscoped Speaker
 */
export function renderConcentricEditorialRings(ctx, t, cfg) {
  const {
    startT = 0,
    endT = 3.0,
    cx = 540,
    cy = 480,
    strokeColor = "rgba(255,255,255,0.78)",
    radii = [240, 355, 470],
  } = cfg;

  if (t < startT || t > endT) return;
  const lt = t - startT;
  const exitFade = t > endT - 0.18 ? Math.max(0, (endT - t) / 0.18) : 1;

  ctx.save();
  ctx.strokeStyle = strokeColor;
  ctx.lineWidth = 3;
  radii.forEach((r, i) => {
    const rlt = lt - i * 0.08;
    if (rlt <= 0) return;
    const u = EASING.expoOut(rlt / 0.34);
    ctx.globalAlpha = exitFade * (0.9 - i * 0.18) * u;
    ctx.beginPath();
    ctx.arc(cx, cy, r * (0.82 + 0.18 * u), 0, Math.PI * 2);
    ctx.stroke();
  });
  ctx.restore();
}

function roundRect(ctx, x, y, w, h, r) {
  const rr = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + rr, y);
  ctx.arcTo(x + w, y, x + w, y + h, rr);
  ctx.arcTo(x + w, y + h, x, y + h, rr);
  ctx.arcTo(x, y + h, x, y, rr);
  ctx.arcTo(x, y, x + w, y, rr);
  ctx.closePath();
}

/**
 * 12. Rotoscoped Graphic Poster Background Swap (cobalt | target | grid)
 * Composites behind foreground person matte so the entire room transforms into a Swiss/pop poster.
 */
export function renderPosterBgSwap(ctx, t, cfg) {
  const {
    word = "LIMITS",
    kicker = "THEY SEE NO",
    variant = "cobalt", // "cobalt" | "target" | "grid"
    startT = 0,
    endT = 2.4,
    width = 1080,
    height = 1920,
    yRatio = 0.24,
    serifFamily = "'Playfair Display', Georgia, serif",
    sansFamily = "'Inter Tight', sans-serif",
  } = cfg;

  if (t < startT || t > endT) return;
  const lt = t - startT;
  const dur = Math.max(0.4, endT - startT);
  const u = EASING.expoOut(lt / 0.26);
  const blur = velocityBlurPx(lt, 0.22, 10);

  ctx.save();
  if (variant === "target") {
    ctx.fillStyle = "#F5F2EA";
    ctx.fillRect(0, 0, width, height);
    const cx = width * 0.5;
    const cy = height * 0.42;
    const maxR = Math.hypot(width, height) * 0.85;
    const ringW = Math.round(width * 0.088);
    const pulse = 1 + 0.03 * Math.sin(lt * 3.0);
    for (let r = maxR; r > 0; r -= ringW) {
      const idx = Math.floor(r / ringW);
      ctx.fillStyle = idx % 2 === 0 ? "#B91C1C" : "#F5F2EA";
      ctx.beginPath();
      ctx.arc(cx, cy, r * pulse, 0, Math.PI * 2);
      ctx.fill();
    }
  } else if (variant === "grid") {
    ctx.fillStyle = "#0D3B2B";
    ctx.fillRect(0, 0, width, height);
    ctx.strokeStyle = "rgba(245,242,234,0.14)";
    ctx.lineWidth = 1.5;
    const step = 48;
    for (let x = 0; x <= width; x += step) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, height); ctx.stroke();
    }
    for (let y = 0; y <= height; y += step) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(width, y); ctx.stroke();
    }
  } else {
    const grad = ctx.createRadialGradient(width * 0.5, height * 0.38, 60, width * 0.5, height * 0.45, height * 0.72);
    grad.addColorStop(0, "#1D4ED8");
    grad.addColorStop(0.55, "#11256A");
    grad.addColorStop(1, "#060D28");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, width, height);
  }

  // Tilted cream paper tape kicker strip at top-left
  if (kicker) {
    const ku = EASING.springPop(Math.min(1, lt / 0.28));
    ctx.save();
    ctx.translate(width * 0.07, height * 0.095);
    ctx.rotate(-0.045);
    ctx.scale(0.88 + 0.12 * ku, 0.88 + 0.12 * ku);
    ctx.font = `700 ${Math.round(width * 0.028)}px ${sansFamily}`;
    const kw = ctx.measureText(kicker.toLowerCase()).width;
    const pw = kw + 38, ph = Math.round(width * 0.056);
    ctx.fillStyle = "#E8E2D2";
    roundRect(ctx, 0, 0, pw, ph, 6);
    ctx.fill();
    ctx.fillStyle = "#11131A";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(kicker.toLowerCase(), 19, ph * 0.52);
    ctx.restore();
  }

  // Giant bold poster serif word behind speaker
  const txt = String(word).toUpperCase().slice(0, 11);
  let fs = Math.round(width * 0.215);
  ctx.font = `900 ${fs}px ${serifFamily}`;
  while (ctx.measureText(txt).width > width * 0.90 && fs > 72) {
    fs -= 6;
    ctx.font = `900 ${fs}px ${serifFamily}`;
  }
  const yC = Math.round(height * yRatio);
  ctx.save();
  ctx.translate(width / 2, yC + (1 - u) * 44);
  const sc = (0.90 + 0.10 * u) * (1 + 0.025 * (lt / dur));
  ctx.scale(sc, sc);
  if (blur > 0.6) ctx.filter = `blur(${blur.toFixed(1)}px)`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillStyle = variant === "target" ? "#11131A" : "#F5F2EA";
  ctx.shadowColor = variant === "target" ? "rgba(245,242,234,0.85)" : "rgba(0,0,0,0.45)";
  ctx.shadowBlur = 18;
  ctx.fillText(txt, 0, 0);
  ctx.restore();
  ctx.restore();
}

/**
 * 13. Pure-Black Velocity-Blurred Marquee Behind Rotoscoped Speaker (solid or hollow outline)
 */
export function renderMarqueeWhipBehind(ctx, t, cfg) {
  const {
    word = "people",
    kicker = "these",
    hollow = false,
    startT = 0,
    endT = 2.3,
    width = 1080,
    height = 1920,
    yRatio = 0.24,
    accent = "#FACC15",
    sansFamily = "'Inter Tight', sans-serif",
  } = cfg;

  if (t < startT || t > endT) return;
  const lt = t - startT;
  const dur = Math.max(0.4, endT - startT);
  const u = EASING.expoOut(lt / 0.28);
  const blur = velocityBlurPx(lt, 0.25, 16);
  const exitFade = t > endT - 0.16 ? Math.max(0, (endT - t) / 0.16) : 1;

  ctx.save();
  ctx.fillStyle = "#000000";
  ctx.fillRect(0, 0, width, height);

  const txt = String(word).toLowerCase().slice(0, 12);
  let fs = Math.round(width * 0.22);
  ctx.font = `900 ${fs}px ${sansFamily}`;
  while (ctx.measureText(txt).width > width * 0.90 && fs > 72) {
    fs -= 6;
    ctx.font = `900 ${fs}px ${sansFamily}`;
  }
  const yC = Math.round(height * yRatio);

  if (kicker) {
    ctx.save();
    ctx.globalAlpha = exitFade * u * 0.85;
    ctx.font = `500 ${Math.round(width * 0.036)}px ${sansFamily}`;
    ctx.fillStyle = "#F5F2EA";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(kicker.toLowerCase(), width / 2, yC - fs * 0.62);
    ctx.restore();
  }

  ctx.save();
  ctx.globalAlpha = exitFade;
  const dx = (1 - u) * (width * 0.45);
  ctx.translate(width / 2 + dx, yC);
  ctx.scale(1 + 0.02 * (lt / dur), 1 + 0.02 * (lt / dur));
  if (blur > 0.6) ctx.filter = `blur(${blur.toFixed(1)}px)`;
  ctx.font = `900 ${fs}px ${sansFamily}`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  if (hollow) {
    ctx.lineWidth = 4.5;
    ctx.strokeStyle = accent;
    ctx.strokeText(txt, 0, 0);
  } else {
    ctx.fillStyle = accent;
    ctx.fillText(txt, 0, 0);
  }
  ctx.restore();
  ctx.restore();
}

/**
 * 14. Vertical Fluted Emerald Glass & Sweeping Orbital Arc Cutaway
 */
export function renderFlutedOrbitArc(ctx, t, cfg) {
  const {
    headline = "they see no limits",
    tags = ["no limits", "no walls"],
    startT = 0,
    endT = 2.4,
    width = 1080,
    height = 1920,
    sansFamily = "'Inter Tight', sans-serif",
    serifFamily = "'Playfair Display', Georgia, serif",
    monoFamily = "'JetBrains Mono', monospace",
  } = cfg;

  if (t < startT || t > endT) return;
  const lt = t - startT;
  const dur = Math.max(0.5, endT - startT);

  ctx.save();
  // Deep fluted emerald-glass ribs
  const ribW = 28;
  for (let x = 0; x < width; x += ribW) {
    const g = ctx.createLinearGradient(x, 0, x + ribW, 0);
    g.addColorStop(0, "#05140E");
    g.addColorStop(0.45, "#0E3D2D");
    g.addColorStop(0.55, "#15543E");
    g.addColorStop(1, "#04110C");
    ctx.fillStyle = g;
    ctx.fillRect(x, 0, ribW, height);
  }
  // Soft center emerald radial lift
  const glow = ctx.createRadialGradient(width * 0.5, height * 0.42, 40, width * 0.5, height * 0.42, width * 0.72);
  glow.addColorStop(0, "rgba(52, 211, 153, 0.24)");
  glow.addColorStop(1, "rgba(0, 0, 0, 0.45)");
  ctx.fillStyle = glow;
  ctx.fillRect(0, 0, width, height);

  // Sweeping white orbital Bezier arc drawing smoothly
  const arcP = EASING.expoOut(lt / 0.65);
  ctx.save();
  ctx.strokeStyle = "rgba(247, 245, 238, 0.88)";
  ctx.lineWidth = 4;
  ctx.lineCap = "round";
  ctx.beginPath();
  const steps = Math.max(2, Math.floor(48 * arcP));
  for (let s = 0; s <= steps; s++) {
    const p = s / 48;
    const x = width * (0.12 + 0.72 * Math.sin(p * Math.PI));
    const y = height * (0.20 + 0.34 * p);
    if (s === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.stroke();
  ctx.restore();

  // Stacking numbered white rounded tag cards along the arc
  const cleanTags = (tags && tags.length ? tags : ["key shift", "next level"]).slice(0, 3);
  cleanTags.forEach((tg, i) => {
    const t0 = 0.28 + i * 0.36;
    if (lt < t0) return;
    const pu = EASING.springPop(Math.min(1, (lt - t0) / 0.28));
    const tx = width * (0.34 + i * 0.08);
    const ty = height * (0.48 - i * 0.085);
    const cw = Math.round(width * 0.42);
    const ch = 104;
    ctx.save();
    ctx.translate(tx + cw / 2, ty);
    ctx.scale(0.84 + 0.16 * pu, 0.84 + 0.16 * pu);
    ctx.globalAlpha = Math.min(1, pu * 1.4);
    ctx.shadowColor = "rgba(0,0,0,0.36)";
    ctx.shadowBlur = 26;
    ctx.shadowOffsetY = 12;
    ctx.fillStyle = "#F5F2EA";
    roundRect(ctx, -cw / 2, -ch / 2, cw, ch, 18);
    ctx.fill();
    ctx.shadowColor = "transparent";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.font = `700 20px ${monoFamily}`;
    ctx.fillStyle = "#0F766E";
    ctx.fillText(`0${i + 1}`, -cw / 2 + 24, -18);
    ctx.font = `800 34px ${sansFamily}`;
    ctx.fillStyle = "#11131A";
    ctx.fillText(String(tg).slice(0, 18), -cw / 2 + 24, 18);
    ctx.restore();
  });

  // Lower mixed serif headline + search pill caption
  const parts = String(headline).trim().split(/\s+/);
  const lastW = parts.length > 1 ? parts.pop() : "";
  const lead = parts.join(" ");
  const hu = EASING.expoOut(Math.min(1, (lt - 0.12) / 0.30));
  ctx.save();
  ctx.globalAlpha = hu;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = `700 62px ${sansFamily}`;
  ctx.fillStyle = "#F5F2EA";
  ctx.fillText(lead, width / 2, height * 0.69);
  if (lastW) {
    ctx.font = `italic 700 76px ${serifFamily}`;
    ctx.fillStyle = "#6EE7B7";
    ctx.fillText(lastW, width / 2, height * 0.745);
  }

  // Bottom frosted search-pill caption
  const pw = Math.round(width * 0.72), ph = 64;
  ctx.fillStyle = "#F5F2EA";
  roundRect(ctx, (width - pw) / 2, height * 0.805, pw, ph, 32);
  ctx.fill();
  ctx.font = `600 26px ${sansFamily}`;
  ctx.fillStyle = "#11131A";
  ctx.fillText(`⌕  ${String(headline).slice(0, 34)}`, width / 2, height * 0.805 + ph / 2 + 1);
  ctx.restore();
  ctx.restore();
}

/**
 * 15. Ribbed Charcoal Slate + Metallic Silver Monumental Type & Avatar Node Diagram
 */
export function renderSlateMetallicNode(ctx, t, cfg) {
  const {
    word = "LIMITS",
    kicker = "THEY SEE NO",
    tags = ["no limits", "no walls"],
    startT = 0,
    endT = 2.4,
    width = 1080,
    height = 1920,
    sansFamily = "'Inter Tight', sans-serif",
    monoFamily = "'JetBrains Mono', monospace",
  } = cfg;

  if (t < startT || t > endT) return;
  const lt = t - startT;
  const dur = Math.max(0.5, endT - startT);

  ctx.save();
  ctx.fillStyle = "#0A0C10";
  ctx.fillRect(0, 0, width, height);
  // Ribbed vertical architectural stripes
  ctx.fillStyle = "rgba(255,255,255,0.035)";
  for (let x = 0; x < width; x += 26) {
    ctx.fillRect(x, 0, 12, height);
  }

  // Kicker + Metallic Silver Display Word
  const u = EASING.expoOut(lt / 0.28);
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = `600 28px ${monoFamily}`;
  ctx.fillStyle = "rgba(245,242,234,0.62)";
  ctx.fillText(String(kicker).toUpperCase(), width / 2, height * 0.21);

  const txt = String(word).toUpperCase().slice(0, 11);
  let fs = Math.round(width * 0.20);
  ctx.font = `900 ${fs}px ${sansFamily}`;
  while (ctx.measureText(txt).width > width * 0.88 && fs > 72) {
    fs -= 6;
    ctx.font = `900 ${fs}px ${sansFamily}`;
  }
  const metGrad = ctx.createLinearGradient(0, height * 0.26, 0, height * 0.38);
  metGrad.addColorStop(0, "#FFFFFF");
  metGrad.addColorStop(0.55, "#CBD5E1");
  metGrad.addColorStop(1, "#475569");
  ctx.save();
  ctx.translate(width / 2, height * 0.315 + (1 - u) * 36);
  ctx.fillStyle = metGrad;
  ctx.fillText(txt, 0, 0);
  ctx.restore();

  // Centered circular avatar node + subtle pulse ring
  const nu = EASING.springPop(Math.min(1, (lt - 0.15) / 0.32));
  const ncx = width / 2, ncy = height * 0.56;
  ctx.save();
  ctx.translate(ncx, ncy);
  ctx.scale(nu, nu);
  ctx.strokeStyle = "rgba(255,255,255,0.18)";
  ctx.lineWidth = 2;
  ctx.beginPath(); ctx.arc(0, 0, 108, 0, Math.PI * 2); ctx.stroke();
  ctx.fillStyle = "#171A23";
  ctx.beginPath(); ctx.arc(0, 0, 72, 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = "#E2E8F0";
  ctx.lineWidth = 3.5;
  ctx.stroke();
  // Clean vector person silhouette inside avatar node
  ctx.fillStyle = "#F8FAFC";
  ctx.beginPath(); ctx.arc(0, -14, 18, 0, Math.PI * 2); ctx.fill();
  ctx.beginPath(); ctx.arc(0, 32, 30, Math.PI, 0); ctx.fill();
  ctx.restore();

  // Radiating dark pill labels
  const cleanTags = (tags && tags.length ? tags : ["clarity", "momentum"]).slice(0, 2);
  cleanTags.forEach((tg, i) => {
    const t0 = 0.34 + i * 0.32;
    if (lt < t0) return;
    const pu = EASING.springPop(Math.min(1, (lt - t0) / 0.28));
    const px = i === 0 ? width * 0.24 : width * 0.76;
    const py = height * 0.48;
    const pw = 290, ph = 66;
    ctx.save();
    ctx.translate(px, py);
    ctx.scale(0.86 + 0.14 * pu, 0.86 + 0.14 * pu);
    ctx.fillStyle = "#1A1E29";
    roundRect(ctx, -pw / 2, -ph / 2, pw, ph, 16);
    ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,0.18)";
    ctx.lineWidth = 1.5;
    ctx.stroke();
    ctx.font = `700 28px ${sansFamily}`;
    ctx.fillStyle = "#F8FAFC";
    ctx.fillText(String(tg).slice(0, 16), 0, 2);
    ctx.restore();
  });

  // Bottom 4-segment story progress bar
  const segW = 140, gap = 18;
  const totalW = segW * 4 + gap * 3;
  const sx0 = (width - totalW) / 2;
  const sy = height * 0.84;
  const activeProg = (lt / dur) * 4;
  for (let i = 0; i < 4; i++) {
    ctx.fillStyle = "rgba(255,255,255,0.18)";
    roundRect(ctx, sx0 + i * (segW + gap), sy, segW, 7, 3.5);
    ctx.fill();
    const fillFrac = Math.max(0, Math.min(1, activeProg - i));
    if (fillFrac > 0) {
      ctx.fillStyle = "#F8FAFC";
      roundRect(ctx, sx0 + i * (segW + gap), sy, segW * fillFrac, 7, 3.5);
      ctx.fill();
    }
  }
  ctx.restore();
}

/**
 * 16. Spotlight Polarity Flip Behind Rotoscoped Speaker (cobalt | cream_blob | obsidian)
 */
export function renderSpotlightStickerPolarity(ctx, t, cfg) {
  const {
    word = "BRAIN",
    kicker = "a billionaire",
    variant = "cream_blob", // "cobalt" | "cream_blob" | "obsidian"
    startT = 0,
    endT = 2.3,
    width = 1080,
    height = 1920,
    yRatio = 0.24,
    sansFamily = "'Inter Tight', sans-serif",
    serifFamily = "'Playfair Display', Georgia, serif",
  } = cfg;

  if (t < startT || t > endT) return;
  const lt = t - startT;
  const u = EASING.expoOut(lt / 0.25);
  const blur = velocityBlurPx(lt, 0.22, 10);

  ctx.save();
  if (variant === "cream_blob") {
    ctx.fillStyle = "#F5F2EA";
    ctx.fillRect(0, 0, width, height);
    // Bold electric-blue organic corner accent
    ctx.fillStyle = "#1D4ED8";
    ctx.beginPath();
    ctx.ellipse(width * 0.16, height * 0.78, width * 0.34, height * 0.22, -0.35, 0, Math.PI * 2);
    ctx.fill();
  } else if (variant === "cobalt") {
    const g = ctx.createRadialGradient(width * 0.5, height * 0.4, 80, width * 0.5, height * 0.45, height * 0.7);
    g.addColorStop(0, "#2563EB");
    g.addColorStop(1, "#091540");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, width, height);
  } else {
    ctx.fillStyle = "#08090D";
    ctx.fillRect(0, 0, width, height);
  }

  const ink = variant === "cream_blob" ? "#11131A" : "#FFFFFF";
  const yC = Math.round(height * yRatio);
  if (kicker) {
    ctx.font = `italic 700 ${Math.round(width * 0.044)}px ${serifFamily}`;
    ctx.fillStyle = ink;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(kicker, width / 2, yC - width * 0.12);
  }

  const txt = String(word).toUpperCase().slice(0, 11);
  let fs = Math.round(width * 0.22);
  ctx.font = `900 ${fs}px ${sansFamily}`;
  while (ctx.measureText(txt).width > width * 0.90 && fs > 72) {
    fs -= 6;
    ctx.font = `900 ${fs}px ${sansFamily}`;
  }
  ctx.save();
  ctx.translate(width / 2, yC + (1 - u) * 38);
  if (blur > 0.6) ctx.filter = `blur(${blur.toFixed(1)}px)`;
  ctx.fillStyle = ink;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(txt, 0, 0);
  ctx.restore();
  ctx.restore();
}

/**
 * 17. Velvet Luminous Golden Orb Cutaway with Minimal Floating Callouts
 */
export function renderVelvetGlassOrb(ctx, t, cfg) {
  const {
    word = "limits",
    kicker = "they see no",
    tags = ["no limits", "no walls"],
    startT = 0,
    endT = 2.4,
    width = 1080,
    height = 1920,
    sansFamily = "'Inter Tight', sans-serif",
  } = cfg;

  if (t < startT || t > endT) return;
  const lt = t - startT;
  const dur = Math.max(0.5, endT - startT);

  ctx.save();
  const bg = ctx.createRadialGradient(width / 2, height * 0.42, 60, width / 2, height * 0.46, height * 0.68);
  bg.addColorStop(0, "#6E5221");
  bg.addColorStop(0.45, "#2C1E0B");
  bg.addColorStop(1, "#0B0804");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, width, height);

  // Luminous golden 3D-shaded sphere
  const orbU = EASING.springPop(Math.min(1, lt / 0.42));
  const floatY = Math.sin(lt * 2.4) * 14;
  const orbR = Math.round(width * 0.165);
  const ocx = width / 2, ocy = height * 0.42 + floatY;
  ctx.save();
  ctx.translate(ocx, ocy);
  ctx.scale(orbU, orbU);
  const halo = ctx.createRadialGradient(0, 0, orbR * 0.4, 0, 0, orbR * 2.2);
  halo.addColorStop(0, "rgba(250, 204, 21, 0.42)");
  halo.addColorStop(1, "rgba(250, 204, 21, 0)");
  ctx.fillStyle = halo;
  ctx.beginPath(); ctx.arc(0, 0, orbR * 2.2, 0, Math.PI * 2); ctx.fill();

  const sph = ctx.createRadialGradient(-orbR * 0.28, -orbR * 0.30, orbR * 0.08, 0, 0, orbR);
  sph.addColorStop(0, "#FEF3C7");
  sph.addColorStop(0.45, "#EAB308");
  sph.addColorStop(1, "#854D0E");
  ctx.fillStyle = sph;
  ctx.beginPath(); ctx.arc(0, 0, orbR, 0, Math.PI * 2); ctx.fill();
  ctx.restore();

  // Minimal floating glass tags around orb
  const cleanTags = (tags && tags.length ? tags : ["no limits", "no walls"]).slice(0, 2);
  cleanTags.forEach((tg, i) => {
    const t0 = 0.28 + i * 0.36;
    if (lt < t0) return;
    const pu = EASING.springPop(Math.min(1, (lt - t0) / 0.26));
    const tx = i === 0 ? width * 0.74 : width * 0.56;
    const ty = i === 0 ? height * 0.34 : height * 0.56;
    const pw = 230, ph = 54;
    ctx.save();
    ctx.translate(tx, ty);
    ctx.scale(0.86 + 0.14 * pu, 0.86 + 0.14 * pu);
    ctx.fillStyle = "rgba(255,255,255,0.16)";
    roundRect(ctx, -pw / 2, -ph / 2, pw, ph, 14);
    ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,0.28)";
    ctx.lineWidth = 1.5;
    ctx.stroke();
    ctx.font = `700 24px ${sansFamily}`;
    ctx.fillStyle = "#FEF9C3";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(String(tg).slice(0, 16), 0, 1);
    ctx.restore();
  });

  // Lower bold lowercase word + caption
  const tu = EASING.expoOut(lt / 0.30);
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = `900 ${Math.round(width * 0.11)}px ${sansFamily}`;
  ctx.fillStyle = "#F7F5EE";
  ctx.fillText(String(word).toLowerCase().slice(0, 14), width / 2, height * 0.78 + (1 - tu) * 24);
  ctx.font = `600 32px ${sansFamily}`;
  ctx.fillStyle = "rgba(254, 243, 199, 0.72)";
  ctx.fillText(String(kicker).toLowerCase(), width / 2, height * 0.835);
  ctx.restore();
}
