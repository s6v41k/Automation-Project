import { defineStore } from "pinia";
import { apiDownload, apiFetch } from "../api/client";
import { useAuthStore } from "./auth";

export const useBillingStore = defineStore("billing", {
  state: () => ({
    products: [],
    orders: [],
    // Where to send the bank transfer — null fields until it's configured —
    // and whether paying by card is switched on.
    paymentInfo: null,
    // The customer's own invite code and what it earned (GET /referrals/me).
    referral: null,
  }),

  actions: {
    async fetchProducts() {
      this.products = await apiFetch("/products");
    },

    async fetchPaymentInfo() {
      this.paymentInfo = await apiFetch("/payment-info");
    },

    async fetchReferral() {
      const auth = useAuthStore();
      this.referral = await apiFetch("/referrals/me", { token: auth.token });
    },

    async fetchMyOrders() {
      const auth = useAuthStore();
      this.orders = await apiFetch("/orders/me", { token: auth.token });
    },

    // `acceptTerms` is the checkout consent box; the server refuses the order
    // without it. Returns the new order so the page can show how to pay it.
    async buy(product, acceptTerms, promoCode = null) {
      const auth = useAuthStore();
      const order = await apiFetch("/orders", {
        method: "POST",
        body: { product, accept_terms: acceptTerms, promo_code: promoCode },
        token: auth.token,
      });
      await this.fetchMyOrders();
      return order;
    },

    // What a promo code does to a plan's price. Throws the server's reason if it can't be used.
    checkPromo(code, product) {
      const auth = useAuthStore();
      // The token lets the server say up front that an invite code is your own, or that you've paid before.
      return apiFetch("/promo/check", { method: "POST", body: { code, product }, token: auth.token });
    },

    // The invoice as a PDF: { blob, filename }.
    downloadInvoice(orderId) {
      const auth = useAuthStore();
      return apiDownload(`/orders/${orderId}/invoice.pdf`, { token: auth.token });
    },

    // The credit note PDF of a refunded order: { blob, filename }.
    downloadCreditNote(orderId) {
      const auth = useAuthStore();
      return apiDownload(`/orders/${orderId}/credit-note.pdf`, { token: auth.token });
    },

    // Hands the customer over to Stripe's payment page. The page we come back to
    // proves nothing: the plan starts when Stripe's webhook reaches the server.
    async payByCard(orderId) {
      const auth = useAuthStore();
      const { url } = await apiFetch(`/orders/${orderId}/checkout`, { method: "POST", token: auth.token });
      window.location.assign(url);
    },

    async cancel(orderId) {
      const auth = useAuthStore();
      await apiFetch(`/orders/${orderId}/cancel`, { method: "POST", token: auth.token });
      await this.fetchMyOrders();
    },
  },
});
