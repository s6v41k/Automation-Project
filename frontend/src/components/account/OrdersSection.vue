<script setup>
import { ref } from "vue";
import { useBillingStore } from "../../stores/billing";
import { ApiError } from "../../api/client";
import { formatPrice } from "../../utils/format";

const billing = useBillingStore();
const cancellingId = ref(null);
const error = ref(null);

// What the invoice status means for the customer, in plain words.
const STATUS = {
  unpaid: { label: "Awaiting payment", classes: "bg-amber-50 text-amber-800" },
  paid: { label: "Paid", classes: "bg-emerald-50 text-emerald-700" },
  mismatched: { label: "Under review", classes: "bg-amber-50 text-amber-800" },
  cancelled: { label: "Cancelled", classes: "bg-slate-100 text-slate-600" },
};

async function cancel(order) {
  error.value = null;
  cancellingId.value = order.id;
  try {
    await billing.cancel(order.id);
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not cancel the order.";
  } finally {
    cancellingId.value = null;
  }
}
</script>

<template>
  <section aria-labelledby="orders-heading" class="mt-10">
    <h2 id="orders-heading" class="text-lg font-semibold text-slate-900">Purchase history</h2>
    <p v-if="error" role="alert" class="mt-2 text-sm text-red-700">{{ error }}</p>

    <div class="mt-4 overflow-x-auto rounded-2xl border border-slate-200 bg-white">
      <table class="w-full text-sm">
        <caption class="sr-only">
          Your orders
        </caption>
        <thead class="bg-slate-50 text-left text-slate-500">
          <tr>
            <th scope="col" class="px-4 py-2 font-medium">Date</th>
            <th scope="col" class="px-4 py-2 font-medium">Plan</th>
            <th scope="col" class="px-4 py-2 font-medium">Invoice</th>
            <th scope="col" class="px-4 py-2 font-medium">Total</th>
            <th scope="col" class="px-4 py-2 font-medium">Status</th>
            <th scope="col" class="px-4 py-2"><span class="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-100">
          <tr v-for="o in billing.orders" :key="o.id">
            <td class="whitespace-nowrap px-4 py-2">{{ o.order_date }}</td>
            <td class="px-4 py-2 capitalize">{{ o.product }}</td>
            <td class="whitespace-nowrap px-4 py-2">{{ o.invoice_number ?? "—" }}</td>
            <td class="whitespace-nowrap px-4 py-2">{{ formatPrice(o.total ?? o.price) }}</td>
            <td class="px-4 py-2">
              <span
                :class="[
                  'rounded-full px-2 py-0.5 text-xs font-medium',
                  (STATUS[o.invoice_status] ?? STATUS.unpaid).classes,
                ]"
              >
                {{ (STATUS[o.invoice_status] ?? { label: "—" }).label }}
              </span>
            </td>
            <td class="px-4 py-2 text-right">
              <button
                v-if="o.invoice_status === 'unpaid'"
                type="button"
                :disabled="cancellingId === o.id"
                :aria-label="`Cancel order ${o.invoice_number}`"
                class="rounded-lg border border-slate-300 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                @click="cancel(o)"
              >
                {{ cancellingId === o.id ? "Cancelling…" : "Cancel order" }}
              </button>
            </td>
          </tr>
          <tr v-if="billing.orders.length === 0">
            <td class="px-4 py-3 text-slate-500" colspan="6">No purchases yet.</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
