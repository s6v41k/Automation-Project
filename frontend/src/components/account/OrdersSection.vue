<script setup>
import { ref } from "vue";
import { useBillingStore } from "../../stores/billing";
import { useToastStore } from "../../stores/toast";
import { ApiError } from "../../api/client";
import { formatPrice } from "../../utils/format";

const billing = useBillingStore();
const toasts = useToastStore();
const cancellingId = ref(null);
const error = ref(null);

// What the invoice status means for the customer, in plain words.
const STATUS = {
  unpaid: { label: "Awaiting payment", classes: "badge-warn" },
  paid: { label: "Paid", classes: "badge-ok" },
  mismatched: { label: "Under review", classes: "badge-warn" },
  cancelled: { label: "Cancelled", classes: "badge-muted" },
};

async function cancel(order) {
  error.value = null;
  cancellingId.value = order.id;
  try {
    await billing.cancel(order.id);
    toasts.success(`Order ${order.invoice_number} cancelled.`);
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not cancel the order.";
  } finally {
    cancellingId.value = null;
  }
}
</script>

<template>
  <section id="orders" aria-labelledby="orders-heading" class="mt-14 scroll-mt-24">
    <p class="eyebrow">// 02 Orders</p>
    <h2 id="orders-heading" class="font-display mt-2 text-2xl font-bold tracking-tight text-ink">Purchase history</h2>
    <p v-if="error" role="alert" class="msg-error mt-2">{{ error }}</p>

    <div class="table-wrap mt-5">
      <table>
        <caption class="sr-only">
          Your orders
        </caption>
        <thead>
          <tr>
            <th scope="col">Date</th>
            <th scope="col">Plan</th>
            <th scope="col">Invoice</th>
            <th scope="col">Total</th>
            <th scope="col">Status</th>
            <th scope="col"><span class="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="o in billing.orders" :key="o.id">
            <td class="whitespace-nowrap font-mono text-xs">{{ o.order_date }}</td>
            <td class="capitalize text-ink">{{ o.product }}</td>
            <td class="whitespace-nowrap font-mono text-xs">{{ o.invoice_number ?? "—" }}</td>
            <td class="whitespace-nowrap font-mono">{{ formatPrice(o.total ?? o.price) }}</td>
            <td>
              <span :class="['badge', (STATUS[o.invoice_status] ?? STATUS.unpaid).classes]">
                {{ (STATUS[o.invoice_status] ?? { label: "—" }).label }}
              </span>
            </td>
            <td class="text-right">
              <button
                v-if="o.invoice_status === 'unpaid'"
                type="button"
                :disabled="cancellingId === o.id"
                :aria-label="`Cancel order ${o.invoice_number}`"
                class="btn btn-ghost btn-sm"
                @click="cancel(o)"
              >
                {{ cancellingId === o.id ? "Cancelling…" : "Cancel order" }}
              </button>
            </td>
          </tr>
          <tr v-if="billing.orders.length === 0">
            <td class="py-6 text-center text-muted" colspan="6">No purchases yet.</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
