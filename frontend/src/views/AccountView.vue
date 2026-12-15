<script setup>
import { ref, computed, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { useBillingStore } from "../stores/billing";
import PlansSection from "../components/account/PlansSection.vue";
import OrdersSection from "../components/account/OrdersSection.vue";
import PreferencesSection from "../components/account/PreferencesSection.vue";
import DataSection from "../components/account/DataSection.vue";
import PasswordSection from "../components/account/PasswordSection.vue";

const auth = useAuthStore();
const billing = useBillingStore();
const router = useRouter();

const loading = ref(true);
const loadError = ref(false);

async function load() {
  loading.value = true;
  loadError.value = false;
  try {
    await Promise.all([
      auth.fetchMe(),
      billing.fetchProducts(),
      billing.fetchPaymentInfo(),
      billing.fetchMyOrders(),
    ]);
  } catch {
    // An expired session is handled globally (it sends the user to the login
    // page — see onSessionExpired in main.js). Anything else is shown here.
    loadError.value = true;
  } finally {
    loading.value = false;
  }
}

onMounted(load);

const daysUntilExpiry = computed(() => {
  if (!auth.user?.end_date) return null;
  const diffMs = new Date(auth.user.end_date) - new Date();
  return Math.ceil(diffMs / (1000 * 60 * 60 * 24));
});

const expiringSoon = computed(
  () => auth.user?.active && daysUntilExpiry.value !== null && daysUntilExpiry.value <= 30
);

function logout() {
  auth.logout();
  router.push({ name: "login" });
}
</script>

<template>
  <div class="mx-auto max-w-2xl px-6 py-16">
    <p v-if="loading" class="text-slate-500">Loading…</p>

    <div v-else-if="loadError" role="alert">
      <p class="text-red-700">We couldn't load your account.</p>
      <button type="button" class="mt-3 text-sm font-medium text-violet-700 underline" @click="load">
        Try again
      </button>
    </div>

    <div v-else-if="auth.user">
      <div class="flex items-center justify-between">
        <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">My account</h1>
        <span
          :class="[
            'rounded-full px-3 py-1 text-xs font-semibold uppercase tracking-wide',
            auth.user.active ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700',
          ]"
        >
          {{ auth.user.active ? "Active" : "Inactive" }}
        </span>
      </div>

      <p
        v-if="!auth.user.active"
        class="mt-6 rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm text-slate-700"
      >
        You don't have an active plan right now. Choose one below to get access back.
      </p>

      <div
        v-if="expiringSoon"
        role="status"
        class="mt-6 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800"
      >
        <template v-if="daysUntilExpiry >= 0">
          Your plan ends in {{ daysUntilExpiry }} day{{ daysUntilExpiry === 1 ? "" : "s" }}. It won't renew
          by itself — order again below if you want to keep access.
        </template>
        <template v-else>Your plan has ended.</template>
      </div>

      <dl class="mt-8 space-y-4 rounded-2xl border border-slate-200 bg-white p-6">
        <div class="flex justify-between text-sm">
          <dt class="text-slate-600">Email</dt>
          <dd class="font-medium text-slate-900">{{ auth.user.email }}</dd>
        </div>
        <div class="flex justify-between text-sm">
          <dt class="text-slate-600">Plan</dt>
          <dd class="font-medium capitalize text-slate-900">{{ auth.user.product }}</dd>
        </div>
        <div class="flex justify-between text-sm">
          <dt class="text-slate-600">Valid until</dt>
          <dd class="font-medium text-slate-900">{{ auth.user.end_date ?? "—" }}</dd>
        </div>
      </dl>

      <PlansSection />
      <OrdersSection />
      <PreferencesSection />
      <DataSection />
      <PasswordSection />

      <button
        type="button"
        class="mt-10 rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        @click="logout"
      >
        Log out
      </button>
    </div>
  </div>
</template>
