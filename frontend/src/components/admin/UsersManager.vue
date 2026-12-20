<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useOpsStore } from "../../stores/ops";
import { useToastStore } from "../../stores/toast";
import { useAuthStore } from "../../stores/auth";

// Finding a customer and doing the few things only a person does: give them
// more time, switch their account on or off, erase it. Everything is written to the audit log.
const ops = useOpsStore();
const toasts = useToastStore();
const isAdmin = useAuthStore().user?.staff_role === "admin"; // refunds are admin-only

const PAGE = 20;
const query = ref("");
const offset = ref(0);
const first = ref(true); // true until the first answer: skeleton rows instead of "no results"
const refreshing = ref(false);
const error = ref("");
const busyId = ref(null);
const days = ref({}); // id -> number of days to add, per row
const EXTEND_OPTIONS = [7, 30, 90, 365];

// A customer's invoices, opened under their row. Refunding is a two-click action.
const openId = ref(null);
const invoices = ref([]);
const loadingInvoices = ref(false);
const confirmingRefund = ref(null);
const refundNote = ref("");

async function toggleInvoices(user) {
  refundNote.value = "";
  if (openId.value === user.id) {
    openId.value = null;
    return;
  }
  openId.value = user.id;
  invoices.value = [];
  loadingInvoices.value = true;
  try {
    invoices.value = await ops.fetchInvoices(user.id);
  } catch (err) {
    error.value = err.message ?? "Could not load the invoices.";
  } finally {
    loadingInvoices.value = false;
  }
}

async function refund(user, invoice, mode) {
  const key = `${invoice.id}:${mode}`;
  if (confirmingRefund.value !== key) {
    confirmingRefund.value = key;
    setTimeout(() => confirmingRefund.value === key && (confirmingRefund.value = null), 4000);
    return;
  }
  confirmingRefund.value = null;
  await run(
    user,
    async () => {
      const result = await ops.refundInvoice(invoice.id, mode);
      refundNote.value = result.note;
      invoices.value = await ops.fetchInvoices(user.id);
      await load(); // the account may have been switched off
    },
    `${invoice.invoice_number}: €${(mode === "full" ? invoice.refund_full : invoice.refund_proportional).toFixed(2)} refunded.`,
  );
}

// Erasing an account is final, so like a refund it takes a second click.
const confirmingDelete = ref(null);
function erase(user) {
  if (confirmingDelete.value !== user.id) {
    confirmingDelete.value = user.id;
    setTimeout(() => confirmingDelete.value === user.id && (confirmingDelete.value = null), 4000);
    return;
  }
  confirmingDelete.value = null;
  return run(
    user,
    async () => {
      await ops.deleteUser(user.id);
      if (openId.value === user.id) openId.value = null;
      await load();
    },
    `${user.email} was erased.`,
  );
}

const STATUS_BADGE = { paid: "badge-ok", unpaid: "badge-warn", mismatched: "badge-warn", cancelled: "badge-muted", refunded: "badge-muted" };

const from = computed(() => (ops.users.total === 0 ? 0 : offset.value + 1));
const to = computed(() => Math.min(offset.value + PAGE, ops.users.total));

async function load() {
  error.value = "";
  refreshing.value = true;
  try {
    await ops.fetchUsers(query.value, offset.value, PAGE);
  } catch (err) {
    error.value = err.message ?? "Could not load customers.";
  } finally {
    refreshing.value = false;
    first.value = false;
  }
}

// Search as you type, but not on every keystroke.
let timer = null;
watch(query, () => {
  clearTimeout(timer);
  timer = setTimeout(() => {
    offset.value = 0;
    load();
  }, 300);
});
onBeforeUnmount(() => clearTimeout(timer));
onMounted(load);

function page(step) {
  offset.value = Math.max(0, offset.value + step * PAGE);
  load();
}

async function run(user, action, success) {
  error.value = "";
  busyId.value = user.id;
  try {
    await action();
    toasts.success(success);
  } catch (err) {
    error.value = err.message ?? "That didn't work.";
  } finally {
    busyId.value = null;
  }
}

const extend = (user) => {
  const n = days.value[user.id] ?? 30;
  return run(user, () => ops.extendPlan(user.id, n), `${user.email} has ${n} more days.`);
};
const toggle = (user) =>
  run(
    user,
    () => ops.setUserActive(user.id, !user.active),
    user.active ? `${user.email} is switched off.` : `${user.email} is switched on.`,
  );
</script>

<template>
  <section aria-labelledby="users-heading">
    <p class="eyebrow">// 05 Customers</p>
    <h2 id="users-heading" class="font-display mt-2 text-2xl font-bold text-ink">
      Customers
      <span class="ml-1 font-mono text-sm font-normal text-muted">({{ ops.users.total }})</span>
    </h2>

    <div class="mt-4 max-w-sm">
      <label for="user-search" class="label">Search by email</label>
      <input
        id="user-search"
        v-model="query"
        type="search"
        class="input mt-1"
        placeholder="e.g. martens"
        autocomplete="off"
        maxlength="100"
      />
    </div>

    <p v-if="error" role="alert" class="notice notice-bad mt-4">{{ error }}</p>

    <div tabindex="0" class="table-wrap mt-4 transition-opacity duration-200" :class="refreshing && !first && 'opacity-60'" :aria-busy="refreshing">
      <table>
        <thead>
          <tr>
            <th scope="col">Email</th>
            <th scope="col">Plan</th>
            <th scope="col">Status</th>
            <th scope="col">Until</th>
            <th scope="col"><span class="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody>
          <template v-if="first">
            <tr v-for="n in 5" :key="n">
              <td colspan="5"><div class="skeleton h-6 w-full" /></td>
            </tr>
          </template>
          <template v-else>
            <template v-for="u in ops.users.items" :key="u.id">
              <tr class="row-in">
                <td class="text-ink">
                  {{ u.email }}
                  <span v-if="u.is_staff" class="badge badge-warn ml-1">{{ u.staff_role }}</span>
                  <span v-if="!u.email_verified" class="badge badge-muted ml-1">unverified</span>
                </td>
                <td class="capitalize">{{ u.product }}</td>
                <td>
                  <span class="badge" :class="u.active ? 'badge-ok' : 'badge-muted'">{{ u.active ? "Active" : "Off" }}</span>
                </td>
                <td class="whitespace-nowrap font-mono text-xs">{{ u.end_date ?? "—" }}</td>
                <td>
                  <div class="flex flex-wrap items-center justify-end gap-2">
                    <button type="button" class="btn btn-ghost btn-sm" :aria-expanded="openId === u.id" @click="toggleInvoices(u)">
                      {{ openId === u.id ? "Hide orders" : "Orders" }}
                    </button>
                    <label :for="`days-${u.id}`" class="sr-only">Days to add for {{ u.email }}</label>
                    <select
                      :id="`days-${u.id}`"
                      :value="days[u.id] ?? 30"
                      class="input !w-auto !py-1 text-xs"
                      @change="days[u.id] = Number($event.target.value)"
                    >
                      <option v-for="d in EXTEND_OPTIONS" :key="d" :value="d">+{{ d }} days</option>
                    </select>
                    <button
                      type="button"
                      class="btn btn-primary btn-sm"
                      :disabled="busyId === u.id"
                      :aria-label="`Extend ${u.email}`"
                      @click="extend(u)"
                    >
                      Extend
                    </button>
                    <button
                      type="button"
                      class="btn btn-sm"
                      :class="u.active ? 'btn-danger' : 'btn-ghost'"
                      :disabled="busyId === u.id"
                      :aria-label="`${u.active ? 'Switch off' : 'Switch on'} ${u.email}`"
                      @click="toggle(u)"
                    >
                      {{ u.active ? "Switch off" : "Switch on" }}
                    </button>
                    <button
                      v-if="isAdmin && !u.is_staff"
                      type="button"
                      class="btn btn-sm"
                      :class="confirmingDelete === u.id ? 'btn-danger' : 'btn-ghost'"
                      :disabled="busyId === u.id"
                      :aria-label="`Erase ${u.email}`"
                      @click="erase(u)"
                    >
                      {{ confirmingDelete === u.id ? "Click again to erase" : "Erase" }}
                    </button>
                  </div>
                </td>
              </tr>
              <tr v-if="openId === u.id" class="row-in">
                <td colspan="5" class="!bg-paper-deep/60">
                  <div v-if="loadingInvoices" class="skeleton h-6 w-full" />
                  <p v-else-if="invoices.length === 0" class="py-2 text-sm text-muted">No orders yet.</p>
                  <ul v-else class="divide-y divide-rule">
                    <li v-for="inv in invoices" :key="inv.id" class="flex flex-wrap items-center gap-x-5 gap-y-2 py-2.5 text-sm">
                      <span class="font-mono text-xs text-ink">{{ inv.invoice_number }}</span>
                      <span class="capitalize text-ink-soft">{{ inv.product }}</span>
                      <span class="font-mono text-xs">€{{ inv.total.toFixed(2) }}</span>
                      <span class="font-mono text-xs text-muted">{{ inv.invoice_date }}</span>
                      <span class="badge" :class="STATUS_BADGE[inv.status]">{{ inv.status }}</span>
                      <span v-if="inv.paid_by" class="font-mono text-xs text-muted">by {{ inv.paid_by }}</span>
                      <span v-if="inv.status === 'refunded'" class="font-mono text-xs text-muted">
                        €{{ inv.refund_amount.toFixed(2) }} back
                      </span>
                      <span v-if="inv.can_refund && isAdmin" class="ml-auto flex flex-wrap items-center gap-2">
                        <button
                          v-if="inv.refund_proportional"
                          type="button"
                          class="btn btn-sm"
                          :class="confirmingRefund === `${inv.id}:proportional` ? 'btn-danger' : 'btn-ghost'"
                          :disabled="busyId === u.id"
                          :title="`${inv.used_days} of ${inv.period_days} days used`"
                          @click="refund(u, inv, 'proportional')"
                        >
                          {{
                            confirmingRefund === `${inv.id}:proportional`
                              ? "Click again to refund"
                              : `Refund unused part (€${inv.refund_proportional.toFixed(2)})`
                          }}
                        </button>
                        <button
                          type="button"
                          class="btn btn-sm"
                          :class="confirmingRefund === `${inv.id}:full` ? 'btn-danger' : 'btn-ghost'"
                          :disabled="busyId === u.id"
                          @click="refund(u, inv, 'full')"
                        >
                          {{
                            confirmingRefund === `${inv.id}:full`
                              ? "Click again to refund"
                              : `Refund in full (€${inv.refund_full.toFixed(2)})`
                          }}
                        </button>
                      </span>
                    </li>
                  </ul>
                  <p v-if="refundNote" role="status" class="notice notice-ok mt-2">{{ refundNote }}</p>
                </td>
              </tr>
            </template>
            <tr v-if="ops.users.items.length === 0">
              <td class="py-6 text-center text-muted" colspan="5">No customer matches “{{ query }}”.</td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>

    <div v-if="!first && ops.users.total > PAGE" class="mt-3 flex items-center gap-3">
      <button type="button" class="btn btn-ghost btn-sm" :disabled="offset === 0 || refreshing" @click="page(-1)">Previous</button>
      <span class="font-mono text-xs text-muted">{{ from }}–{{ to }} of {{ ops.users.total }}</span>
      <button type="button" class="btn btn-ghost btn-sm" :disabled="to >= ops.users.total || refreshing" @click="page(1)">Next</button>
    </div>
  </section>
</template>

<style scoped>
/* new result rows slide up a little, so a changed list reads as "updated" */
.row-in {
  animation: row-in 0.28s cubic-bezier(0.2, 0.8, 0.2, 1) both;
}
@keyframes row-in {
  from {
    opacity: 0;
    transform: translateY(4px);
  }
}
@media (prefers-reduced-motion: reduce) {
  .row-in {
    animation: none;
  }
}
</style>
