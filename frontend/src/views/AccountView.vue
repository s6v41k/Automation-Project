<script setup>
import { computed, nextTick, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { useBillingStore } from "../stores/billing";
import { useToastStore } from "../stores/toast";
import LearningSection from "../components/account/LearningSection.vue";
import CertificatesSection from "../components/account/CertificatesSection.vue";
import PlansSection from "../components/account/PlansSection.vue";
import OrdersSection from "../components/account/OrdersSection.vue";
import InviteSection from "../components/account/InviteSection.vue";
import TeamSection from "../components/account/TeamSection.vue";
import PreferencesSection from "../components/account/PreferencesSection.vue";
import DataSection from "../components/account/DataSection.vue";
import PasswordSection from "../components/account/PasswordSection.vue";
import PopNumber from "../components/ui/PopNumber.vue";
import Icon from "../components/ui/Icon.vue";
import { t } from "../i18n";

const auth = useAuthStore();
const billing = useBillingStore();
const toasts = useToastStore();
const route = useRoute();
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
  settleCardReturn();
  // Arriving via a link like /account#data: the section only exists now.
  await nextTick();
  if (route.hash) document.querySelector(route.hash)?.scrollIntoView({ behavior: "smooth", block: "start" });
}

// Back from Stripe's payment page. The plan starts when Stripe's webhook reaches
// the server, a moment after the customer lands here, so look again a few times.
async function settleCardReturn() {
  const result = route.query.payment;
  if (!result) return;
  router.replace({ query: {}, hash: route.hash });
  if (result === "cancelled") {
    toasts.info(t("acct.cardCancelled"));
    return;
  }
  toasts.info(t("acct.confirming"));
  const unpaid = () => billing.orders.filter((o) => o.invoice_status === "unpaid").length;
  const before = unpaid();
  for (let attempt = 0; attempt < 8; attempt++) {
    await new Promise((resolve) => setTimeout(resolve, 2000));
    try {
      await Promise.all([auth.fetchMe(), billing.fetchMyOrders()]);
    } catch {
      return;
    }
    if (unpaid() < before) {
      toasts.success(t("acct.received"));
      return;
    }
  }
  toasts.info(t("acct.stillConfirming"));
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
  <div class="mx-auto max-w-3xl px-6 py-14">
    <!-- skeleton while loading -->
    <div v-if="loading" aria-busy="true">
      <p class="sr-only" role="status">{{ $t('acct.loading') }}</p>
      <div class="skeleton h-9 w-56" />
      <div class="skeleton mt-8 h-36 w-full" />
      <div class="skeleton mt-10 h-6 w-24" />
      <div class="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div v-for="n in 4" :key="n" class="skeleton h-40" />
      </div>
      <div class="skeleton mt-10 h-48 w-full" />
    </div>

    <div v-else-if="loadError" role="alert" class="notice notice-bad">
      {{ $t('acct.loadFailed') }}
      <button type="button" class="link ml-2 font-medium" @click="load">{{ $t('acct.retry') }}</button>
    </div>

    <div v-else-if="auth.user">
      <div class="rise flex flex-wrap items-end justify-between gap-3">
        <div>
          <p class="eyebrow">{{ $t("acct.eyebrow") }}</p>
          <h1 class="font-display mt-2 text-4xl font-bold tracking-tight text-ink">{{ $t("acct.title") }}</h1>
        </div>
        <span :class="['badge', auth.user.active ? 'badge-ok' : 'badge-bad']">
          {{ auth.user.active ? $t("acct.active") : $t("acct.inactive") }}
        </span>
      </div>

      <p v-if="!auth.user.active" class="notice notice-info rise mt-6" style="--i: 1">
        {{ $t('acct.noPlan') }}
      </p>

      <div v-if="expiringSoon" role="status" class="notice notice-warn rise mt-6" style="--i: 1">
        <template v-if="daysUntilExpiry >= 0">
          {{ $t("acct.endsA") }} <strong class="font-mono"><PopNumber :value="daysUntilExpiry" /></strong>
          {{ daysUntilExpiry === 1 ? $t("acct.dayOne") : $t("acct.dayMany") }}{{ $t("acct.endsB") }}
        </template>
        <template v-else>{{ $t('acct.ended') }}</template>
      </div>

      <dl class="card ticks rise mt-8 divide-y divide-rule" style="--i: 2">
        <div class="flex items-center justify-between gap-4 px-6 py-4 text-sm">
          <dt class="text-muted">{{ $t("auth.email") }}</dt>
          <dd class="truncate font-medium text-ink">{{ auth.user.email }}</dd>
        </div>
        <div class="flex items-center justify-between gap-4 px-6 py-4 text-sm">
          <dt class="text-muted">{{ $t("plans.plan") }}</dt>
          <dd class="font-medium capitalize text-ink">{{ $t(`plan.${auth.user.product}`, auth.user.product) }}</dd>
        </div>
        <div class="flex items-center justify-between gap-4 px-6 py-4 text-sm">
          <dt class="text-muted">{{ $t("acct.validUntil") }}</dt>
          <dd class="font-mono font-medium text-ink">{{ auth.user.end_date ?? "—" }}</dd>
        </div>
      </dl>

      <LearningSection />
      <CertificatesSection />
      <PlansSection />
      <OrdersSection />
      <InviteSection />
      <TeamSection />
      <PreferencesSection />
      <DataSection />
      <PasswordSection />

      <button type="button" class="btn btn-ghost mt-12" @click="logout">
        <Icon name="logout" class="h-4 w-4" />
        {{ $t('menu.logout') }}
      </button>
    </div>
  </div>
</template>
