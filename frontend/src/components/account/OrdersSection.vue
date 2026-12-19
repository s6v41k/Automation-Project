<script setup>
import { ref } from "vue";
import { useBillingStore } from "../../stores/billing";
import { useToastStore } from "../../stores/toast";
import { ApiError } from "../../api/client";
import { saveBlob } from "../../utils/download";
import { formatPrice } from "../../utils/format";
import Icon from "../ui/Icon.vue";

const billing = useBillingStore();
const toasts = useToastStore();
const cancellingId = ref(null);
const payingId = ref(null);
const downloadingId = ref(null);
const error = ref(null);

// What the invoice status means for the customer, in plain words.
const STATUS = {
  unpaid: { label: "Awaiting payment", classes: "badge-warn" },
  paid: { label: "Paid", classes: "badge-ok" },
  mismatched: { label: "Under review", classes: "badge-warn" },
  cancelled: { label: "Cancelled", classes: "badge-muted" },
  refunded: { label: "Refunded", classes: "badge-muted" },
};

async function downloadInvoice(order) {
  error.value = null;
  downloadingId.value = order.id;
  try {
    const { blob, filename } = await billing.downloadInvoice(order.id);
    saveBlob(blob, filename);
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not download the invoice.";
  } finally {
    downloadingId.value = null;
  }
}

async function downloadCreditNote(order) {
  error.value = null;
  downloadingId.value = order.id;
  try {
    const { blob, filename } = await billing.downloadCreditNote(order.id);
    saveBlob(blob, filename);
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not download the credit note.";
  } finally {
    downloadingId.value = null;
  }
}

async function payByCard(order) {
  error.value = null;
  payingId.value = order.id;
  try {
    await billing.payByCard(order.id);
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not open the card payment page.";
    payingId.value = null;
  }
}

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

    <div tabindex="0" class="table-wrap mt-5">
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
            <td class="text-ink">
              <span class="capitalize">{{ o.product }}</span>
              <span v-if="o.promo_code" class="block font-mono text-xs text-muted">{{ o.promo_code }}</span>
            </td>
            <td class="whitespace-nowrap font-mono text-xs">{{ o.invoice_number ?? "—" }}</td>
            <td class="whitespace-nowrap font-mono">{{ formatPrice(o.total ?? o.price) }}</td>
            <td>
              <span :class="['badge', (STATUS[o.invoice_status] ?? STATUS.unpaid).classes]">
                {{ (STATUS[o.invoice_status] ?? { label: "—" }).label }}
              </span>
            </td>
            <td class="text-right">
              <div class="flex flex-wrap justify-end gap-2">
                <button
                  v-if="o.invoice_number && o.invoice_status !== 'cancelled'"
                  type="button"
                  :disabled="downloadingId === o.id"
                  :aria-label="`Download invoice ${o.invoice_number} as PDF`"
                  class="btn btn-ghost btn-sm"
                  @click="downloadInvoice(o)"
                >
                  <Icon name="download" class="h-3.5 w-3.5" />
                  PDF
                </button>
                <button
                  v-if="o.invoice_status === 'refunded'"
                  type="button"
                  :disabled="downloadingId === o.id"
                  :aria-label="`Download the credit note for invoice ${o.invoice_number} as PDF`"
                  class="btn btn-ghost btn-sm"
                  @click="downloadCreditNote(o)"
                >
                  <Icon name="download" class="h-3.5 w-3.5" />
                  Credit note
                </button>
                <button
                  v-if="o.invoice_status === 'unpaid' && billing.paymentInfo?.card_enabled"
                  type="button"
                  :disabled="payingId === o.id"
                  :aria-label="`Pay order ${o.invoice_number} by card`"
                  class="btn btn-primary btn-sm"
                  @click="payByCard(o)"
                >
                  {{ payingId === o.id ? "Opening…" : "Pay by card" }}
                </button>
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
              </div>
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
