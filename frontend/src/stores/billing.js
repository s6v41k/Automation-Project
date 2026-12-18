import { defineStore } from "pinia";
import { apiDownload, apiFetch } from "../api/client";
import { useAuthStore } from "./auth";

export const useBillingStore = defineStore("billing", {
  state: () => ({
    products: [],
    orders: [],
    // Where to send the bank transfer — null fields until it's configured.
    paymentInfo: null,
  }),

  actions: {
    async fetchProducts() {
      this.products = await apiFetch("/products");
    },

    async fetchPaymentInfo() {
      this.paymentInfo = await apiFetch("/payment-info");
    },

    async fetchMyOrders() {
      const auth = useAuthStore();
      this.orders = await apiFetch("/orders/me", { token: auth.token });
    },

    // `acceptTerms` is the checkout consent box; the server refuses the order
    // without it. Returns the new order so the page can show how to pay it.
    async buy(product, acceptTerms) {
      const auth = useAuthStore();
      const order = await apiFetch("/orders", {
        method: "POST",
        body: { product, accept_terms: acceptTerms },
        token: auth.token,
      });
      await this.fetchMyOrders();
      return order;
    },

    // The invoice as a PDF: { blob, filename }.
    downloadInvoice(orderId) {
      const auth = useAuthStore();
      return apiDownload(`/orders/${orderId}/invoice.pdf`, { token: auth.token });
    },

    async cancel(orderId) {
      const auth = useAuthStore();
      await apiFetch(`/orders/${orderId}/cancel`, { method: "POST", token: auth.token });
      await this.fetchMyOrders();
    },
  },
});
