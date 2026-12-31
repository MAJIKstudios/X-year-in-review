
import React from "react";
import { interpolate, spring } from "remotion";
import { BLUE, BLUE_BRIGHT, CYAN, DISPLAY, MONO, MUTED, SANS, WHITE, FPS, T, BLACK } from "./theme";
import { Clock, clamp01, easeOutExpo, lerp, rand } from "./timing";

export type Fmt = "vertical" | "square";

export const useSnap = (frame: number, startFrame: number, cfg?: { damping?: number; stiffness?: number; mass?: number }) =>
  spring({
    frame: frame - startFrame,
    fps: FPS,
    config: { damping: cfg?.damping ?? 14, stiffness: cfg?.stiffness ?? 220, mass: cfg?.mass ?? 0.7 },
  });

/** spring progress that is exactly 0 before start */
export const snap = (frame: number, startFrame: number, damping = 14, stiffness = 220) => {
  if (frame < startFrame) return 0;
  return spring({ frame: frame - startFrame, fps: FPS, config: { damping, stiffness, mass: 0.7 } });
};

export const fadeIn = (frame: number, start: number, len = 4) => clamp01((frame - start) / len);

// ---------------------------------------------------------------- background layers
export const GridFloor: React.FC<{ frame: number; w: number; h: number; clock: Clock; intensity?: number }> = ({ frame, w, h, clock, intensity = 1 }) => {
  const beat = clock.beatAt(frame);
  const pulse = Math.pow(1 - clock.beatPhase(frame), 3);
  const horizon = h * 0.62;
  const lines = 14;
  const scroll = (beat * 0.25) % 1;
  const rows: React.ReactNode[] = [];
  for (let i = 0; i < lines; i++) {
    const t = (i + scroll) / lines;
    const y = horizon + Math.pow(t, 2.2) * (h - horizon);
    rows.push(<line key={i} x1={0} x2={w} y1={y} y2={y} stroke={BLUE} strokeOpacity={(0.10 + 0.16 * t) * intensity + 0.08 * pulse} strokeWidth={1.5} />);
  }
  const cols: React.ReactNode[] = [];
  for (let i = -10; i <= 10; i++) {
    const xb = w / 2 + i * (w / 7);
    cols.push(<line key={i} x1={w / 2 + i * 18} y1={horizon} x2={xb} y2={h} stroke={BLUE} strokeOpacity={0.14 * intensity} strokeWidth={1.5} />);
  }
  return (
    <svg width={w} height={h} style={{ position: "absolute", inset: 0 }}>
      <defs>
        <linearGradient id="hz" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={BLUE} stopOpacity="0" />
          <stop offset="1" stopColor={BLUE} stopOpacity={0.16 * intensity} />
        </linearGradient>
      </defs>
      <rect x={0} y={horizon} width={w} height={h - horizon} fill="url(#hz)" opacity={0.5} />
      {rows}
      {cols}
    </svg>
  );
};

export const Particles: React.FC<{ frame: number; w: number; h: number; n?: number }> = ({ frame, w, h, n = 46 }) => {
  const dots: React.ReactNode[] = [];
  for (let i = 0; i < n; i++) {
    const x = rand(i) * w;
    const speed = 0.6 + rand(i + 50) * 1.6;
    const y = ((rand(i + 99) * h - frame * speed) % h + h) % h;
    const s = 2 + rand(i + 7) * 4;
    const cyan = rand(i + 3) > 0.85;
    dots.push(
      <div key={i} style={{ position: "absolute", left: x, top: y, width: s, height: s, borderRadius: s, background: cyan ? CYAN : BLUE_BRIGHT, opacity: 0.25 + rand(i + 11) * 0.4 }} />
    );
  }
  return <div style={{ position: "absolute", inset: 0 }}>{dots}</div>;
};

export const Rings: React.FC<{ frame: number; cx: number; cy: number; clock: Clock; base?: number; color?: string }> = ({ frame, cx, cy, clock, base = 260, color = BLUE }) => {
  const beat = clock.beatAt(frame);
  const pulse = Math.pow(1 - clock.beatPhase(frame), 2.5);
  return (
    <svg width="100%" height="100%" style={{ position: "absolute", inset: 0, overflow: "visible" }}>
      {[0, 1, 2, 3].map((i) => {
        const r = base + i * 110 + pulse * 26 + ((beat * 6) % 110);
        return <circle key={i} cx={cx} cy={cy} r={r} fill="none" stroke={i === 3 ? CYAN : color} strokeOpacity={0.28 - i * 0.05 + pulse * 0.12} strokeWidth={i === 0 ? 3 : 2} strokeDasharray={i % 2 ? "18 22" : undefined} transform={`rotate(${beat * (i % 2 ? -4 : 3)} ${cx} ${cy})`} />;
      })}
    </svg>
  );
};

export const HollowText: React.FC<{
  text: string; frame: number; size: number; x?: number; y: number; w: number;
  drift?: number; opacity?: number; color?: string; rotate?: number; stroke?: number;
}> = ({ text, frame, size, y, w, drift = 0.6, opacity = 0.34, color = BLUE_BRIGHT, rotate = 0, stroke = 3 }) => {
  const dx = -frame * drift;
  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        top: y,
        width: w,
        transform: `translateX(${dx % (size * 0.7)}px) rotate(${rotate}deg)`,
        fontFamily: DISPLAY,
        fontSize: size,
        lineHeight: 0.9,
        whiteSpace: "nowrap",
        color: "transparent",
        WebkitTextStroke: `${stroke}px ${color}`,
        opacity,
        letterSpacing: 4,
        textAlign: "center",
      }}
    >
      {text}&nbsp;&nbsp;{text}
    </div>
  );
};

export const Marquee: React.FC<{
  items: string[]; frame: number; y: number; w: number; speed?: number; size?: number;
  color?: string; bg?: string; reverse?: boolean; opacity?: number; tilt?: number;
}> = ({ items, frame, y, w, speed = 5, size = 34, color = BLUE_BRIGHT, bg = `${T("deep", 0.85, "8,18,44")}`, reverse = false, opacity = 1, tilt = 0 }) => {
  if (!items.length) return null;
  const text = items.join("   ///   ") + "   ///   ";
  const shift = (frame * speed) % 4000;
  return (
    <div style={{ position: "absolute", left: -40, top: y, width: w + 80, height: size * 1.9, overflow: "hidden", background: bg, borderTop: `2px solid ${BLUE}`, borderBottom: `2px solid ${BLUE}`, opacity, transform: `rotate(${tilt}deg)`, display: "flex", alignItems: "center" }}>
      <div style={{ whiteSpace: "nowrap", fontFamily: MONO, fontWeight: 700, fontSize: size, color, letterSpacing: 2, fontVariantNumeric: "slashed-zero", fontFeatureSettings: "\"zero\" 1", transform: `translateX(${reverse ? shift - 4000 : -shift}px)` }}>
        {text.repeat(12)}
      </div>
    </div>
  );
};

export const Brackets: React.FC<{ x: number; y: number; w: number; h: number; p: number; color?: string; len?: number; thick?: number }> = ({ x, y, w, h, p, color = CYAN, len = 46, thick = 6 }) => {
  const e = easeOutExpo(p);
  const l = len * e;
  const o = clamp01(p * 2);
  const c = (sx: number, sy: number, dx: number, dy: number, key: string) => (
    <g key={key} opacity={o}>
      <line x1={sx} y1={sy} x2={sx + dx * l} y2={sy} stroke={color} strokeWidth={thick} />
      <line x1={sx} y1={sy} x2={sx} y2={sy + dy * l} stroke={color} strokeWidth={thick} />
    </g>
  );
  return (
    <svg style={{ position: "absolute", left: x, top: y, overflow: "visible" }} width={w} height={h}>
      {c(0, 0, 1, 1, "tl")}
      {c(w, 0, -1, 1, "tr")}
      {c(0, h, 1, -1, "bl")}
      {c(w, h, -1, -1, "br")}
    </svg>
  );
};

export const Header: React.FC<{ frame: number; w: number; fmt: Fmt; handle: string; year: number | string; index: number; total: number; clock: Clock; sceneStart: number }> = ({ frame, w, fmt, handle, year, index, total, clock, sceneStart }) => {
  const p = snap(frame, sceneStart + 1, 16, 200);
  const top = fmt === "vertical" ? 156 : 52;
  const inset = fmt === "vertical" ? 68 : 56;
  return (
    <div style={{ position: "absolute", left: inset, right: inset, top, display: "flex", justifyContent: "space-between", alignItems: "center", fontFamily: MONO, fontSize: fmt === "vertical" ? 34 : 26, color: MUTED, letterSpacing: 3, opacity: p, transform: `translateY(${(1 - p) * -30}px)` }}>
      <div>
        <span style={{ color: WHITE }}>{year}</span> <span style={{ color: BLUE }}>//</span> <span>{handle}</span>
      </div>
      <div style={{ color: CYAN }}>
        {String(index + 1).padStart(2, "0")} <span style={{ color: MUTED }}>/ {String(total).padStart(2, "0")}</span>
      </div>
    </div>
  );
};

export const Progress: React.FC<{ frame: number; w: number; h: number; fmt: Fmt; clock: Clock; hasWordmark?: boolean }> = ({ frame, w, h, fmt, clock, hasWordmark = false }) => {
  const y = h - (fmt === "vertical" ? 128 : 112);
  const bars = Math.max(1, Math.min(80, clock.bm.bars));
  const barLen = clock.barPeriod * FPS;
  const cur = (frame / Math.max(1, clock.totalFrames)) * bars;
  const gap = 6;
  const x0 = fmt === "vertical" ? 68 : 56;
  const rightPad = hasWordmark ? (fmt === "vertical" ? 68 : 56) : x0;
  const bw = (w - x0 - rightPad - gap * (bars - 1)) / bars;
  return (
    <div style={{ position: "absolute", left: x0, top: y, display: "flex", gap }}>
      {Array.from({ length: bars }, (_, i) => {
        const fill = clamp01(cur - i);
        return (
          <div key={i} style={{ width: bw, height: 8, background: `${T("primary", 0.18, "47,123,255")}`, position: "relative" }}>
            <div style={{ position: "absolute", left: 0, top: 0, bottom: 0, width: `${fill * 100}%`, background: i % 4 === 3 ? CYAN : BLUE_BRIGHT }} />
          </div>
        );
      })}
    </div>
  );
};

export const Kicker: React.FC<{ frame: number; start: number; index: string; label: string; x: number; y: number; size?: number }> = ({ frame, start, index, label, x, y, size = 36 }) => {
  const p = snap(frame, start, 15, 240);
  const line = easeOutExpo((frame - start - 2) / 8);
  return (
    <div style={{ position: "absolute", left: x, top: y, opacity: clamp01(p * 1.5), transform: `translateX(${(1 - p) * -80}px)` }}>
      <div style={{ fontFamily: MONO, fontWeight: 700, fontSize: size, letterSpacing: 5, color: CYAN, lineHeight: 1 }}>
        {index} <span style={{ color: BLUE }}>//</span> <span style={{ color: WHITE }}>{label}</span>
      </div>
      <div style={{ marginTop: 10, height: 5, width: 220 * clamp01(line), background: CYAN }} />
    </div>
  );
};

export const Title: React.FC<{ frame: number; start: number; text: string; x: number; y: number; size: number; w: number; color?: string; align?: "left" | "center"; glow?: boolean }> = ({ frame, start, text, x, y, size, w, color = WHITE, align = "left", glow = true }) => {
  const p = snap(frame, start, 13, 240);
  const sc = lerp(1.35, 1, Math.min(p, 1.08));
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, textAlign: align, fontFamily: DISPLAY, fontSize: size, lineHeight: 0.95, color, opacity: clamp01(p * 2), transform: `translateY(${(1 - p) * 60}px) scale(${sc})`, transformOrigin: align === "center" ? "50% 50%" : "0% 50%", textShadow: glow ? `0 0 40px ${T("primary", 0.55, "47,123,255")}` : undefined, letterSpacing: 1 }}>
      {text}
    </div>
  );
};

/** Beat-stepped counter: value jumps on each beat and lands exactly on target at landBeat. */
export const stepped = (frame: number, clock: Clock, startBeat: number, landBeat: number, target: number) => {
  const b = Math.floor(clock.beatAt(frame) + 1e-6);
  if (b < startBeat) return 0;
  if (b >= landBeat) return target;
  const steps = landBeat - startBeat;
  const k = b - startBeat + 1;
  const t = k / (steps + 1);
  return target * easeOutExpo(t * 1.15) * (k / steps) ** 0 + target * (1 - Math.pow(1 - t, 2.2)) * 0 + target * t;
};

export const steppedValue = (frame: number, clock: Clock, startBeat: number, landBeat: number, target: number) => {
  const b = Math.floor(clock.beatAt(frame) + 1e-6);
  if (b < startBeat) return 0;
  if (b >= landBeat) return target;
  const steps = landBeat - startBeat;
  const k = b - startBeat + 1; // 1..steps
  const fracs = [0.18, 0.37, 0.55, 0.71, 0.84, 0.93, 0.97];
  const idx = Math.min(k - 1, fracs.length - 1);
  const f = steps <= 1 ? 0.6 : k >= steps ? fracs[Math.min(steps - 1, fracs.length - 1)] : fracs[Math.round((idx / Math.max(1, steps - 1)) * (fracs.length - 1))];
  return target * f;
};

export const fmtInt = (n: number) => Math.round(n || 0).toLocaleString("en-US");
export const fmtCompact = (n: number): string => {
  const v = Math.max(0, n || 0);
  for (const [div, suffix] of [[1e9, "B"], [1e6, "M"], [1e3, "K"]] as [number, string][]) {
    if (v >= div) return (Math.floor((v / div) * 10 + 1e-8) / 10).toFixed(1).replace(/\.0$/, "") + suffix;
  }
  return String(Math.floor(v));
};

export { interpolate };
