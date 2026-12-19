// Accessibility check: opens the built site in a real browser and runs axe-core (WCAG 2.0/2.1 A and AA)
// on every page that matters, in both themes, at desktop and phone width, and in the other two languages.
// The API behind it is the real backend on a throwaway database (see seed.py and .github/workflows/ci.yml).
//
//   node e2e/a11y.mjs [baseUrl]        (default http://localhost:4173, tokens from e2e/tokens.json)
//
// Exits 1 if any page has a violation. A tool finds only a part of the problems: this does not replace a
// pass with a screen reader and a keyboard (see docs/COMPLIANCE.md).
import { readFileSync } from "node:fs";
import process from "node:process";
import { chromium } from "playwright";
import AxeBuilder from "@axe-core/playwright";

const base = process.argv[2] ?? "http://localhost:4173";
const tokens = JSON.parse(readFileSync(new URL("./tokens.json", import.meta.url), "utf8"));

const PUBLIC = ["/", "/courses/1", "/login", "/register", "/help", "/terms", "/privacy", "/no-such-page"];
const SIGNED_IN = [
  ["customer", "/account"],
  ["customer", "/courses/1/learn"],
  ["admin", "/admin"],
];
const THEMES = ["dark", "light"];
const WIDTHS = [1100, 390];
const OTHER_LANGUAGES = ["nl", "fr"];
const OTHER_LANGUAGE_PAGES = ["/", "/courses/1", "/register"];

const browser = await chromium.launch();
let failures = 0;
let checked = 0;

async function check({ path, who, theme, width, lang, act, note = "" }) {
  const context = await browser.newContext({ viewport: { width, height: 900 } });
  await context.addInitScript(
    ([theme, lang, token]) => {
      localStorage.setItem("loopcasts_notice_v1", "1");
      localStorage.setItem("loopcasts_theme", theme);
      localStorage.setItem("loopcasts_lang", lang);
      if (token) sessionStorage.setItem("loopcasts_token", token);
    },
    [theme, lang, who ? tokens[who] : null],
  );
  const page = await context.newPage();
  await page.goto(base + path, { waitUntil: "networkidle" });
  if (act) await act(page);
  await page.waitForTimeout(900); // the entry transitions finish before axe measures contrast
  const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  checked += 1;
  const label = `${path} [${who ?? "visitor"}, ${theme}, ${width}px, ${lang}]${note}`;
  if (result.violations.length) {
    failures += result.violations.length;
    console.log(`FAIL ${label}`);
    for (const v of result.violations) {
      console.log(`  ${v.impact} ${v.id}: ${v.help} (${v.nodes.length} element(s))`);
      for (const node of v.nodes.slice(0, 3)) console.log(`    ${node.target.join(" ")}`);
    }
  } else {
    console.log(`ok   ${label}`);
  }
  await context.close();
}

for (const theme of THEMES) {
  for (const width of WIDTHS) {
    for (const path of PUBLIC) await check({ path, who: null, theme, width, lang: "en" });
    for (const [who, path] of SIGNED_IN) await check({ path, who, theme, width, lang: "en" });
  }
}
for (const lang of OTHER_LANGUAGES) {
  for (const path of OTHER_LANGUAGE_PAGES) await check({ path, who: null, theme: "dark", width: 1100, lang });
  await check({ path: "/account", who: "customer", theme: "light", width: 390, lang });
}

// A state that only exists after a click: a plan chosen, with the order form open under it.
for (const lang of ["en", ...OTHER_LANGUAGES]) {
  await check({
    path: "/account",
    who: "customer",
    theme: "dark",
    width: 1100,
    lang,
    note: " plan chosen",
    act: async (page) => {
      await page.locator("#plans ul button").first().click();
      await page.waitForTimeout(600);
    },
  });
}

await browser.close();
console.log(`\n${checked} page views checked, ${failures} violation(s).`);
process.exit(failures ? 1 : 0);
