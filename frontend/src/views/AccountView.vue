<script setup>
import { ref, computed, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";

const auth = useAuthStore();
const router = useRouter();
const loading = ref(true);

onMounted(async () => {
  try {
    await auth.fetchMe();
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

      <button
        type="button"
        class="mt-8 rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        @click="logout"
      >
        Log out
      </button>
    </div>
  </div>
</template>
