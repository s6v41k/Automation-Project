// Runs before the page paints, so a light-theme visitor never sees a dark flash.
// Kept as a separate file (not inline) so a strict Content-Security-Policy allows it.
(function () {
  var theme = null;
  try {
    theme = localStorage.getItem("loopcasts_theme");
  } catch (e) {
    /* storage blocked: fall back to the system setting */
  }
  if (theme !== "light" && theme !== "dark") {
    theme = window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
  }
  document.documentElement.setAttribute("data-theme", theme);
  var meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", theme === "light" ? "#f3f7fc" : "#0a1628");
})();
