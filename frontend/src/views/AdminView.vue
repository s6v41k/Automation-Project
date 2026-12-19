<script setup>
import { computed, ref, onMounted } from "vue";
import { RouterLink } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { useOpsStore } from "../stores/ops";
import { useToastStore } from "../stores/toast";
import AuditLog from "../components/admin/AuditLog.vue";
import ExportPanel from "../components/admin/ExportPanel.vue";
import ReminderPanel from "../components/admin/ReminderPanel.vue";
import ReviewModerator from "../components/admin/ReviewModerator.vue";
import CatalogueManager from "../components/admin/CatalogueManager.vue";
import PromoManager from "../components/admin/PromoManager.vue";
import UsersManager from "../components/admin/UsersManager.vue";
import AuthCard from "../components/ui/AuthCard.vue";
import SwapText from "../components/ui/SwapText.vue";
import Icon from "../components/ui/Icon.vue";

const auth = useAuthStore();
const ops = useOpsStore();
const toasts = useToastStore();
const expandedPaymentId = ref(null);
const busyId = ref(null);
// Rendering every unmatched payment at once makes the page crawl once there are
// hundreds; the oldest first is the order people work through them in anyway.
const PAYMENTS_SHOWN = 25;
const showAllPayments = ref(false);
const visiblePayments = computed(() =>
  showAllPayments.value ? ops.unmatched : ops.unmatched.slice(0, PAYMENTS_SHOWN),
);
const actionError = ref(null);
// Support staff can look after customers; the catalogue, promo codes, payment matching and refunds are for admins.
const isAdmin = computed(() => auth.user?.staff_role === "admin");

// What to show: sign-in prompt, a moment of loading, "not staff", or the dashboard.
const gate = computed(() => {
  if (!auth.isAuthenticated) return "signin";
  if (!auth.user) return "loading";
  return auth.user.is_staff ? "open" : "denied";
});

onMounted(async () => {
  if (auth.isAuthenticated && !auth.user) await auth.fetchMe().catch(() => {});
  if (gate.value === "open") ops.fetchAll();
});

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

async function run(id, action, successMessage) {
  actionError.value = null;
  busyId.value = id;
  try {
    await action();
    toasts.success(successMessage);
  } catch (err) {
    actionError.value = err.message ?? "That didn't work.";
  } finally {
    busyId.value = null;
  }
}

const deactivate = (account) => run(account.id, () => ops.deactivate(account.id), `Deactivated ${account.email}.`);
const match = (paymentId, invoice) =>
  run(paymentId, () => ops.matchPayment(paymentId, invoice.id), `Payment matched to ${invoice.invoice_number}.`);
</script>

<template>
  <!-- One stable root: swapping the root element after unlocking would leave the page
       stuck mid-transition (invisible) under the router's out-in page transition. -->
  <div>
    <!-- who may come in -->
    <AuthCard
      v-if="gate === 'signin'"
      eyebrow="// Staff only"
      title="Ops dashboard"
      subtitle="Sign in with your staff account to open it."
    >
      <RouterLink :to="{ name: 'login', query: { redirect: '/admin' } }" class="btn btn-primary w-full">
        <Icon name="lock" class="h-4 w-4" />
        Sign in
      </RouterLink>
    </AuthCard>

    <div v-else-if="gate === 'loading'" class="mx-auto max-w-5xl px-6 py-14" aria-busy="true">
      <p class="sr-only" role="status">Loading…</p>
      <div class="skeleton h-9 w-56" />
      <div class="skeleton mt-8 h-40 w-full" />
    </div>

    <AuthCard
      v-else-if="gate === 'denied'"
      eyebrow="// Staff only"
      title="No access"
      subtitle="This account isn't a staff account, so it can't open the dashboard."
    >
      <RouterLink to="/account" class="btn btn-ghost w-full">Back to my account</RouterLink>
    </AuthCard>

    <div v-else class="mx-auto max-w-5xl px-6 py-14">
      <div class="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p class="eyebrow">// Staff</p>
          <h1 class="font-display mt-2 text-4xl font-bold tracking-tight text-ink">Ops dashboard</h1>
          <p class="mt-1 text-sm text-ink-soft">
            Read/write view over the same <code class="font-mono text-ink">/internal</code> endpoints the n8n automation calls.
          </p>
        </div>
        <p class="font-mono text-xs text-muted">
          Signed in as {{ auth.user.email }}
          <span class="badge ml-1" :class="isAdmin ? 'badge-accent' : 'badge-muted'">{{ auth.user.staff_role }}</span>
        </p>
      </div>

      <div v-if="ops.loading" class="mt-10 space-y-6" aria-busy="true">
        <p class="sr-only" role="status">Loading…</p>
        <div v-for="n in 3" :key="n" class="skeleton h-40 w-full" />
      </div>

      <p v-else-if="ops.error" role="alert" class="notice notice-bad mt-10">{{ ops.error }}</p>

      <div v-else class="mt-10 space-y-14">
        <p v-if="actionError" role="alert" class="notice notice-bad">{{ actionError }}</p>
        <p v-if="!isAdmin" role="status" class="notice">
          You're signed in as support: you can look after customers and reviews. Changing the catalogue or promo codes,
          matching payments and refunds need an admin.
        </p>

        <!-- expiring -->
        <section aria-labelledby="expiring-heading">
          <p class="eyebrow">// 01 Expiring</p>
          <h2 id="expiring-heading" class="font-display mt-2 text-2xl font-bold text-ink">
            Expiring soon
            <span class="ml-1 font-mono text-sm font-normal text-muted">({{ ops.expiring.length }})</span>
          </h2>
          <p class="mt-1 text-sm text-ink-soft">Within 30 days — n8n already emails these daily.</p>
          <div tabindex="0" class="table-wrap mt-4">
            <table>
              <thead>
                <tr>
                  <th scope="col">Email</th>
                  <th scope="col">Product</th>
                  <th scope="col">Expires</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="a in ops.expiring" :key="a.id">
                  <td class="text-ink">{{ a.email }}</td>
                  <td class="capitalize">{{ a.product }}</td>
                  <td class="font-mono text-xs">{{ a.end_date }}</td>
                </tr>
                <tr v-if="ops.expiring.length === 0">
                  <td class="py-6 text-center text-muted" colspan="3">Nothing expiring soon.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <!-- lapsed -->
        <section aria-labelledby="lapsed-heading">
          <p class="eyebrow">// 02 Lapsed</p>
          <h2 id="lapsed-heading" class="font-display mt-2 text-2xl font-bold text-ink">
            Lapsed, not yet deactivated
            <span class="ml-1 font-mono text-sm font-normal text-muted">({{ ops.lapsed.length }})</span>
          </h2>
          <p class="mt-1 text-sm text-ink-soft">
            Past the grace period — n8n deactivates these daily. Deactivate manually if needed.
          </p>
          <div tabindex="0" class="table-wrap mt-4">
            <table>
              <thead>
                <tr>
                  <th scope="col">Email</th>
                  <th scope="col">Product</th>
                  <th scope="col">Expired</th>
                  <th scope="col"><span class="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="a in ops.lapsed" :key="a.id">
                  <td class="text-ink">{{ a.email }}</td>
                  <td class="capitalize">{{ a.product }}</td>
                  <td class="font-mono text-xs">{{ a.end_date }}</td>
                  <td class="text-right">
                    <button
                      type="button"
                      :disabled="busyId === a.id"
                      :aria-label="`Deactivate ${a.email}`"
                      class="btn btn-danger btn-sm"
                      @click="deactivate(a)"
                    >
                      Deactivate
                    </button>
                  </td>
                </tr>
                <tr v-if="ops.lapsed.length === 0">
                  <td class="py-6 text-center text-muted" colspan="4">Nothing lapsed.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <!-- unmatched payments -->
        <section aria-labelledby="unmatched-heading">
          <p class="eyebrow">// 03 Payments</p>
          <h2 id="unmatched-heading" class="font-display mt-2 text-2xl font-bold text-ink">
            Unmatched payments
            <span class="ml-1 font-mono text-sm font-normal text-muted">({{ ops.unmatched.length }})</span>
          </h2>
          <p class="mt-1 text-sm text-ink-soft">
            n8n tries to auto-match these with AI; anything it isn't confident about ends up here too.
          </p>
          <div tabindex="0" class="table-wrap mt-4">
            <table>
              <thead>
                <tr>
                  <th scope="col">Date</th>
                  <th scope="col">Counterparty</th>
                  <th scope="col">Amount</th>
                  <th scope="col">Remark</th>
                  <th scope="col"><span class="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                <template v-for="p in visiblePayments" :key="p.id">
                  <tr>
                    <td class="whitespace-nowrap font-mono text-xs">{{ p.date }}</td>
                    <td class="text-ink">{{ p.counterparty_name }}</td>
                    <td class="whitespace-nowrap font-mono">€{{ p.amount }}</td>
                    <td>{{ p.remark ?? "—" }}</td>
                    <td class="text-right">
                      <button
                        type="button"
                        :aria-expanded="expandedPaymentId === p.id"
                        class="btn btn-ghost btn-sm"
                        @click="toggleCandidates(p.id)"
                      >
                        {{ expandedPaymentId === p.id ? "Hide" : "Candidates" }}
                      </button>
                    </td>
                  </tr>
                  <tr v-if="expandedPaymentId === p.id">
                    <td colspan="5" class="!bg-paper-deep/50">
                      <div v-if="!ops.candidatesByPayment[p.id]" class="skeleton h-10 w-full" />
                      <p v-else-if="ops.candidatesByPayment[p.id].length === 0" class="text-muted">
                        No candidate invoices in range.
                      </p>
                      <ul v-else class="space-y-2">
                        <li
                          v-for="c in ops.candidatesByPayment[p.id]"
                          :key="c.id"
                          class="flex items-center justify-between gap-3 rounded-md border border-rule bg-panel px-3 py-2"
                        >
                          <span class="text-sm">
                            <span class="font-mono font-medium text-ink">{{ c.invoice_number }}</span>
                            <span class="font-mono text-xs text-muted"> · {{ c.invoice_date }} · €{{ c.amount }}</span>
                            <span class="ml-1 badge badge-muted">{{ c.status }}</span>
                          </span>
                          <button
                            v-if="isAdmin"
                            type="button"
                            :disabled="busyId === p.id"
                            class="btn btn-primary btn-sm"
                            @click="match(p.id, c)"
                          >
                            <SwapText :text="busyId === p.id ? 'Matching…' : 'Match'" />
                          </button>
                        </li>
                      </ul>
                    </td>
                  </tr>
                </template>
                <tr v-if="ops.unmatched.length === 0">
                  <td class="py-6 text-center text-muted" colspan="5">Nothing unmatched.</td>
                </tr>
              </tbody>
            </table>
          </div>
          <button
            v-if="ops.unmatched.length > PAYMENTS_SHOWN"
            type="button"
            class="btn btn-ghost btn-sm mt-3"
            @click="showAllPayments = !showAllPayments"
          >
            {{ showAllPayments ? "Show fewer" : `Show all ${ops.unmatched.length}` }}
          </button>
        </section>

        <CatalogueManager v-if="isAdmin" />
        <UsersManager />
        <PromoManager v-if="isAdmin" />
        <ReminderPanel />
        <ReviewModerator />
        <ExportPanel v-if="isAdmin" />
        <AuditLog />
      </div>
    </div>
  </div>
</template>
