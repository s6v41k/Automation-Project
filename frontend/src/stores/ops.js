import { defineStore } from "pinia";
import { apiFetch } from "../api/client";

// Same sessionStorage reasoning as the auth token (see stores/auth.js): gone
// when the tab closes, so it isn't sitting around in storage indefinitely.
const STORAGE_KEY = "loopcasts_ops_key";

export const useOpsStore = defineStore("ops", {
  state: () => ({
    key: sessionStorage.getItem(STORAGE_KEY),
    expiring: [],
    lapsed: [],
    unmatched: [],
    candidatesByPayment: {},
    loading: false,
    error: null,
  }),

  getters: {
    hasKey: (state) => Boolean(state.key),
  },

  actions: {
    setKey(key) {
      this.key = key;
      sessionStorage.setItem(STORAGE_KEY, key);
    },

    clearKey() {
      this.key = null;
      sessionStorage.removeItem(STORAGE_KEY);
      this.expiring = [];
      this.lapsed = [];
      this.unmatched = [];
      this.candidatesByPayment = {};
    },

    async _get(path) {
      return apiFetch(path, { headers: { "x-internal-key": this.key } });
    },

    async _post(path, body) {
      return apiFetch(path, { method: "POST", body, headers: { "x-internal-key": this.key } });
    },

    async fetchAll() {
      this.loading = true;
      this.error = null;
      try {
        const [expiring, lapsed, unmatched] = await Promise.all([
          this._get("/internal/accounts/expiring?within_days=30"),
          this._get("/internal/accounts/lapsed"),
          this._get("/internal/payments/unmatched"),
        ]);
        this.expiring = expiring;
        this.lapsed = lapsed;
        this.unmatched = unmatched;
      } catch (err) {
        if (err.status === 403) {
          this.error = "That key was rejected. Check it and try again.";
          this.clearKey();
        } else {
          this.error = err.message ?? "Could not load ops data.";
        }
      } finally {
        this.loading = false;
      }
    },

    async deactivate(accountId) {
      await this._post(`/internal/accounts/${accountId}/deactivate`);
      this.lapsed = this.lapsed.filter((a) => a.id !== accountId);
    },

    async fetchCandidates(paymentId) {
      const candidates = await this._get(`/internal/payments/${paymentId}/candidates`);
      this.candidatesByPayment = { ...this.candidatesByPayment, [paymentId]: candidates };
    },

    async matchPayment(paymentId, invoiceId) {
      await this._post(`/internal/payments/${paymentId}/match`, { invoice_id: invoiceId, source: "manual" });
      this.unmatched = this.unmatched.filter((p) => p.id !== paymentId);
      const rest = { ...this.candidatesByPayment };
      delete rest[paymentId];
      this.candidatesByPayment = rest;
    },
  },
});
