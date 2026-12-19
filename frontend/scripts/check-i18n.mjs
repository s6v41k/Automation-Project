// Fails when a language is missing a message another one has, or uses different {placeholders}.
// Run by `npm run check:i18n` and in CI.
import { readFileSync } from "node:fs";
import process from "node:process";

const langs = ["en", "nl", "fr"];
const flat = (obj, prefix = "") =>
  Object.entries(obj).flatMap(([k, v]) =>
    typeof v === "object" ? flat(v, `${prefix}${k}.`) : [[`${prefix}${k}`, String(v)]]
  );
const load = (lang) => new Map(flat(JSON.parse(readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), "utf8"))));
const placeholders = (s) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join(",");

const messages = Object.fromEntries(langs.map((l) => [l, load(l)]));
let problems = 0;
for (const key of messages.en.keys()) {
  for (const lang of langs.slice(1)) {
    const text = messages[lang].get(key);
    if (text === undefined || text.trim() === "") {
      console.error(`${lang}: missing "${key}"`);
      problems++;
    } else if (placeholders(text) !== placeholders(messages.en.get(key))) {
      console.error(`${lang}: placeholders differ in "${key}"`);
      problems++;
    }
  }
}
for (const lang of langs.slice(1)) {
  for (const key of messages[lang].keys()) {
    if (!messages.en.has(key)) {
      console.error(`${lang}: "${key}" does not exist in en`);
      problems++;
    }
  }
}
if (problems) process.exit(1);
console.log(`i18n ok: ${messages.en.size} messages in ${langs.join(", ")}`);
