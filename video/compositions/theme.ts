// Brand tokens copied from web/src/styles.css ("Concrete & Signal").
import "@fontsource/anton";
import "@fontsource/archivo/400.css";
import "@fontsource/archivo/500.css";
import "@fontsource/archivo/700.css";
import "@fontsource/jetbrains-mono/400.css";
import "@fontsource/jetbrains-mono/500.css";
import "@fontsource/jetbrains-mono/700.css";
import "@fontsource/noto-sans-devanagari/400.css";
import "@fontsource/noto-sans-gujarati/400.css";
import "@fontsource/noto-sans-bengali/400.css";
import "@fontsource/noto-sans-tamil/400.css";
import "@fontsource/noto-sans-gurmukhi/400.css";
import "@fontsource/noto-naskh-arabic/400.css";

export const C = {
  concrete: "#f3efea", concrete2: "#e3dcd1", ink: "#1a1816", mute: "#6d675f",
  void: "#0d0c0b", graphite: "#151413", graphite3: "#282522",
  text: "#ede7df", text2: "#a8a29a", text3: "#6f6a63", infra: "#787878",
  alert: "#ff4b00", signal: "#e6d14a", ok: "#86a47e",
  modes: { F1: "#ff4b00", F2: "#e6d14a", F3: "#e08a5a", F4: "#d24d6a", F5: "#8fa7c4", N0: "#787878" } as Record<string, string>,
};
export const F = {
  display: '"Anton", "Archivo", sans-serif',
  body: '"Archivo", sans-serif',
  mono: '"JetBrains Mono", monospace',
  indic: '"Noto Sans Gujarati", "Noto Sans Devanagari", "Noto Sans Gurmukhi", "Noto Naskh Arabic", "Noto Sans Bengali", "Noto Sans Tamil", "Archivo", sans-serif',
};
export const FONT_PROBES: [string, string][] = [
  ['400 80px "Anton"', "DARAARVEC"], ['400 20px "Archivo"', "a"], ['700 20px "Archivo"', "a"], ['500 20px "Archivo"', "a"],
  ['400 20px "JetBrains Mono"', "a"], ['500 20px "JetBrains Mono"', "a"], ['700 20px "JetBrains Mono"', "a"],
  ['400 30px "Noto Sans Gujarati"', "પુલ કેબલ"], ['400 30px "Noto Sans Devanagari"', "पुल केबल"], ['400 30px "Noto Sans Gurmukhi"', "ਪੁਲ"],
  ['400 30px "Noto Naskh Arabic"', "پل"],
];
