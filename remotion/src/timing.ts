
import { FPS } from "./theme";

export type BeatMap = {
  duration: number;
  tempo: number;
  beat_period: number;
  bar_period: number;
  bars: number;
  drop: number;
  sections?: { bar: number; beat?: number; time: number; label: string }[];
};

export class Clock {
  beatPeriod: number;
  barPeriod: number;
  duration: number;
  drop: number;
  totalFrames: number;
  sceneStarts: number[];
  sceneStartBeats: number[];
  constructor(public bm: BeatMap, public barsPerScene = 4, public scenes = 10) {
    this.beatPeriod = bm.beat_period;
    this.barPeriod = bm.bar_period;
    this.duration = bm.duration;
    this.drop = bm.drop;
    this.totalFrames = Math.max(1, Math.round(bm.duration * FPS));
    const custom = bm.sections && bm.sections.length === scenes;
    this.sceneStartBeats = Array.from({ length: scenes }, (_, i) =>
      custom ? (bm.sections![i].beat ?? bm.sections![i].time / bm.beat_period) : i * barsPerScene * 4);
    this.sceneStarts = Array.from({ length: scenes }, (_, i) =>
      custom ? Math.round(bm.sections![i].time * FPS) : this.beatToFrame(this.sceneStartBeats[i]));
  }
  beatToFrame(b: number) {
    return Math.round(b * this.beatPeriod * FPS);
  }
  beatAt(frame: number) {
    return frame / FPS / this.beatPeriod;
  }
  beatPhase(frame: number) {
    const b = this.beatAt(frame) - Math.floor(this.beatAt(frame));
    return b;
  }
  sinceBeat(frame: number, b: number) {
    return frame - this.beatToFrame(b);
  }
}

// Map each scene's actual duration onto the 16-beat choreography used by the scenes.
export class SceneClock extends Clock {
  actualStartTime: number;
  virtualStartBeat: number;
  constructor(base: Clock, index: number, scenes = 10) {
    super(base.bm);
    const bm = base.bm;
    const custom = bm.sections && bm.sections.length === scenes;
    this.actualStartTime = custom ? bm.sections![index].time : index * 16 * bm.beat_period;
    let endTime = custom && index + 1 < scenes ? bm.sections![index + 1].time :
      index + 1 < scenes ? (index + 1) * 16 * bm.beat_period : bm.duration;
    // Preserve the musical grid for a final scene that ends within a beat of a 16-beat boundary.
    if (index + 1 === scenes && Math.abs((endTime - this.actualStartTime) / bm.beat_period - 16) < 1) {
      endTime = this.actualStartTime + 16 * bm.beat_period;
    }
    this.virtualStartBeat = index * 16;
    this.beatPeriod = Math.max(0.001, endTime - this.actualStartTime) / 16;
    this.barPeriod = this.beatPeriod * 4;
    this.sceneStartBeats = Array.from({ length: scenes }, (_, i) => i * 16);
    this.sceneStarts = base.sceneStarts;
  }
  beatToFrame(b: number) {
    return Math.round((this.actualStartTime + (b - this.virtualStartBeat) * this.beatPeriod) * FPS);
  }
  beatAt(frame: number) {
    return this.virtualStartBeat + (frame / FPS - this.actualStartTime) / this.beatPeriod;
  }
}

export const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
export const easeOutExpo = (t: number) => {
  t = clamp01(t);
  return t >= 1 ? 1 : 1 - Math.pow(2, -10 * t);
};
export const easeOutCubic = (t: number) => 1 - Math.pow(1 - clamp01(t), 3);
export const easeInCubic = (t: number) => Math.pow(clamp01(t), 3);
export const easeInExpo = (t: number) => {
  t = clamp01(t);
  return t <= 0 ? 0 : Math.pow(2, 10 * t - 10);
};
/** overshoot ease for scale punches */
export const easeOutBack = (t: number, s = 2.2) => {
  t = clamp01(t);
  return 1 + (s + 1) * Math.pow(t - 1, 3) + s * Math.pow(t - 1, 2);
};
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

/** deterministic pseudo random */
export const rand = (seed: number) => {
  const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};
