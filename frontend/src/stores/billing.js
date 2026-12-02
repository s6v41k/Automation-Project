import { defineStore } from "pinia";
import { apiFetch } from "../api/client";
import { useAuthStore } from "./auth";

export const useBillingStore = defineStore("billing", {
  state: () => ({
    products: [],
    orders: [],
    loading: false,
    error: null,
  }),

  actions: {
    async fetchProducts() {
      this.products = await apiFetch("/products");
    },

    async fetchMyOrders() {
      const auth = useAuthStore();
      this.orders = await apiFetch("/orders/me", { token: auth.token });
    },

    async buy(product) {
      const auth = useAuthStore();
      await apiFetch("/orders", { method: "POST", body: { product }, token: auth.token });
      await this.fetchMyOrders();
    },
  },
});
