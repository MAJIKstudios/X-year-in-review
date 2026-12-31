
import React from "react";
import { Img, staticFile } from "remotion";
import { BLACK, BLUE, BLUE_BRIGHT, BLUE_DEEP, CARD_BG, CYAN, DISPLAY, FPS, MONO, MUTED, SANS, WHITE, SILVER, MONTAGE_COLORS, ON_ACCENT, T } from "./theme";
import { C } from "./copy";
import { Clock, clamp01, easeOutBack, easeOutExpo, lerp, rand } from "./timing";
import { Brackets, Fmt, HollowText, Kicker, Marquee, Rings, Title, fmtCompact, fmtInt, snap, steppedValue } from "./components";

export type Stats = any;
export type SceneProps = {
  frame: number; // absolute frame
  start: number; // scene start frame
  sb: number; // scene start beat index
  w: number;
  h: number;
  fmt: Fmt;
  clock: Clock;
  stats: Stats;
  wordmark?: string | null;
};

const local = (p: SceneProps) => p.frame - p.start;
const beatFrame = (p: SceneProps, beatOffset: number) => p.clock.beatToFrame(p.sb + beatOffset);

const MONTHS_FULL: Record<string, string> = { Jan: "JANUARY", Feb: "FEBRUARY", Mar: "MARCH", Apr: "APRIL", May: "MAY", Jun: "JUNE", Jul: "JULY", Aug: "AUGUST", Sep: "SEPTEMBER", Oct: "OCTOBER", Nov: "NOVEMBER", Dec: "DECEMBER" };

const fit = (text: string, size: number, width: number, ratio: number) =>
  text ? Math.min(size, Math.floor(width / (Array.from(String(text)).length * ratio))) : size;

const peakHourLabel = (r: any) => {
  const peak = r?.busiest_hour ?? r?.busiest_hour_ct;
  if (!peak?.label) return "";
  return [peak.label, peak.timezone_label ?? ""].filter(Boolean).join(" ");
};

const cleanPostExcerpt = (raw: string): string => {
  const text = String(raw ?? "").trim().replace(/\s+/g, " ");
  if (!text) return "";
  if (/(?:…|\.\.\.)$/.test(text)) {
    const stripped = text.replace(/(?:…|\.\.\.)$/, "").trim();
    const lastSent = Math.max(stripped.lastIndexOf(". "), stripped.lastIndexOf("! "), stripped.lastIndexOf("? "), stripped.endsWith(".") ? stripped.length - 1 : -1);
    if (lastSent >= stripped.length * 0.4) {
      return stripped.slice(0, lastSent + 1).trim();
    }
    const lastSpace = stripped.lastIndexOf(" ");
    if (lastSpace > 0) return stripped.slice(0, lastSpace).replace(/[,;:\-]+$/, "").trim();
    return stripped;
  }
  return text;
};

// ============================================================ 1 INTRO
export const Intro: React.FC<SceneProps> = (p) => {
  const { frame, w, h, fmt, stats, clock } = p;
  const v = fmt === "vertical";
  const cx = w / 2;
  const year = String(stats.brand?.year ?? "");
  const handle = stats.brand?.handle ?? "";
  const b = (k: number) => beatFrame(p, k);
  const yp = snap(frame, b(0), 11, 260);
  const yScale = lerp(2.4, 1, Math.min(yp, 1.05));
  const bp = clamp01((frame - b(2)) / 8);
  const hp = snap(frame, b(4), 13, 230);
  const wp = snap(frame, b(6), 12, 240);
  const teasers: string[] = stats.copy?.intro_teasers ?? [];
  const tb = Math.floor(clock.beatAt(frame) + 1e-6) - (p.sb + 8);
  const teaser = tb >= 0 && tb < 4 && teasers.length ? teasers[tb % teasers.length] : null;
  const tpop = snap(frame, b(8 + Math.max(0, tb)), 12, 260);
  const words: string[] = stats.copy?.intro_words ?? ["READY", "FOR", "YOUR", "YEAR?"];
  const wb = Math.floor(clock.beatAt(frame) + 1e-6) - (p.sb + 12);
  const countLabels: string[] = stats.copy?.countdown?.length === 4 ? stats.copy.countdown : ["03", "02", "01", "GO!"];
  const cb = Math.floor(clock.beatAt(frame) + 1e-6) - (p.sb + 12);
  const showCount = frame >= b(12);
  const cp = snap(frame, b(12 + Math.max(0, cb)), 10, 280);
  const yearSize = v ? 560 : 330;
  const cy = v ? h * 0.36 : h * 0.20;
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <HollowText text={C("intro_background")} frame={frame} size={v ? 420 : 320} y={v ? h * 0.12 : 20} w={w} opacity={0.2} drift={0.9} />
      <Rings frame={frame} cx={cx} cy={cy + yearSize * 0.45} clock={clock} base={v ? 380 : 300} />
      {!showCount && (
        <>
          <div style={{ position: "absolute", left: 0, top: cy, width: w, textAlign: "center", fontFamily: DISPLAY, fontSize: yearSize, lineHeight: 0.9, color: WHITE, opacity: clamp01(yp * 2), transform: `scale(${yScale})`, textShadow: `0 0 60px ${T("primary", 0.7, "47,123,255")}` }}>{year}</div>
          <Brackets x={cx - (v ? 440 : 340)} y={cy - 30} w={v ? 880 : 680} h={yearSize + 50} p={bp} />
          <div style={{ position: "absolute", left: 0, top: cy + yearSize + (v ? 70 : 48), width: w, textAlign: "center", fontFamily: MONO, fontWeight: 700, fontSize: fit(handle, v ? 64 : 46, w - 100, 0.67), letterSpacing: 6, color: BLUE_BRIGHT, opacity: clamp01(hp * 2), transform: `translateY(${(1 - hp) * 60}px)` }}>{handle}</div>
          <div style={{ position: "absolute", left: 0, top: cy + yearSize + (v ? 190 : 122), width: w, textAlign: "center", fontFamily: DISPLAY, fontSize: v ? 150 : 96, color: CYAN, opacity: clamp01(wp * 2), transform: `scale(${lerp(1.6, 1, Math.min(wp, 1.05))})`, letterSpacing: 4 }}>{C("intro_kicker")}</div>
          {teaser && (
            <div style={{ position: "absolute", left: 0, top: cy + yearSize + (v ? 420 : 244), width: w, display: "flex", justifyContent: "center" }}>
              <div style={{ padding: v ? "22px 54px" : "12px 38px", border: `4px solid ${BLUE_BRIGHT}`, background: `${T("deep", 0.9, "10,24,60")}`, fontFamily: DISPLAY, fontSize: v ? 92 : 60, color: WHITE, transform: `scale(${lerp(1.4, 1, Math.min(tpop, 1.05))})`, opacity: clamp01(tpop * 2), boxShadow: `0 0 50px ${T("primary", 0.45, "47,123,255")}` }}>{teaser}</div>
            </div>
          )}
        </>
      )}
      {showCount && (
        <>
          <div style={{ position: "absolute", left: 0, top: v ? h * 0.2 : h * 0.14, width: w, textAlign: "center", fontFamily: DISPLAY, fontSize: v ? 150 : 110, color: BLUE_BRIGHT, letterSpacing: 6, opacity: clamp01(cp * 2), transform: `translateY(${(1 - cp) * -40}px)` }}>{words[Math.max(0, Math.min(words.length - 1, wb))]}</div>
          <div style={{ position: "absolute", left: 0, top: v ? h * 0.33 : h * 0.28, width: w, textAlign: "center", fontFamily: DISPLAY, fontSize: v ? 620 : 440, lineHeight: 1, color: cb >= 3 ? CYAN : WHITE, transform: `scale(${lerp(1.8, 1, Math.min(cp, 1.05))})`, opacity: clamp01(cp * 2.5), textShadow: `0 0 80px ${T("accent", 0.45, "0,229,255")}` }}>{countLabels[Math.max(0, Math.min(3, cb))]}</div>
        </>
      )}
      <Marquee items={stats.copy?.marquee ?? []} frame={frame} y={h - (v ? 300 : 150)} w={w} speed={7} size={v ? 36 : 30} />
    </div>
  );
};

// ============================================================ 2 HERO (DROP)
const StatTile: React.FC<{ frame: number; start: number; value: string; label: string; x: number; y: number; w: number; h: number; accent?: boolean; v: boolean }> = ({ frame, start, value, label, x, y, w, h, accent, v }) => {
  const p = snap(frame, start, 12, 250);
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, height: h, background: accent ? `${T("deepaccent", 0.55, "0,80,110")}` : CARD_BG, border: `3px solid ${accent ? CYAN : BLUE}`, opacity: clamp01(p * 2), transform: `translateY(${(1 - p) * 120}px) scale(${lerp(0.8, 1, Math.min(p, 1.06))})`, display: "flex", flexDirection: "column", justifyContent: "center", paddingLeft: v ? 40 : 34, boxSizing: "border-box" }}>
      <div style={{ position: "absolute", left: 0, top: 0, bottom: 0, width: 12, background: accent ? CYAN : BLUE_BRIGHT }} />
      <div style={{ fontFamily: DISPLAY, fontSize: v ? 118 : 96, color: WHITE, lineHeight: 1 }}>{value}</div>
      <div style={{ fontFamily: MONO, fontWeight: 700, fontSize: v ? 34 : 30, color: accent ? CYAN : BLUE_BRIGHT, letterSpacing: 4, marginTop: 8 }}>{label}</div>
    </div>
  );
};

export const Hero: React.FC<SceneProps> = (p) => {
  const { frame, w, h, fmt, stats, clock } = p;
  const v = fmt === "vertical";
  const a = stats.analytics ?? {};
  const t = stats.totals ?? {};
  const target = a.impressions ?? 0;
  const val = steppedValue(frame, clock, p.sb - 4, p.sb, target);
  const landed = Math.floor(clock.beatAt(frame) + 1e-6) >= p.sb;
  const display = a.impressions == null ? "" : landed ? (a.impressions_display ?? fmtCompact(target)) : fmtCompact(val);
  const landF = p.start;
  const punch = frame >= landF ? 1 + 0.26 * Math.cos(clamp01((frame - landF) / 10) * Math.PI * 1.5) * (1 - clamp01((frame - landF) / 10)) : 1;
  const hp = 1;
  const capP = snap(frame, landF + 1, 12, 240);
  const numSize = v ? 236 : 196;
  const top = v ? 360 : 130;
  const tiles: { value: string; label: string }[] = (stats.copy?.hero_tiles ?? [
    { value: a.engagements_display ?? "", label: C("engagements") },
    { value: a.likes_display ?? "", label: C("likes") },
    { value: a.replies_received_display ?? "", label: C("replies_received") },
    { value: a.reposts_display ?? String(a.reposts ?? ""), label: C("reposts") },
  ]).filter((t: any) => t.value !== "" && t.value != null).slice(0, 4);
  const tileW = v ? 460 : 440;
  const tileH = v ? 210 : 150;
  const gap = 28;
  const gridX = (w - tileW * 2 - gap) / 2;
  const gridY = v ? 1140 : 560;
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <HollowText text={C("hero_background")} frame={frame} size={v ? 300 : 240} y={v ? 1180 : 760} w={w} opacity={0.2} drift={1.2} />
      <div style={{ position: "absolute", left: 0, top: top, width: w, textAlign: "center", fontFamily: MONO, fontWeight: 700, fontSize: v ? 52 : 42, letterSpacing: 10, color: CYAN, opacity: clamp01(hp * 2), transform: `translateY(${(1 - hp) * -40}px)` }}>{C("hero_template", { label: C("hero_label").toUpperCase(), year: stats.brand?.year ?? "" })}</div>
      <div style={{ position: "absolute", left: 0, top: top + (v ? 90 : 60), width: w, textAlign: "center", fontFamily: DISPLAY, fontSize: fit(display, numSize, w - 100, 0.55), lineHeight: 1, color: WHITE, transform: `scale(${lerp(0.6, 1, Math.min(hp, 1.05)) * punch})`, opacity: clamp01(hp * 2), textShadow: landed ? `0 0 90px ${T("accent", 0.55, "0,229,255")}, 0 0 30px ${T("primary", 0.8, "47,123,255")}` : `0 0 50px ${T("primary", 0.7, "47,123,255")}` }}>{display}</div>
      {stats.copy?.hero_caption ? <div style={{ position: "absolute", left: 0, top: top + (v ? 90 : 60) + numSize + (v ? 30 : 16), width: w, display: "flex", justifyContent: "center" }}>
        <div style={{ padding: v ? "16px 46px" : "10px 36px", background: CYAN, color: ON_ACCENT, fontFamily: DISPLAY, fontSize: v ? 64 : 52, letterSpacing: 2, whiteSpace: "nowrap", opacity: clamp01(capP * 2), transform: `scale(${lerp(1.5, 1, Math.min(capP, 1.06))}) rotate(${(1 - capP) * -4}deg)` }}>{stats.copy?.hero_caption ?? ""}</div>
      </div> : null}
      {tiles.map((tl, i) => {
        const col = i % 2, row = Math.floor(i / 2);
        return <StatTile key={i} frame={frame} start={beatFrame(p, 8 + i)} value={tl.value} label={tl.label} x={gridX + col * (tileW + gap)} y={gridY + row * (tileH + gap)} w={tileW} h={tileH} accent={i === 0} v={v} />;
      })}
      <Marquee items={stats.copy?.marquee ?? []} frame={frame} y={h - (v ? 300 : 150)} w={w} speed={8} size={v ? 36 : 30} reverse />
    </div>
  );
};

// ============================================================ 3 BIG NUMBERS
export const BigNumbers: React.FC<SceneProps> = (p) => {
  const { frame, w, h, fmt, stats } = p;
  const v = fmt === "vertical";
  const a = stats.analytics ?? {};
  const bd = a.chart_notes?.biggest_impression_day ?? {};
  const cards: any[] = (stats.copy?.highlights ?? [
    { value: bd.display ?? "", label: C("biggest_day"), sub: bd.when ? C("impressions") + " · " + String(bd.when).toUpperCase() : "", accent: true },
    { value: a.profile_visits_display ?? "", label: C("profile_visits"), sub: C("profile_visits_sub") },
    { value: a.bookmarks_display ?? String(a.bookmarks ?? ""), label: C("bookmarks"), sub: C("bookmarks_sub") },
    { value: a.shares_display ?? String(a.shares ?? ""), label: C("shares"), sub: C("shares_sub") },
  ]).filter((c: any) => c.value !== "" && c.value != null).slice(0, 4);
  const cw = v ? 920 : 450;
  const ch = v ? 270 : 320;
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <HollowText text={C("highlights_background")} frame={frame} size={v ? 700 : 520} y={v ? 900 : 300} w={w} opacity={0.16} drift={0.8} />
      <Kicker frame={frame} start={p.start + 1} index="03" label={C("highlights_kicker")} x={80} y={v ? 250 : 110} />
      <Title frame={frame} start={p.start + 2} text={C("highlights_title")} x={80} y={v ? 330 : 170} size={v ? 128 : 100} w={w - 160} />
      {cards.map((c, i) => {
        const st = beatFrame(p, 3 + i * 2);
        const pr = snap(frame, st, 12, 240);
        const x = v ? (w - cw) / 2 : 70 + (i % 2) * (cw + 40);
        const y = v ? 560 + i * (ch + 30) : 330 + Math.floor(i / 2) * (ch + 30);
        const fromLeft = i % 2 === 0;
        return (
          <div key={i} style={{ position: "absolute", left: x, top: y, width: cw, height: ch, background: c.accent ? `linear-gradient(90deg, ${T("midaccent", 0.75, "0,110,140")}, ${T("deep", 0.95, "8,20,50")})` : CARD_BG, border: "3px solid " + (c.accent ? CYAN : BLUE), opacity: clamp01(pr * 2), transform: "translateX(" + ((1 - pr) * (fromLeft ? -1100 : 1100)) + "px)", overflow: "hidden", display: "flex", alignItems: "center", padding: v ? "0 44px" : "14px 24px", boxSizing: "border-box", gap: v ? 36 : 4, flexDirection: v ? "row" : "column", justifyContent: v ? "flex-start" : "center" }}>
            <div style={{ fontFamily: DISPLAY, fontSize: v ? fit(String(c.value), 160, 340, 0.44) : 128, color: c.accent ? CYAN : WHITE, lineHeight: 1, minWidth: v ? 340 : undefined, flexShrink: 0, textAlign: v ? "center" : undefined, whiteSpace: "nowrap" }}>{c.value}</div>
            <div style={{ textAlign: v ? "left" : "center", minWidth: 0, flex: v ? 1 : undefined }}>
              <div style={{ fontFamily: DISPLAY, fontSize: v ? 70 : 50, color: WHITE, letterSpacing: 1, whiteSpace: "nowrap" }}>{c.label}</div>
              <div style={{ fontFamily: MONO, fontWeight: 700, fontSize: v ? 36 : 26, color: BLUE_BRIGHT, letterSpacing: v ? 1.5 : 1, lineHeight: 1.15, marginTop: 6 }}>{c.sub}</div>
            </div>
          </div>
        );
      })}
    </div>
  );
};

// ============================================================ 4 ACTIVITY
export const Activity: React.FC<SceneProps> = (p) => {
  const { frame, w, h, fmt, stats, clock } = p;
  const v = fmt === "vertical";
  const t = stats.totals ?? {};
  const r = stats.rhythm ?? {};
  const total = t.posts_including_replies ?? 0;
  const val = Math.round(steppedValue(frame, clock, p.sb, p.sb + 5, total));
  const landed = Math.floor(clock.beatAt(frame) + 1e-6) >= p.sb + 5;
  const landF = beatFrame(p, 5);
  const punch = frame >= landF ? 1 + 0.12 * Math.pow(1 - clamp01((frame - landF) / 6), 2) : 1;
  const hp = snap(frame, p.start, 11, 250);
  const bt = t.by_type ?? {};
  const segs = [
    { label: C("replies"), n: bt.reply ?? 0, color: CYAN },
    { label: C("originals"), n: bt.original ?? 0, color: BLUE_BRIGHT },
    { label: C("quotes"), n: bt.quote ?? 0, color: BLUE },
  ];
  const barW = v ? 960 : 960;
  const barX = (w - barW) / 2;
  const barY = v ? 1000 : 560;
  const bp = easeOutExpo((frame - beatFrame(p, 6)) / 12);
  const small: { value: string; label: string; sub?: string }[] = [
    { value: fmtInt(t.active_days ?? 0), label: C("active_days") },
    { value: String(r.longest_streak_days ?? ""), label: C("longest_streak"), sub: streakRange(r.longest_streak_range) },
    { value: fmtInt(r.peak_activity_day?.posts ?? 0), label: C("peak_activity_day") },
  ];
  const sw = v ? 920 : 300;
  const sh = v ? 170 : 230;
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <HollowText text={fmtInt(total)} frame={frame} size={v ? 640 : 460} y={v ? 640 : 300} w={w} opacity={0.18} drift={1.0} />
      <Kicker frame={frame} start={p.start + 1} index="04" label={C("activity_kicker")} x={80} y={v ? 240 : 100} />
      <div style={{ position: "absolute", left: 0, top: v ? 330 : 160, width: w, textAlign: "center", fontFamily: DISPLAY, fontSize: fit(fmtInt(total), v ? 380 : 270, w - 100, 0.55), lineHeight: 1, color: WHITE, opacity: clamp01(hp * 2), transform: `scale(${lerp(0.7, 1, Math.min(hp, 1.05)) * punch})`, textShadow: `0 0 60px ${T("primary", 0.7, "47,123,255")}` }}>{fmtInt(landed ? total : val)}</div>
      <div style={{ position: "absolute", left: 0, top: v ? 740 : 440, width: w, textAlign: "center", fontFamily: DISPLAY, fontSize: v ? 84 : 64, color: BLUE_BRIGHT, letterSpacing: 3, opacity: clamp01(hp * 2) }}>{C("activity_title")}</div>
      <div style={{ position: "absolute", left: barX, top: barY, width: barW, height: v ? 70 : 56, display: "flex", background: `${T("deep", 0.8, "20,30,60")}` }}>
        {segs.map((s, i) => (
          <div key={i} style={{ width: `${(total ? s.n / total : 0) * 100 * bp}%`, background: s.color, height: "100%" }} />
        ))}
      </div>
      <div style={{ position: "absolute", left: barX, top: barY + (v ? 90 : 70), width: barW, display: "flex", justifyContent: "space-between" }}>
        {segs.map((s, i) => {
          const lp = snap(frame, beatFrame(p, 7 + i), 13, 240);
          return (
            <div key={i} style={{ opacity: clamp01(lp * 2), transform: "translateY(" + ((1 - lp) * 30) + "px)", display: "flex", alignItems: "center", gap: 10, whiteSpace: "nowrap" }}>
              <div style={{ width: 22, height: 22, background: s.color, flexShrink: 0 }} />
              <div style={{ fontFamily: MONO, fontWeight: 700, fontSize: v ? 37 : 31, color: WHITE, letterSpacing: 0.5 }}>{fmtInt(s.n)} {s.label}</div>
            </div>
          );
        })}
      </div>
      {small.map((s, i) => {
        const sp = snap(frame, beatFrame(p, 10 + i * 2), 12, 250);
        const x = v ? (w - sw) / 2 : 70 + i * (sw + 20);
        const y = v ? 1230 + i * (sh + 22) : 720;
        return (
          <div key={i} style={{ position: "absolute", left: x, top: y, width: sw, height: sh, background: CARD_BG, border: `3px solid ${BLUE}`, opacity: clamp01(sp * 2), transform: `scale(${lerp(0.7, 1, Math.min(sp, 1.06))})`, display: "flex", flexDirection: v ? "row" : "column", alignItems: "center", justifyContent: v ? "flex-start" : "center", paddingLeft: v ? 50 : 0, gap: v ? 40 : 6, boxSizing: "border-box" }}>
            <div style={{ fontFamily: DISPLAY, fontSize: v ? 120 : 120, color: i === 1 ? CYAN : WHITE, lineHeight: 1, minWidth: v ? 200 : undefined }}>{s.value}</div>
            <div style={{ display: "flex", flexDirection: "column", alignItems: v ? "flex-start" : "center", gap: 6 }}><div style={{ fontFamily: MONO, fontWeight: 700, fontSize: v ? 40 : 28, color: BLUE_BRIGHT, letterSpacing: 3, textAlign: "center" }}>{s.label}</div>{s.sub && <div style={{ fontFamily: MONO, fontWeight: 700, fontSize: v ? 40 : 28, color: CYAN, letterSpacing: 3 }}>{s.sub}</div>}</div>
          </div>
        );
      })}
    </div>
  );
};

const MON = ["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"];
const streakRange = (rg?: string[]) => {
  if (!rg || rg.length < 2) return "";
  const f = (d: string) => { const [, m, dd] = d.split("-").map(Number); return MON[m - 1] + " " + dd; };
  return f(rg[0]) + " – " + f(rg[1]);
};

// ============================================================ 5 MONTHLY
export const Monthly: React.FC<SceneProps> = (p) => {
  const { frame, w, h, fmt, stats } = p;
  const v = fmt === "vertical";
  const months: any[] = stats.rhythm?.monthly ?? [];
  const max = Math.max(1, ...months.map((m) => m.posts));
  const best = stats.rhythm?.busiest_month?.label;
  const chartW = v ? 940 : 960;
  const chartH = v ? 760 : 520;
  const x0 = (w - chartW) / 2;
  const y0 = v ? 560 : 300;
  const gap = v ? 16 : 18;
  const bw = (chartW - gap * 11) / 12;
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <HollowText text={(MONTHS_FULL[best] ?? "").slice(0, 3)} frame={frame} size={v ? 700 : 520} y={v ? 1500 : 640} w={w} opacity={0.2} drift={0.7} />
      <Kicker frame={frame} start={p.start + 1} index="05" label={C("monthly_kicker")} x={80} y={v ? 240 : 100} />
      <Title frame={frame} start={p.start + 2} text={best ? C("monthly_title", { month: MONTHS_FULL[best] ?? best }) : C("monthly_empty_title")} x={80} y={v ? 330 : 160} size={v ? 104 : 92} w={w - 160} />
      {!v && <div style={{ position: "absolute", left: x0, top: 960, fontFamily: MONO, fontWeight: 700, fontSize: v ? 32 : 26, color: MUTED, letterSpacing: 3 }}>{C("monthly_axis")}</div>}
      {months.map((m, i) => {
        const st = beatFrame(p, 1.0 + i * 0.25);
        const pr = frame < st ? 0 : easeOutBack(clamp01((frame - st) / 7), 1.4);
        const rawBh = (m.posts / max) * chartH * pr;
        const bh = pr > 0 ? Math.max(10, rawBh) : 0;
        const isBest = m.label === best;
        const x = x0 + i * (bw + gap);
        const lblOp = clamp01((pr - 0.25) / 0.45);
        return (
          <div key={i}>
            <div style={{ position: "absolute", left: x, top: y0 + chartH - bh, width: bw, height: bh, background: isBest ? `linear-gradient(180deg, ${CYAN}, ${BLUE})` : `linear-gradient(180deg, ${BLUE_BRIGHT}, ${BLUE_DEEP})`, boxShadow: isBest ? `0 0 40px ${T("accent", 0.6, "0,229,255")}` : undefined }} />
            {lblOp > 0 && (
              <div style={{ position: "absolute", left: x - 14, top: y0 + chartH - bh - (v ? 50 : 42), width: bw + 28, textAlign: "center", fontFamily: MONO, fontWeight: 700, fontSize: v ? 32 : 26, color: isBest ? CYAN : WHITE, opacity: lblOp }}>{m.posts}</div>
            )}
            <div style={{ position: "absolute", left: x - 10, top: y0 + chartH + 16, width: bw + 20, textAlign: "center", fontFamily: MONO, fontWeight: 700, fontSize: v ? 30 : 26, color: isBest ? CYAN : MUTED }}>{m.label.toUpperCase()}</div>
          </div>
        );
      })}
      <div style={{ position: "absolute", left: x0, top: y0 + chartH, width: chartW, height: 4, background: BLUE }} />
      {v && (
        <div style={{ position: "absolute", left: 64, top: 1500, width: w - 128, display: "flex", gap: 24 }}>
          {[
            { v: (stats.rhythm?.busiest_weekday?.day ?? "").toUpperCase(), l: C("weekday") },
            { v: peakHourLabel(stats.rhythm), l: C("peak_hour") },
          ].map((c, i) => {
            const sp = snap(frame, beatFrame(p, 6), 12, 240);
            return (
              <div key={i} style={{ flex: "1 1 0", minWidth: 0, overflow: "hidden", height: 220, border: `3px solid ${i ? BLUE : CYAN}`, background: CARD_BG, opacity: clamp01(sp * 2), transform: `translateY(${(1 - sp) * 80}px)`, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
                <div style={{ fontFamily: DISPLAY, fontSize: 96, color: WHITE }}>{c.v}</div>
                <div style={{ fontFamily: MONO, fontWeight: 700, fontSize: 34, color: BLUE_BRIGHT, letterSpacing: 1, whiteSpace: "nowrap" }}>{c.l}</div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

// ============================================================ 6 THEMES
export const Themes: React.FC<SceneProps> = (p) => {
  const { frame, w, h, fmt, stats, clock } = p;
  const v = fmt === "vertical";
  const themes: any[] = (stats.themes ?? []).slice(0, 5);
  const max = Math.max(1, ...themes.map((t) => t.posts));
  const beat = Math.floor(clock.beatAt(frame) + 1e-6) - p.sb;
  const rowH = v ? 200 : 120;
  const x0 = 80;
  const y0 = v ? 560 : 300;
  const fullW = w - 160;
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <HollowText text={C("themes_background")} frame={frame} size={v ? 520 : 380} y={v ? 1000 : 420} w={w} opacity={0.16} drift={0.9} />
      <Kicker frame={frame} start={p.start + 1} index="06" label={C("themes_kicker")} x={80} y={v ? 240 : 100} />
      <Title frame={frame} start={p.start + 2} text={themes[0]?.name ? C("themes_title", { theme: String(themes[0].name).toUpperCase() }) : C("themes_empty_title")} x={80} y={v ? 330 : 160} size={v ? 112 : 88} w={w - 160} />
      {themes.map((t, i) => {
        const st = beatFrame(p, 3 + i * 2);
        const pr = frame < st ? 0 : easeOutBack(clamp01((frame - st) / 10), 1.4);
        const hlp = snap(frame, st, 13, 240);
        const hot = beat >= 3 + i * 2 && beat < 5 + i * 2;
        const bwid = (t.posts / max) * fullW * Math.max(0, pr);
        return (
          <div key={i} style={{ position: "absolute", left: x0, top: y0 + i * rowH, width: fullW, opacity: clamp01(hlp * 2) }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", transform: `translateX(${(1 - hlp) * -60}px)` }}>
              <div style={{ fontFamily: DISPLAY, fontSize: v ? 76 : 54, color: i === 0 ? CYAN : WHITE, letterSpacing: 1 }}><span style={{ color: BLUE_BRIGHT, fontFamily: MONO, fontSize: v ? 44 : 34, marginRight: 20 }}>0{i + 1}</span>{t.name.toUpperCase()}</div>
              <div style={{ fontFamily: DISPLAY, fontSize: v ? 76 : 54, color: hot ? CYAN : BLUE_BRIGHT }}>{t.posts}</div>
            </div>
            <div style={{ marginTop: 10, height: v ? 44 : 30, width: fullW, background: `${T("deep", 0.75, "20,30,60")}` }}>
              <div style={{ height: "100%", width: bwid, background: i === 0 ? `linear-gradient(90deg, ${BLUE}, ${CYAN})` : `linear-gradient(90deg, ${BLUE_DEEP}, ${BLUE_BRIGHT})`, boxShadow: hot ? `0 0 30px ${T("accent", 0.5, "0,229,255")}` : undefined }} />
            </div>
          </div>
        );
      })}
    </div>
  );
};

// ============================================================ 7 STANDOUT POSTS
export const Posts: React.FC<SceneProps> = (p) => {
  const { frame, w, h, fmt, stats } = p;
  const v = fmt === "vertical";
  const posts: any[] = (stats.featured_posts ?? []).slice(0, 3);
  const handle = stats.brand?.handle ?? "";
  const cw = v ? 940 : 960;
  const ch = v ? 372 : 212;
  const x0 = (w - cw) / 2;
  const y0 = v ? 560 : 316;
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <HollowText text={C("posts_background")} frame={frame} size={v ? 560 : 400} y={v ? 900 : 360} w={w} opacity={0.16} drift={0.8} />
      <Kicker frame={frame} start={p.start + 1} index="07" label={C("posts_kicker")} x={80} y={v ? 235 : 98} />
      <Title frame={frame} start={p.start + 2} text={C("posts_title")} x={80} y={v ? 315 : 152} size={v ? 104 : 80} w={w - 160} />
      {posts.map((post, i) => {
        const st = beatFrame(p, 1.5 + i * 2.5);
        const pr = snap(frame, st, 13, 220);
        const y = y0 + i * (ch + (v ? 24 : 12));
        const isReply = post.type === "reply";
        const bodyText = cleanPostExcerpt(post.text);
        return (
          <div key={i} style={{ position: "absolute", left: x0, top: y, width: cw, height: ch, background: CARD_BG, border: `3px solid ${i === 0 ? CYAN : BLUE}`, borderRadius: 28, opacity: clamp01(pr * 2), transform: `translateX(${(1 - pr) * (i % 2 ? 900 : -900)}px) rotate(${(1 - pr) * (i % 2 ? 3 : -3)}deg)`, padding: v ? "28px 38px" : "16px 30px", boxSizing: "border-box", overflow: "hidden", boxShadow: i === 0 ? `0 0 50px ${T("accent", 0.25, "0,229,255")}` : undefined }}>
            <div style={{ position: "absolute", left: 0, top: 0, right: 0, height: 8, background: i === 0 ? CYAN : BLUE_BRIGHT }} />
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
              <div style={{ display: "flex", alignItems: "center", gap: v ? 14 : 16, minWidth: 0 }}>
                <div style={{ width: v ? 56 : 50, height: v ? 56 : 50, borderRadius: 40, background: BLUE, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: DISPLAY, fontSize: v ? 36 : 32, color: WHITE, flexShrink: 0 }}>{String(stats.brand?.name_primary || handle.replace(/^@/, "")).slice(0, 1).toUpperCase()}</div>
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontFamily: SANS, fontWeight: 700, fontSize: v ? 29 : 26, color: WHITE, whiteSpace: "nowrap" }}>#{post.rank ?? i + 1} {handle} {isReply && <span style={{ color: CYAN, fontFamily: MONO, fontSize: v ? 22 : 20 }}>· {post.reply_to ? C("reply_to", { user: post.reply_to }) : C("reply")}</span>}</div>
                  <div style={{ fontFamily: MONO, fontSize: v ? 25 : 22, color: MUTED }}>{post.date_label}</div>
                </div>
              </div>
              <div style={{ fontFamily: MONO, fontWeight: 700, fontSize: v ? 25 : 23, color: BLUE_BRIGHT, whiteSpace: "nowrap", marginLeft: 10, flexShrink: 0 }}>{post.views != null ? `${fmtInt(post.views)} ${C("views")}` : ""}{post.likes ? ` · ${fmtInt(post.likes)} ${C("post_likes")}` : ""}</div>
            </div>
            {isReply && post.reply_context && (
              <div style={{ marginTop: v ? 14 : 6, fontFamily: SANS, fontSize: v ? 28 : 22, color: MUTED, borderLeft: `4px solid ${MUTED}`, paddingLeft: 16, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>↪ {post.reply_context}</div>
            )}
            <div style={{ marginTop: v ? 18 : 8, fontFamily: SANS, fontWeight: 500, fontSize: v ? 38 : 28, lineHeight: 1.24, color: WHITE, display: "-webkit-box", WebkitLineClamp: isReply && post.reply_context ? 2 : 4, WebkitBoxOrient: "vertical", overflow: "hidden" } as React.CSSProperties}>{bodyText}</div>
          </div>
        );
      })}
    </div>
  );
};

// ============================================================ 8 MILESTONES
export const Milestones: React.FC<SceneProps> = (p) => {
  const { frame, w, h, fmt, stats } = p;
  const v = fmt === "vertical";
  const ms: any[] = (stats.milestones ?? []).slice(0, 3);
  const cw = v ? 820 : 880;
  const ch = v ? 380 : 216;
  const x0 = v ? 180 : 150;
  const y0 = v ? 600 : 330;
  const railX = v ? 110 : 96;
  const railP = easeOutExpo((frame - (p.start + 1)) / 14);
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <HollowText text={C("milestones_background")} frame={frame} size={v ? 360 : 260} y={v ? 1040 : 440} w={w} opacity={0.16} drift={0.8} />
      <Kicker frame={frame} start={p.start + 1} index="08" label={C("milestones_kicker")} x={80} y={v ? 235 : 100} />
      <Title frame={frame} start={p.start + 2} text={C("milestones_title")} x={80} y={v ? 315 : 160} size={v ? 116 : 92} w={w - 160} />
      <div style={{ position: "absolute", left: railX - 4, top: y0 + 20, width: 8, height: (ch + (v ? 12 : 10)) * ms.length * railP, background: `linear-gradient(180deg, ${CYAN}, ${BLUE})` }} />
      {ms.map((m, i) => {
        const st = beatFrame(p, 0.5 + i * 2);
        const pr = snap(frame, st, 13, 220);
        const y = y0 + i * (ch + (v ? 12 : 10));
        return (
          <React.Fragment key={i}>
            <div style={{ position: "absolute", left: railX - 22, top: y + ch / 2 - 22, width: 44, height: 44, borderRadius: 30, background: i === 1 ? CYAN : BLUE_BRIGHT, border: `6px solid ${BLACK}`, opacity: clamp01(pr * 2), transform: `scale(${lerp(0.2, 1, Math.min(pr, 1.1))})`, boxShadow: `0 0 30px ${BLUE}` }} />
            <div style={{ position: "absolute", left: x0, top: y, width: cw, height: ch, background: CARD_BG, border: `3px solid ${BLUE}`, opacity: clamp01(pr * 2), transform: `translateX(${(1 - pr) * 800}px)`, padding: v ? "26px 40px" : "16px 32px", boxSizing: "border-box" }}>
              <div style={{ fontFamily: MONO, fontWeight: 700, fontSize: v ? 40 : 30, color: CYAN, letterSpacing: 4 }}>{m.date_label}</div>
              <div style={{ fontFamily: DISPLAY, fontSize: v ? 76 : 58, color: WHITE, lineHeight: 1.02, marginTop: v ? 8 : 4 }}>{m.title.toUpperCase()}</div>
              <div style={{ fontFamily: SANS, fontWeight: 500, fontSize: v ? 48 : 36, color: SILVER, marginTop: v ? 10 : 6, lineHeight: 1.18, maxWidth: v ? 740 : 820 }}>{m.detail}</div>
            </div>
          </React.Fragment>
        );
      })}
    </div>
  );
};

// ============================================================ 9 PERSONA + MONTAGE
export const PersonaMontage: React.FC<SceneProps> = (p) => {
  const { frame, w, h, fmt, stats, clock } = p;
  const v = fmt === "vertical";
  const persona = stats.persona ?? {};
  const words = String(persona.title ?? "").split(" ");
  const montageStartBeat = 6;
  const montageStart = beatFrame(p, montageStartBeat);
  if (frame < montageStart) {
    return (
      <div style={{ position: "absolute", inset: 0 }}>
        <Rings frame={frame} cx={w / 2} cy={h / 2} clock={clock} base={v ? 340 : 260} />
        <HollowText text={String(stats.brand?.year ?? "")} frame={frame} size={v ? 800 : 600} y={v ? 600 : 260} w={w} opacity={0.18} drift={1.1} />
        <div style={{ position: "absolute", left: 0, top: v ? h * 0.3 : h * 0.22, width: w, textAlign: "center", fontFamily: MONO, fontWeight: 700, fontSize: v ? 48 : 38, letterSpacing: 10, color: CYAN }}>{C("persona_label", { year: stats.brand?.year ?? "" })}</div>
        {words.map((wd, i) => {
          const pr = snap(frame, beatFrame(p, 0.5 + i * 0.75), 11, 260);
          return (
            <div key={i} style={{ position: "absolute", left: 0, top: (v ? h * 0.36 : h * 0.3) + i * (v ? 190 : 140), width: w, textAlign: "center", fontFamily: DISPLAY, fontSize: Math.min(v ? 180 : 130, Math.floor((w - (v ? 120 : 100)) / (0.62 * Math.max(1, ...words.map((x) => x.length))))), color: i === words.length - 1 ? CYAN : WHITE, opacity: clamp01(pr * 2), transform: `scale(${lerp(1.8, 1, Math.min(pr, 1.06))})`, textShadow: `0 0 60px ${T("primary", 0.7, "47,123,255")}` }}>{wd}</div>
          );
        })}
        {(() => {
          const ep = snap(frame, beatFrame(p, 3.0), 14, 220);
          return (
            <div style={{ position: "absolute", left: v ? 90 : 120, top: v ? h * 0.72 : h * 0.74, width: v ? w - 180 : w - 240, textAlign: "center", fontFamily: SANS, fontWeight: 500, fontSize: v ? 46 : 36, color: SILVER, opacity: clamp01(ep * 2), transform: `translateY(${(1 - ep) * 40}px)`, lineHeight: 1.3 }}>{persona.evidence ? `[ ${persona.evidence} ]` : ""}</div>
          );
        })()}
      </div>
    );
  }
  const items: { value: string; label: string }[] = stats.copy?.montage ?? [];
  const beatRel = Math.max(0, clock.beatAt(frame) - (p.sb + montageStartBeat));
  const stepBeat = Math.floor(beatRel + 1e-6);
  const idx = Math.min(Math.max(0, items.length - 1), stepBeat);
  const inBeat = (beatRel - stepBeat) * clock.beatPeriod * FPS;
  const it = items[idx] ?? { value: "", label: "" };
  const pop = easeOutBack(clamp01(inBeat / 4), 2.4);
  const colors = MONTAGE_COLORS;
  const bg = idx % 2 === 0 ? BLACK : colors[idx % colors.length];
  return (
    <div style={{ position: "absolute", inset: 0, background: bg }}>
      <HollowText text={it.value} frame={frame * 3} size={v ? 520 : 380} y={v ? h * 0.55 : h * 0.5} w={w} opacity={0.28} drift={2} color={idx % 2 ? WHITE : BLUE_BRIGHT} />
      <Marquee items={stats.copy?.marquee ?? []} frame={frame * 2} y={v ? 260 : 90} w={w} speed={10} size={v ? 36 : 30} />
      <Marquee items={stats.copy?.marquee ?? []} frame={frame * 2} y={h - (v ? 330 : 170)} w={w} speed={10} size={v ? 36 : 30} reverse />
      <div style={{ position: "absolute", left: 0, top: h * 0.36, width: w, textAlign: "center", fontFamily: DISPLAY, fontSize: fit(String(it.value), v ? 330 : 250, w - 100, 0.55), lineHeight: 1, color: WHITE, transform: `scale(${lerp(0.5, 1, Math.min(pop, 1.1))})`, textShadow: `0 0 70px ${T("primary", 0.8, "47,123,255")}` }}>{it.value}</div>
      <div style={{ position: "absolute", left: 0, top: h * 0.36 + (v ? 370 : 280), width: w, display: "flex", justifyContent: "center" }}>
        <div style={{ background: CYAN, color: ON_ACCENT, fontFamily: DISPLAY, fontSize: v ? 80 : 62, padding: "8px 36px", letterSpacing: 2, transform: `scale(${clamp01(inBeat / 4)})` }}>{it.label}</div>
      </div>
    </div>
  );
};

// ============================================================ 10 END CARD
export const Outro: React.FC<SceneProps> = (p) => {
  const { frame, w, h, fmt, stats, clock } = p;
  const v = fmt === "vertical";
  const handle = stats.brand?.handle ?? "";
  const site = stats.brand?.website ?? "";
  const hp = snap(frame, p.start + 1, 11, 250);
  const sp = snap(frame, beatFrame(p, 2), 13, 230);
  const lp = snap(frame, beatFrame(p, 4), 12, 240);
  const wp = snap(frame, beatFrame(p, 1), 16, 180);
  const wmW = w * 0.14;
  const fadeStart = clock.duration - 0.6;
  const fade = 1 - clamp01((frame / FPS - fadeStart) / 0.6);
  return (
    <div style={{ position: "absolute", inset: 0, opacity: fade }}>
      <Rings frame={frame} cx={w / 2} cy={h * 0.45} clock={clock} base={v ? 360 : 280} />
      <HollowText text={String(stats.brand?.year ?? "")} frame={frame} size={v ? 820 : 600} y={v ? h * 0.3 : h * 0.2} w={w} opacity={0.2} drift={0.6} />
      <Brackets x={v ? 90 : 140} y={v ? h * 0.3 : h * 0.22} w={v ? w - 180 : w - 280} h={v ? 710 : 520} p={clamp01((frame - beatFrame(p, 1)) / 8)} />
      <div style={{ position: "absolute", left: 0, top: v ? h * 0.33 : h * 0.25, width: w, textAlign: "center", fontFamily: DISPLAY, fontSize: fit(handle, v ? 170 : 140, w - (v ? 220 : 320), 0.50), color: WHITE, opacity: clamp01(hp * 2), transform: `scale(${lerp(1.7, 1, Math.min(hp, 1.06))})`, textShadow: `0 0 60px ${T("primary", 0.7, "47,123,255")}` }}>{handle}</div>
      <div style={{ position: "absolute", left: 0, top: v ? h * 0.33 + 220 : h * 0.25 + 180, width: w, textAlign: "center", fontFamily: MONO, fontWeight: 700, fontSize: fit(site, v ? 64 : 52, w - (v ? 240 : 340), 0.72), color: BLUE_BRIGHT, letterSpacing: 6, opacity: clamp01(sp * 2), transform: `translateY(${(1 - sp) * 40}px)` }}>{site}</div>
      <div style={{ position: "absolute", left: 0, top: v ? h * 0.33 + 360 : h * 0.25 + 290, width: w, textAlign: "center", fontFamily: DISPLAY, fontSize: fit(C("end_title"), v ? 130 : 104, w - (v ? 240 : 340), 0.48), color: CYAN, letterSpacing: 3, opacity: clamp01(lp * 2), transform: `scale(${lerp(1.5, 1, Math.min(lp, 1.06))})` }}>{C("end_title")}</div>
      <div style={{ position: "absolute", left: v ? 80 : 140, top: v ? h * 0.33 + 540 : h * 0.25 + 420, width: v ? w - 160 : w - 280, textAlign: "center", fontFamily: SANS, fontWeight: 700, color: WHITE, letterSpacing: 2, opacity: clamp01(lp * 2), whiteSpace: "nowrap", fontSize: fit(stats.copy?.end_line ?? "", v ? 40 : 36, w - (v ? 160 : 280), 0.53) }}>{stats.copy?.end_line ?? ""}</div>
      {stats.source?.headline_type === "public_posts" && (
        <div style={{ position: "absolute", left: 56, bottom: 112, maxWidth: w * 0.65, fontFamily: MONO, fontSize: v ? 28 : 23, color: SILVER }}>{C("public_source")}</div>
      )}
      {p.wordmark ? (
        <Img src={staticFile(p.wordmark)} style={{ position: "absolute", right: 56, bottom: 104, width: wmW, maxHeight: v ? 150 : 100, objectFit: "contain", opacity: 0.9 * clamp01(wp * 1.5) }} />
      ) : stats.brand?.wordmark_text ? (
        <div style={{ position: "absolute", right: 56, bottom: 104, maxWidth: 300, textAlign: "right", fontFamily: SANS, fontWeight: 700, fontSize: 28, color: WHITE, opacity: 0.9 * clamp01(wp * 1.5) }}>{stats.brand.wordmark_text}</div>
      ) : null}
    </div>
  );
};

export const SCENES = [Intro, Hero, BigNumbers, Activity, Monthly, Themes, Posts, Milestones, PersonaMontage, Outro];
