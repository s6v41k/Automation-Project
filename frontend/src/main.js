import { createApp } from "vue";
import { createPinia } from "pinia";
import App from "./App.vue";
import router from "./router";
import { i18n } from "./i18n";
import tilt from "./directives/tilt";
import { onSessionExpired } from "./api/client";
import { useAuthStore } from "./stores/auth";
// All three fonts are self-hosted (SIL Open Font License): no request to Google
// Fonts, so a visit doesn't send the visitor's IP to a third party before they've
// agreed to anything.
import "@fontsource-variable/inter";
import "@fontsource-variable/space-grotesk";
import "@fontsource-variable/jetbrains-mono";
import "./style.css";

createApp(App).use(createPinia()).use(router).use(i18n).directive("tilt", tilt).mount("#app");

// One place for "your session ended" — whichever page the user was on.
onSessionExpired(() => {
  const auth = useAuthStore();
  if (!auth.isAuthenticated) return;
  auth.logout();
  router.push({
    name: "login",
    query: { redirect: router.currentRoute.value.fullPath, expired: "1" },
  });
});
