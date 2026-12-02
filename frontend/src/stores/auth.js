import { defineStore } from "pinia";
import { apiFetch } from "../api/client";

// sessionStorage, not localStorage: the token is gone as soon as the tab
// closes, which shrinks the window an XSS payload has to exfiltrate it in
// (localStorage persists indefinitely and is readable by any script that
// runs on the page, even long after the session the token was meant for).
const STORAGE_KEY = "loopcasts_token";

export const useAuthStore = defineStore("auth", {
  state: () => ({
    token: sessionStorage.getItem(STORAGE_KEY),
    user: null,
  }),

  getters: {
    isAuthenticated: (state) => Boolean(state.token),
  },

  actions: {
    async login(email, password) {
      const { access_token } = await apiFetch("/auth/login", {
        method: "POST",
        body: { email, password },
      });
      this.token = access_token;
      sessionStorage.setItem(STORAGE_KEY, access_token);
      await this.fetchMe();
    },

    async fetchMe() {
      this.user = await apiFetch("/me", { token: this.token });
    },

    logout() {
      this.token = null;
      this.user = null;
      sessionStorage.removeItem(STORAGE_KEY);
    },
  },
});
