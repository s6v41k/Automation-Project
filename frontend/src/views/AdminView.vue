<script setup>
import { ref, onMounted } from "vue";
import { useOpsStore } from "../stores/ops";

const ops = useOpsStore();
const keyInput = ref("");
const expandedPaymentId = ref(null);
const busyId = ref(null);

onMounted(() => {
  if (ops.hasKey) ops.fetchAll();
});

function submitKey() {
  if (!keyInput.value.trim()) return;
  ops.setKey(keyInput.value.trim());
  keyInput.value = "";
  ops.fetchAll();
}

function changeKey() {
  ops.clearKey();
}

async function toggleCandidates(paymentId) {
  if (expandedPaymentId.value === paymentId) {
    expandedPaymentId.value = null;
    return;
  }
  expandedPaymentId.value = paymentId;
  if (!ops.candidatesByPayment[paymentId]) {
    await ops.fetchCandidates(paymentId);
  }
}

async function deactivate(accountId) {
  busyId.value = accountId;
  try {
    await ops.deactivate(accountId);
  } finally {
    busyId.value = null;
  }
}

async function match(paymentId, invoiceId) {
  busyId.value = paymentId;
  try {
    await ops.matchPayment(paymentId, invoiceId);
  } finally {
    busyId.value = null;
  }
}
</script>

<template>
  <div class="mx-auto max-w-5xl px-6 py-16">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Ops dashboard</h1>
      <button
        v-if="ops.hasKey"
        type="button"
        class="text-sm text-slate-500 hover:text-slate-900"
        @click="changeKey"
      >
        Change key
      </button>
    </div>
    <p class="mt-1 text-sm text-slate-500">
      Read/write view over the same <code>/internal</code> endpoints the n8n automation calls.
    </p>

    <!-- key gate -->
    <div v-if="!ops.hasKey" class="mt-16 flex justify-center">
      <form
        class="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-8 shadow-sm shadow-slate-900/5"
        @submit.prevent="submitKey"
      >
        <div class="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-violet-100">
          <svg viewBox="0 0 24 24" fill="none" class="h-6 w-6 text-violet-600" aria-hidden="true">
            <path
              d="M7 11V7a5 5 0 0 1 10 0v4M6 11h12a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-8a1 1 0 0 1 1-1Z"
              stroke="currentColor"
              stroke-width="1.75"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
        </div>

        <h2 class="mt-4 text-center text-lg font-semibold text-slate-900">Staff access only</h2>
        <p class="mt-1 text-center text-sm text-slate-500">
          Paste the internal API key to unlock the dashboard.
        </p>

        <label class="mt-6 block text-sm font-medium text-slate-700" for="ops-key">
          Internal API key
        </label>
        <input
          id="ops-key"
          v-model="keyInput"
          type="password"
          placeholder="••••••••••••••••••••"
          autofocus
          class="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm placeholder:text-slate-300 focus:border-violet-500 focus:outline-none focus:ring-2 focus:ring-violet-100"
        />
        <button
          type="submit"
          class="mt-5 flex w-full items-center justify-center gap-2 rounded-lg bg-violet-600 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-violet-700"
        >
          Unlock dashboard
          <svg viewBox="0 0 24 24" fill="none" class="h-4 w-4" aria-hidden="true">
            <path
              d="M5 12h14m-6-6 6 6-6 6"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
        </button>

        <p class="mt-5 text-center text-xs text-slate-400">
          Same value as <code class="rounded bg-slate-100 px-1 py-0.5">INTERNAL_API_KEY</code> in
          <code class="rounded bg-slate-100 px-1 py-0.5">.env</code> — the key n8n already uses.
        </p>
      </form>
    </div>

    <template v-else>
      <p v-if="ops.loading" class="mt-12 text-slate-400">Loading…</p>
      <p v-else-if="ops.error" class="mt-12 text-red-600">{{ ops.error }}</p>

      <div v-else class="mt-10 space-y-12">
        <!-- expiring -->
        <section>
          <h2 class="text-lg font-semibold text-slate-900">
            Expiring soon
            <span class="ml-1 text-sm font-normal text-slate-400">({{ ops.expiring.length }})</span>
          </h2>
          <p class="mt-1 text-sm text-slate-500">Within 30 days — n8n already emails these daily.</p>
          <div class="mt-4 overflow-hidden rounded-2xl border border-slate-200 bg-white">
            <table class="w-full text-sm">
              <thead class="bg-slate-50 text-left text-slate-500">
                <tr>
                  <th class="px-4 py-2 font-medium">Email</th>
                  <th class="px-4 py-2 font-medium">Product</th>
                  <th class="px-4 py-2 font-medium">Expires</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                <tr v-for="a in ops.expiring" :key="a.id">
                  <td class="px-4 py-2">{{ a.email }}</td>
                  <td class="px-4 py-2 capitalize">{{ a.product }}</td>
                  <td class="px-4 py-2">{{ a.end_date }}</td>
                </tr>
                <tr v-if="ops.expiring.length === 0">
                  <td class="px-4 py-3 text-slate-400" colspan="3">Nothing expiring soon.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <!-- lapsed -->
        <section>
          <h2 class="text-lg font-semibold text-slate-900">
            Lapsed, not yet deactivated
            <span class="ml-1 text-sm font-normal text-slate-400">({{ ops.lapsed.length }})</span>
          </h2>
          <p class="mt-1 text-sm text-slate-500">
            Past the grace period — n8n deactivates these daily. Deactivate manually if needed.
          </p>
          <div class="mt-4 overflow-hidden rounded-2xl border border-slate-200 bg-white">
            <table class="w-full text-sm">
              <thead class="bg-slate-50 text-left text-slate-500">
                <tr>
                  <th class="px-4 py-2 font-medium">Email</th>
                  <th class="px-4 py-2 font-medium">Product</th>
                  <th class="px-4 py-2 font-medium">Expired</th>
                  <th class="px-4 py-2"></th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                <tr v-for="a in ops.lapsed" :key="a.id">
                  <td class="px-4 py-2">{{ a.email }}</td>
                  <td class="px-4 py-2 capitalize">{{ a.product }}</td>
                  <td class="px-4 py-2">{{ a.end_date }}</td>
                  <td class="px-4 py-2 text-right">
                    <button
                      type="button"
                      :disabled="busyId === a.id"
                      class="rounded-lg border border-red-200 px-3 py-1 text-xs font-medium text-red-700 hover:bg-red-50 disabled:opacity-50"
                      @click="deactivate(a.id)"
                    >
                      Deactivate
                    </button>
                  </td>
                </tr>
                <tr v-if="ops.lapsed.length === 0">
                  <td class="px-4 py-3 text-slate-400" colspan="4">Nothing lapsed.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <!-- unmatched payments -->
        <section>
          <h2 class="text-lg font-semibold text-slate-900">
            Unmatched payments
            <span class="ml-1 text-sm font-normal text-slate-400">({{ ops.unmatched.length }})</span>
          </h2>
          <p class="mt-1 text-sm text-slate-500">
            n8n tries to auto-match these with AI; anything it isn't confident about ends up here too.
          </p>
          <div class="mt-4 overflow-hidden rounded-2xl border border-slate-200 bg-white">
            <table class="w-full text-sm">
              <thead class="bg-slate-50 text-left text-slate-500">
                <tr>
                  <th class="px-4 py-2 font-medium">Date</th>
                  <th class="px-4 py-2 font-medium">Counterparty</th>
                  <th class="px-4 py-2 font-medium">Amount</th>
                  <th class="px-4 py-2 font-medium">Remark</th>
                  <th class="px-4 py-2"></th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                <template v-for="p in ops.unmatched" :key="p.id">
                  <tr>
                    <td class="px-4 py-2">{{ p.date }}</td>
                    <td class="px-4 py-2">{{ p.counterparty_name }}</td>
                    <td class="px-4 py-2">€{{ p.amount }}</td>
                    <td class="px-4 py-2 text-slate-500">{{ p.remark ?? "—" }}</td>
                    <td class="px-4 py-2 text-right">
                      <button
                        type="button"
                        class="rounded-lg border border-slate-300 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        @click="toggleCandidates(p.id)"
                      >
                        {{ expandedPaymentId === p.id ? "Hide" : "Candidates" }}
                      </button>
                    </td>
                  </tr>
                  <tr v-if="expandedPaymentId === p.id">
                    <td colspan="5" class="bg-slate-50 px-4 py-3">
                      <p v-if="!ops.candidatesByPayment[p.id]" class="text-slate-400">Loading…</p>
                      <p v-else-if="ops.candidatesByPayment[p.id].length === 0" class="text-slate-400">
                        No candidate invoices in range.
                      </p>
                      <ul v-else class="space-y-2">
                        <li
                          v-for="c in ops.candidatesByPayment[p.id]"
                          :key="c.id"
                          class="flex items-center justify-between rounded-lg border border-slate-200 bg-white px-3 py-2"
                        >
                          <span>
                            <span class="font-medium">{{ c.invoice_number }}</span>
                            · {{ c.invoice_date }} · €{{ c.amount }}
                            <span class="text-slate-400">({{ c.status }})</span>
                          </span>
                          <button
                            type="button"
                            :disabled="busyId === p.id"
                            class="rounded-lg bg-violet-600 px-3 py-1 text-xs font-medium text-white hover:bg-violet-700 disabled:opacity-50"
                            @click="match(p.id, c.id)"
                          >
                            Match
                          </button>
                        </li>
                      </ul>
                    </td>
                  </tr>
                </template>
                <tr v-if="ops.unmatched.length === 0">
                  <td class="px-4 py-3 text-slate-400" colspan="5">Nothing unmatched.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </template>
  </div>
</template>
