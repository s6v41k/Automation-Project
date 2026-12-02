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
    // Step 1: password check. Never returns a token directly — a successful
    // call means an OTP email was sent; finish with verifyOtp().
    async login(email, password) {
      await apiFetch("/auth/login", { method: "POST", body: { email, password } });
    },

    async verifyOtp(email, code) {
      const { access_token } = await apiFetch("/auth/verify-otp", {
        method: "POST",
        body: { email, code },
      });
      this.token = access_token;
      sessionStorage.setItem(STORAGE_KEY, access_token);
      await this.fetchMe();
    },

    async register(email, password) {
      await apiFetch("/auth/register", { method: "POST", body: { email, password } });
    },

    async verifyEmail(token) {
      await apiFetch("/auth/verify-email", { method: "POST", body: { token } });
    },

    async resendVerification(email) {
      await apiFetch("/auth/resend-verification", { method: "POST", body: { email } });
    },

    async requestPasswordReset(email) {
      await apiFetch("/auth/request-password-reset", { method: "POST", body: { email } });
    },

    async resetPassword(token, newPassword) {
      await apiFetch("/auth/reset-password", {
        method: "POST",
        body: { token, new_password: newPassword },
      });
    },

    async fetchMe() {
      this.user = await apiFetch("/me", { token: this.token });
    },

    async changePassword(currentPassword, newPassword) {
      await apiFetch("/auth/change-password", {
        method: "POST",
        token: this.token,
        body: { current_password: currentPassword, new_password: newPassword },
      });
    },

    logout() {
      this.token = null;
      this.user = null;
      sessionStorage.removeItem(STORAGE_KEY);
    },
  },
});
