import { ref } from "vue";

// "dark" or "light". The first value was set by public/theme-init.js before the page painted.
const KEY = "loopcasts_theme";
const theme = ref(document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark");

function apply(value) {
  theme.value = value;
  document.documentElement.setAttribute("data-theme", value);
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", value === "light" ? "#f3f7fc" : "#0a1628");
}

export function useTheme() {
  function toggle() {
    const next = theme.value === "light" ? "dark" : "light";
    apply(next);
    try {
      localStorage.setItem(KEY, next);
    } catch {
      /* storage blocked: the choice just lasts until reload */
    }
  }
  return { theme, toggle };
}
