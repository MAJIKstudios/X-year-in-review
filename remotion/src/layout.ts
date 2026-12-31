import type { Fmt } from "./components";

/** Minimum inset for cards, tiles, and text blocks. */
export const SAFE: Record<Fmt, number> = { vertical: 68, square: 56 };

export const layout = (fmt: Fmt, w: number, h: number) => {
  const v = fmt === "vertical";
  const safe = SAFE[fmt];
  return {
    v,
    safe,
    inner: w - safe * 2,
    headerTop: v ? 156 : 52,
    kickerY: v ? 248 : 128,
    titleY: v ? 318 : 188,
    contentTop: v ? 500 : 318,
    // Room for the progress bar and the persistent wordmark.
    footerReserve: v ? 156 : 124,
    progressY: h - (v ? 128 : 112),
    wordmarkBottom: v ? 64 : 52,
    wordmarkRight: safe,
    wordmarkWidth: v ? 188 : 150,
    wordmarkMaxHeight: v ? 48 : 40,
    minLabel: v ? 34 : 26,
  };
};

export const splitCloser = (line: string): string[] => {
  const text = String(line ?? "").trim();
  if (!text) return [];
  const sentence = text.match(/^(.+?[.!?])\s+(.+)$/);
  if (sentence) return [sentence[1], sentence[2]];
  if (text.length <= 34) return [text];
  const mid = Math.floor(text.length / 2);
  let cut = text.lastIndexOf(" ", mid);
  if (cut < 8) cut = text.indexOf(" ", mid);
  if (cut <= 0) return [text];
  return [text.slice(0, cut), text.slice(cut + 1)];
};

export const cleanExcerpt = (raw: string, maxChars = 180): string => {
  let text = String(raw ?? "").trim().replace(/\s+/g, " ");
  if (!text) return "";
  text = text.replace(/(?:…|\.\.\.)$/, "").trim();
  const sentenceEnd = Math.max(
    text.lastIndexOf(". "),
    text.lastIndexOf("! "),
    text.lastIndexOf("? "),
    /[.!?]$/.test(text) ? text.length - 1 : -1,
  );
  if (text.length > maxChars) {
    if (sentenceEnd >= Math.min(maxChars, text.length) * 0.4 && sentenceEnd < maxChars) {
      return text.slice(0, sentenceEnd + 1).trim();
    }
    const cut = text.slice(0, maxChars);
    const lastSpace = cut.lastIndexOf(" ");
    text = (lastSpace > 0 ? cut.slice(0, lastSpace) : cut).replace(/[,;:\-]+$/, "").trim();
  } else if (/(?:…|\.\.\.)$/.test(String(raw ?? "").trim()) && sentenceEnd >= text.length * 0.4) {
    return text.slice(0, sentenceEnd + 1).trim();
  }
  return text;
};
