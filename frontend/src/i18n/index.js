import { createI18n } from "vue-i18n";
import en from "./en.json";
import nl from "./nl.json";
import fr from "./fr.json";

// English, Dutch and French. English is the fallback for anything not translated yet
// (the admin dashboard and the legal pages stay English; server messages are mapped in serverErrors.js).
export const LOCALES = [
  { code: "en", label: "English", short: "EN" },
  { code: "nl", label: "Nederlands", short: "NL" },
  { code: "fr", label: "Français", short: "FR" },
];
const KEY = "loopcasts_lang";

function detect() {
  let saved = null;
  try {
    saved = localStorage.getItem(KEY);
  } catch {
    /* storage blocked */
  }
  if (LOCALES.some((l) => l.code === saved)) return saved;
  const guess = (navigator.language || "en").slice(0, 2).toLowerCase();
  return LOCALES.some((l) => l.code === guess) ? guess : "en";
}

export const i18n = createI18n({
  legacy: false,
  locale: detect(),
  fallbackLocale: "en",
  messages: { en, nl, fr },
});
document.documentElement.lang = i18n.global.locale.value;

export function setLocale(code) {
  if (!LOCALES.some((l) => l.code === code)) return;
  i18n.global.locale.value = code;
  document.documentElement.lang = code;
  try {
    localStorage.setItem(KEY, code);
  } catch {
    /* the choice just lasts until reload */
  }
}

// For code outside components (stores, router, formatters).
export const t = (...args) => i18n.global.t(...args);
export const currentLocale = () => i18n.global.locale.value;
