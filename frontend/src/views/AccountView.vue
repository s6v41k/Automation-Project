<script setup>
import { ref, computed, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { useBillingStore } from "../stores/billing";
import { formatPrice } from "../utils/format";
import { ApiError } from "../api/client";

const auth = useAuthStore();
const billing = useBillingStore();
const router = useRouter();
const loading = ref(true);

const buyingProduct = ref(null);
const buyError = ref(null);

const currentPassword = ref("");
const newPassword = ref("");
const passwordError = ref(null);
const passwordSaved = ref(false);
const changingPassword = ref(false);

onMounted(async () => {
  try {
    await auth.fetchMe();
    await Promise.all([billing.fetchProducts(), billing.fetchMyOrders()]);
  } catch {
    // stale or expired token — force a fresh login
    auth.logout();
    router.push({ name: "login" });
    return;
  }
  loading.value = false;
});

const daysUntilExpiry = computed(() => {
  if (!auth.user?.end_date) return null;
  const diffMs = new Date(auth.user.end_date) - new Date();
  return Math.ceil(diffMs / (1000 * 60 * 60 * 24));
});

const expiringSoon = computed(
  () => auth.user?.active && daysUntilExpiry.value !== null && daysUntilExpiry.value <= 30
);

async function buy(product) {
  buyError.value = null;
  buyingProduct.value = product;
  try {
    await billing.buy(product);
  } catch (err) {
    buyError.value = err instanceof ApiError ? err.message : "Could not start the order.";
  } finally {
    buyingProduct.value = null;
  }
}

async function onChangePassword() {
  passwordError.value = null;
  passwordSaved.value = false;
  changingPassword.value = true;
  try {
    await auth.changePassword(currentPassword.value, newPassword.value);
    passwordSaved.value = true;
    currentPassword.value = "";
    newPassword.value = "";
  } catch (err) {
    passwordError.value = err instanceof ApiError ? err.message : "Could not change the password.";
  } finally {
    changingPassword.value = false;
  }
}

function logout() {
  auth.logout();
  router.push({ name: "login" });
}
</script>

<template>
  <div class="mx-auto max-w-2xl px-6 py-16">
    <p v-if="loading" class="text-slate-400">Loading…</p>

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

      <div
        v-if="expiringSoon"
        class="mt-6 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800"
      >
        <template v-if="daysUntilExpiry >= 0">
          Your subscription expires in {{ daysUntilExpiry }} day{{ daysUntilExpiry === 1 ? "" : "s" }}.
        </template>
        <template v-else> Your subscription has expired. </template>
      </div>

      <dl class="mt-8 space-y-4 rounded-2xl border border-slate-200 bg-white p-6">
        <div class="flex justify-between text-sm">
          <dt class="text-slate-500">Email</dt>
          <dd class="font-medium text-slate-900">{{ auth.user.email }}</dd>
        </div>
        <div class="flex justify-between text-sm">
          <dt class="text-slate-500">Product</dt>
          <dd class="font-medium capitalize text-slate-900">{{ auth.user.product }}</dd>
        </div>
        <div class="flex justify-between text-sm">
          <dt class="text-slate-500">Valid until</dt>
          <dd class="font-medium text-slate-900">{{ auth.user.end_date ?? "—" }}</dd>
        </div>
      </dl>

      <!-- plans -->
      <section class="mt-10">
        <h2 class="text-lg font-semibold text-slate-900">Plans</h2>
        <p class="mt-1 text-sm text-slate-500">
          Buying creates an invoice — it activates once a payment is matched to it.
        </p>
        <p v-if="buyError" class="mt-3 text-sm text-red-600">{{ buyError }}</p>
        <div class="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div
            v-for="p in billing.products"
            :key="p.product"
            class="rounded-xl border border-slate-200 bg-white p-4 text-center"
          >
            <p class="text-xs font-semibold uppercase tracking-wide text-slate-400">{{ p.product }}</p>
            <p class="mt-1 text-lg font-bold text-slate-900">{{ formatPrice(p.price) }}</p>
            <button
              type="button"
              :disabled="buyingProduct === p.product"
              class="mt-3 w-full rounded-lg bg-violet-600 py-1.5 text-xs font-semibold text-white hover:bg-violet-700 disabled:opacity-50"
              @click="buy(p.product)"
            >
              {{ buyingProduct === p.product ? "…" : "Buy" }}
            </button>
          </div>
        </div>
      </section>

      <!-- purchase history -->
      <section class="mt-10">
        <h2 class="text-lg font-semibold text-slate-900">Purchase history</h2>
        <div class="mt-4 overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <table class="w-full text-sm">
            <thead class="bg-slate-50 text-left text-slate-500">
              <tr>
                <th class="px-4 py-2 font-medium">Date</th>
                <th class="px-4 py-2 font-medium">Product</th>
                <th class="px-4 py-2 font-medium">Price</th>
                <th class="px-4 py-2 font-medium">Invoice</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="o in billing.orders" :key="o.id">
                <td class="px-4 py-2">{{ o.order_date }}</td>
                <td class="px-4 py-2 capitalize">{{ o.product }}</td>
                <td class="px-4 py-2">{{ formatPrice(o.price) }}</td>
                <td class="px-4 py-2">
                  <span
                    :class="[
                      'rounded-full px-2 py-0.5 text-xs font-medium capitalize',
                      o.invoice_status === 'paid'
                        ? 'bg-emerald-50 text-emerald-700'
                        : o.invoice_status === 'mismatched'
                          ? 'bg-amber-50 text-amber-700'
                          : 'bg-slate-100 text-slate-600',
                    ]"
                  >
                    {{ o.invoice_status ?? "—" }}
                  </span>
                </td>
              </tr>
              <tr v-if="billing.orders.length === 0">
                <td class="px-4 py-3 text-slate-400" colspan="4">No purchases yet.</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- change password -->
      <section class="mt-10">
        <h2 class="text-lg font-semibold text-slate-900">Change password</h2>
        <form class="mt-4 max-w-sm space-y-3" @submit.prevent="onChangePassword">
          <input
            v-model="currentPassword"
            type="password"
            required
            placeholder="Current password"
            autocomplete="current-password"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-violet-500 focus:outline-none"
          />
          <input
            v-model="newPassword"
            type="password"
            required
            minlength="8"
            placeholder="New password"
            autocomplete="new-password"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-violet-500 focus:outline-none"
          />
          <p v-if="passwordError" class="text-sm text-red-600">{{ passwordError }}</p>
          <p v-if="passwordSaved" class="text-sm text-emerald-600">Password updated.</p>
          <button
            type="submit"
            :disabled="changingPassword"
            class="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            {{ changingPassword ? "Saving…" : "Update password" }}
          </button>
        </form>
      </section>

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
