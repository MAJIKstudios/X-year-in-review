
import { continueRender, delayRender, staticFile } from "remotion";

let loaded = false;
export const loadFonts = () => {
  if (loaded || typeof document === "undefined") return;
  loaded = true;
  const handle = delayRender("fonts");
  const faces: [string, string][] = [
    ["Anton", "fonts/Anton-Regular.ttf"],
    ["Space Grotesk", "fonts/SpaceGrotesk.ttf"],
    ["JetBrains Mono", "fonts/JetBrainsMono.ttf"],
    ["Inter", "fonts/Inter.ttf"],
  ];
  Promise.all(
    faces.map(([family, file]) => {
      const ff = new FontFace(family, `url(${staticFile(file)})`);
      return ff.load().then((f) => {
        (document as any).fonts.add(f);
      });
    })
  )
    .then(() => continueRender(handle))
    .catch((e) => {
      console.error(e);
      continueRender(handle);
    });
};
