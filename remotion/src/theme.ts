export const DISPLAY = "Anton, Impact, sans-serif";
export const SANS = "'Space Grotesk', Inter, sans-serif";
export const MONO = "'JetBrains Mono', monospace";
export const FPS = 30;

export const DEFAULT_COLORS = {
  background: "#000000",
  primary: "#2F7BFF",
  primary_bright: "#56ACFF",
  accent: "#00E5FF",
  text: "#FFFFFF",
  muted: "#8A9BB8",
};

const rgb = (hex: string): number[] => {
  const h = /^#[0-9a-fA-F]{6}$/.test(hex) ? hex : "#000000";
  return [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
};
const mix = (a: string, b: string, t: number): string => {
  const x = rgb(a), y = rgb(b);
  return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * t).toString(16).padStart(2, "0")).join("").toUpperCase();
};
export const alpha = (hex: string, a: number): string => {
  const [r, g, b] = rgb(hex);
  return `rgba(${r},${g},${b},${a})`;
};

export let BLACK = DEFAULT_COLORS.background;
export let BLUE = DEFAULT_COLORS.primary;
export let BLUE_BRIGHT = DEFAULT_COLORS.primary_bright;
export let BLUE_DEEP = "#102C6E";
export let CYAN = DEFAULT_COLORS.accent;
export let WHITE = DEFAULT_COLORS.text;
export let SILVER = "#D4DEEC";
export let MUTED = DEFAULT_COLORS.muted;
export let CARD_BG = "rgba(10,16,30,0.94)";
export let ON_ACCENT = "#001018";
export let MONTAGE_COLORS = [BLUE, "#06143A", "#003A4A", "#0A1E4A"];

// Remotion renders one configuration per page. Set the palette before rendering children.
export const applyTheme = (input?: Record<string, string> | null) => {
  const c: Record<string, string> = { ...DEFAULT_COLORS };
  for (const [k, v] of Object.entries(input || {})) {
    if (typeof v === "string" && /^#[0-9a-fA-F]{6}$/.test(v)) c[k] = v;
  }
  if (input?.primary && !input.primary_bright) c.primary_bright = mix(c.primary, "#FFFFFF", 0.25);
  BLACK = c.background;
  BLUE = c.primary;
  BLUE_BRIGHT = c.primary_bright;
  CYAN = c.accent;
  WHITE = c.text;
  MUTED = c.muted;
  const isDefault = Object.entries(DEFAULT_COLORS).every(([k, v]) => c[k].toUpperCase() === v.toUpperCase());
  if (isDefault) {
    BLUE_DEEP = "#102C6E";
    SILVER = "#D4DEEC";
    CARD_BG = "rgba(10,16,30,0.94)";
    ON_ACCENT = "#001018";
    MONTAGE_COLORS = [BLUE, "#06143A", "#003A4A", "#0A1E4A"];
  } else {
    BLUE_DEEP = mix(BLACK, BLUE, 0.43);
    SILVER = mix(WHITE, BLUE, 0.15);
    CARD_BG = alpha(mix(BLACK, BLUE, 0.09), 0.94);
    ON_ACCENT = mix(BLACK, CYAN, 0.06);
    MONTAGE_COLORS = [BLUE, BLUE_DEEP, mix(BLACK, CYAN, 0.28), mix(BLACK, BLUE, 0.28)];
  }
};

export const T = (role: string, opacity: number, original: string): string => {
  const defaults = BLACK.toUpperCase() === "#000000" && BLUE.toUpperCase() === DEFAULT_COLORS.primary &&
    BLUE_BRIGHT.toUpperCase() === DEFAULT_COLORS.primary_bright && CYAN.toUpperCase() === DEFAULT_COLORS.accent &&
    WHITE.toUpperCase() === DEFAULT_COLORS.text && MUTED.toUpperCase() === DEFAULT_COLORS.muted;
  if (defaults) return "rgba(" + original + "," + opacity + ")";
  const colors: Record<string, string> = {
    primary: BLUE, accent: CYAN, bright: BLUE_BRIGHT, deep: BLUE_DEEP,
    deepaccent: mix(BLACK, CYAN, 0.35), midaccent: mix(BLACK, CYAN, 0.55),
  };
  return alpha(colors[role] || BLUE, opacity);
};
