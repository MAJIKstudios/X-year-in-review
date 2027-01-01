
import React from "react";
import { AbsoluteFill, Audio, Img, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { CameraMotionBlur } from "@remotion/motion-blur";
import { loadFonts } from "./fonts";
import { applyTheme, MONO, WHITE } from "./theme";
import { applyCopy, C } from "./copy";
import { BLUE, BLUE_BRIGHT, CYAN, FPS, T, BLACK } from "./theme";
import { Clock, SceneClock, BeatMap, beatMapForStats, clamp01, easeInCubic, easeOutCubic, easeOutExpo, rand } from "./timing";
import { Fmt, GridFloor, Header, Particles, Progress } from "./components";
import { layout } from "./layout";
import { scenesFor, Stats } from "./scenes";

export type RecapProps = {
  stats: Stats;
  beatMap: BeatMap;
  audio: string | null;
  wordmark: string | null;
  motionBlur: boolean;
};

const WHIP = 6; // frames of whip-pan

const WhipLayer: React.FC<{ role: "in" | "out"; progress: number; dir: number; children: React.ReactNode }> = ({ role, progress, dir, children }) => {
  // progress 0..1 across the whip
  let x = 0;
  let blur = 0;
  let skew = 0;
  if (role === "out") {
    const e = easeInCubic(progress);
    x = -dir * e * 100;
    blur = Math.sin(progress * Math.PI) * 26 + e * 10;
    skew = -dir * Math.sin(progress * Math.PI) * 10;
  } else {
    const e = easeOutCubic(progress);
    x = dir * (1 - e) * 100;
    blur = (1 - e) * 30;
    skew = dir * (1 - e) * 10;
  }
  return (
    <AbsoluteFill style={{ transform: `translateX(${x}%) skewX(${skew}deg)`, filter: blur > 0.3 ? `blur(${blur}px)` : undefined, overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: blur > 0.3 ? "scaleX(1.04)" : undefined }}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};

const Core: React.FC<RecapProps & { blurPass?: boolean }> = ({ stats, beatMap, wordmark }) => {
  const frame = useCurrentFrame();
  const { width: w, height: h } = useVideoConfig();
  const fmt: Fmt = h > w ? "vertical" : "square";
  const scenes = React.useMemo(() => scenesFor(stats), [stats]);
  const timedMap = React.useMemo(() => beatMapForStats(beatMap, stats), [beatMap, stats]);
  const clock = React.useMemo(() => new Clock(timedMap, 4, scenes.length), [timedMap, scenes.length]);
  const sceneClocks = React.useMemo(() => scenes.map((_, i) => new SceneClock(clock, i, scenes.length)), [clock, scenes]);
  const starts = clock.sceneStarts;
  const dropF = Math.round(clock.drop * FPS);

  // which scene
  let si = 0;
  for (let i = 0; i < starts.length; i++) if (frame >= starts[i]) si = i;
  const nextStart = si + 1 < starts.length ? starts[si + 1] : Infinity;
  const inWhipOut = si > 1 && frame < starts[si] + WHIP;
  const whipP = inWhipOut ? (frame - starts[si]) / WHIP : 0;
  const dir = si % 2 === 1 ? 1 : -1;

  const renderScene = (i: number, f: number = frame) => {
    const S = scenes[i];
    return <S key={i} frame={f} start={starts[i]} sb={i * 16} w={w} h={h} fmt={fmt} clock={sceneClocks[i]} stats={stats} wordmark={wordmark} index={i} total={scenes.length} />;
  };

  // ---- global beat-driven camera
  const beat = clock.beatAt(frame);
  const phase = clock.beatPhase(frame);
  const pulse = Math.pow(1 - phase, 4);
  const sinceDrop = frame - dropF;
  const dropActive = sinceDrop >= 0 && sinceDrop < 22;
  const dropPunch = dropActive ? (sinceDrop < 10 ? 1 + 0.03 * Math.cos((sinceDrop / 10) * Math.PI * 1.5) * (1 - sinceDrop / 10) : 1) : 1;
  const shakeAmp = dropActive && sinceDrop < 8 ? 10 * (1 - sinceDrop / 8) : pulse * 0.8;
  const sx = (rand(frame * 1.7) - 0.5) * 2 * shakeAmp * (dropActive && sinceDrop < 8 ? 0.3 : 1);
  const sy = (rand(frame * 2.3 + 9) - 0.5) * 2 * shakeAmp;
  const zoom = 1 + 0.006 * pulse + (dropPunch - 1);

  // RGB split on downbeats, strong at the drop for 4 frames
  const beatIdx = Math.floor(beat + 1e-6);
  const framesIntoBeat = frame - clock.beatToFrame(beatIdx);
  const isDownbeat = beatIdx % 4 === 0;
  let rgb = 0;
  if (isDownbeat && framesIntoBeat < 3 && si > 0) rgb = 7 * (1 - framesIntoBeat / 3);
  if (sinceDrop >= 0 && sinceDrop < 5) rgb = 34 * (1 - sinceDrop / 6);
  const glitch = sinceDrop >= 0 && sinceDrop < 4;

  // flashes: drop (frames 0 and 1), second flash on beat 2 after drop (safe <=3/sec)
  let flash = 0;
  if (sinceDrop >= 0 && sinceDrop < 5) flash = 0.4 * (1 - sinceDrop / 5);
  const beat2F = sceneClocks[1].beatToFrame(16 + 2);
  if (frame >= beat2F && frame < beat2F + 4) flash = Math.max(flash, 0.22 * (1 - (frame - beat2F) / 4));

  const driftX = 2 * Math.sin(frame * 0.011) + 1 * Math.sin(frame * 0.027);
  const driftY = 2 * Math.cos(frame * 0.0085) + 1 * Math.sin(frame * 0.021);
  const driftR = 0.08 * Math.sin(frame * 0.006);
  const driftZ = 1.004 + 0.002 * Math.sin(frame * 0.0075);
  const camStyle: React.CSSProperties = {
    transform: `translate(${sx + driftX}px, ${sy + driftY}px) rotate(${driftR}deg) scale(${zoom * driftZ})`,
    transformOrigin: "50% 50%",
  };

  const layers = (
    <AbsoluteFill style={{ backgroundColor: BLACK }}>
      <AbsoluteFill style={camStyle}>
        <GridFloor frame={frame} w={w} h={h} clock={clock} />
        <Particles frame={frame} w={w} h={h} />
        {inWhipOut && si + 1 < scenes.length ? (
          <>
            {si !== 1 && <WhipLayer role="out" progress={whipP} dir={dir}>{renderScene(si - 1)}</WhipLayer>}
            <WhipLayer role="in" progress={whipP} dir={dir}>{renderScene(si)}</WhipLayer>
          </>
        ) : (
          renderScene(si)
        )}
      </AbsoluteFill>
      {si > 0 && si < scenes.length - 1 && (
        <>
          <Header frame={frame} w={w} fmt={fmt} handle={stats.brand?.handle ?? ""} year={stats.brand?.year ?? ""} index={inWhipOut && whipP > 0.5 ? si + 1 : si} total={scenes.length} clock={clock} sceneStart={starts[inWhipOut && whipP > 0.5 ? si + 1 : si]} />
          <Progress frame={frame} w={w} h={h} fmt={fmt} clock={clock} hasWordmark={Boolean(wordmark || stats.brand?.wordmark_text)} />
          {stats.source?.headline_type === "public_posts" && (
            <div style={{ position: "absolute", left: fmt === "vertical" ? 68 : 56, right: fmt === "vertical" ? 280 : 230, bottom: fmt === "vertical" ? 148 : 118, fontFamily: MONO, fontSize: fmt === "vertical" ? 34 : 26, color: WHITE, letterSpacing: 1 }}>
              {C("public_source")}
            </div>
          )}
        </>
      )}
      {(() => {
        const L = layout(fmt, w, h);
        const hasMark = Boolean(wordmark || stats.brand?.wordmark_text);
        if (!hasMark) return null;
        const fadeStart = clock.duration - 0.35;
        const endFade = si === scenes.length - 1 ? 1 - clamp01((frame / FPS - fadeStart) / 0.35) : 1;
        const opacity = 0.8 * endFade;
        if (wordmark) {
          return <Img src={staticFile(wordmark)} style={{ position: "absolute", right: L.wordmarkRight, bottom: L.wordmarkBottom, width: L.wordmarkWidth, maxHeight: L.wordmarkMaxHeight, objectFit: "contain", opacity, filter: "drop-shadow(0 2px 10px rgba(0,0,0,0.9))", pointerEvents: "none" }} />;
        }
        return (
          <div style={{ position: "absolute", right: L.wordmarkRight, bottom: L.wordmarkBottom, maxWidth: L.wordmarkWidth + 24, textAlign: "right", fontFamily: MONO, fontWeight: 700, fontSize: L.minLabel, color: WHITE, opacity, pointerEvents: "none" }}>
            {stats.brand.wordmark_text}
          </div>
        );
      })()}
    </AbsoluteFill>
  );

  const fid = "rgb" + (rgb > 0 ? "on" : "off");
  return (
    <AbsoluteFill style={{ backgroundColor: BLACK, overflow: "hidden" }}>
      <svg width={0} height={0} style={{ position: "absolute" }}>
        <defs>
          <filter id={fid} x="-5%" y="-5%" width="110%" height="110%" colorInterpolationFilters="sRGB">
            <feColorMatrix in="SourceGraphic" type="matrix" values="1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0" result="r" />
            <feOffset in="r" dx={rgb} dy={glitch ? 3 : 0} result="ro" />
            <feColorMatrix in="SourceGraphic" type="matrix" values="0 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 1 0" result="gb" />
            <feOffset in="gb" dx={-rgb} dy={glitch ? -3 : 0} result="gbo" />
            <feBlend in="ro" in2="gbo" mode="screen" result="split" />
            {glitch && <feOffset in="split" dx={sinceDrop % 2 === 0 ? 18 : -18} dy={0} />}
          </filter>
        </defs>
      </svg>
      <AbsoluteFill style={{ filter: rgb > 0.2 ? `url(#${fid})` : undefined }}>{layers}</AbsoluteFill>
      {flash > 0 && (
        <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 45%, rgba(255,255,255,${flash}) 0%, ${T("bright", flash * 0.7, "86,172,255")} 35%, rgba(0,0,0,0) 72%)` }} />
      )}
      {dropActive && sinceDrop < 10 && (
        <AbsoluteFill style={{ pointerEvents: "none" }}>
          {[0, 1].map((k) => {
            const yy = h * (k === 0 ? 0.3 : 0.7);
            const e = easeOutExpo(sinceDrop / 8);
            return <div key={k} style={{ position: "absolute", left: 0, top: yy, width: w * e, height: 10, background: k ? CYAN : BLUE_BRIGHT, opacity: 1 - sinceDrop / 10, boxShadow: `0 0 30px ${CYAN}` }} />;
          })}
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};

export const Recap: React.FC<RecapProps> = (props) => {
  loadFonts();
  applyTheme(props.stats.colors);
  applyCopy(props.stats.copy);
  return (
    <AbsoluteFill style={{ backgroundColor: BLACK }}>
      {props.motionBlur ? (
        <CameraMotionBlur shutterAngle={220} samples={8}>
          <Core {...props} />
        </CameraMotionBlur>
      ) : (
        <Core {...props} />
      )}
      {props.audio && <Audio src={staticFile(props.audio)} />}
    </AbsoluteFill>
  );
};
