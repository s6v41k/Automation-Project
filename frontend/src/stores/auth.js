import { defineStore } from "pinia";
import { apiDownload, apiFetch } from "../api/client";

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
    _setToken(token) {
      this.token = token;
      sessionStorage.setItem(STORAGE_KEY, token);
    },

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
      this._setToken(access_token);
      await this.fetchMe();
    },

    // The server also requires acceptTerms === true; the checkbox in the form
    // is a convenience, not the enforcement.
    async register(email, password, acceptTerms) {
      await apiFetch("/auth/register", {
        method: "POST",
        body: { email, password, accept_terms: acceptTerms },
      });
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
      // Changing the password ends every other session; the server hands back
      // a fresh token so this one carries on.
      const { access_token } = await apiFetch("/auth/change-password", {
        method: "POST",
        token: this.token,
        body: { current_password: currentPassword, new_password: newPassword },
      });
      this._setToken(access_token);
    },

    // Send only the switches that changed, e.g. { email_new_courses: true }.
    async setPreferences(changes) {
      this.user = await apiFetch("/me/preferences", {
        method: "PATCH",
        token: this.token,
        body: changes,
      });
    },

    // Resolves to { blob, filename } — the page turns it into a download.
    downloadMyData() {
      return apiDownload("/me/export", { token: this.token });
    },

    async deleteAccount(password) {
      await apiFetch("/me/delete", { method: "POST", token: this.token, body: { password } });
      this.logout();
    },

    // Public (the link in a reminder email is the credential), so no auth token.
    async unsubscribe(token) {
      await apiFetch("/unsubscribe", { method: "POST", body: { token } });
    },

    logout() {
      this.token = null;
      this.user = null;
      sessionStorage.removeItem(STORAGE_KEY);
    },
  },
});
