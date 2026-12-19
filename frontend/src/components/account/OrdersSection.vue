<script setup>
import { ref } from "vue";
import { useBillingStore } from "../../stores/billing";
import { useToastStore } from "../../stores/toast";
import { ApiError } from "../../api/client";
import { saveBlob } from "../../utils/download";
import { formatPrice } from "../../utils/format";
import Icon from "../ui/Icon.vue";
import { t } from "../../i18n";

const billing = useBillingStore();
const toasts = useToastStore();
const cancellingId = ref(null);
const payingId = ref(null);
const downloadingId = ref(null);
const error = ref(null);

// What the invoice status means for the customer, in plain words.
const STATUS = {
  unpaid: { classes: "badge-warn" },
  paid: { classes: "badge-ok" },
  mismatched: { classes: "badge-warn" },
  cancelled: { classes: "badge-muted" },
  refunded: { classes: "badge-muted" },
};

async function downloadInvoice(order) {
  error.value = null;
  downloadingId.value = order.id;
  try {
    const { blob, filename } = await billing.downloadInvoice(order.id);
    saveBlob(blob, filename);
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t("plans.invFailed");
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
    error.value = err instanceof ApiError ? err.message : t("orders.cnFailed");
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
    error.value = err instanceof ApiError ? err.message : t("plans.cardFailed");
    payingId.value = null;
  }
}

async function cancel(order) {
  error.value = null;
  cancellingId.value = order.id;
  try {
    await billing.cancel(order.id);
    toasts.success(t("orders.cancelled", { number: order.invoice_number }));
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t("orders.cancelFailed");
  } finally {
    cancellingId.value = null;
  }
}
</script>

<template>
  <section id="orders" aria-labelledby="orders-heading" class="mt-14 scroll-mt-24">
    <p class="eyebrow">{{ $t("orders.eyebrow") }}</p>
    <h2 id="orders-heading" class="font-display mt-2 text-2xl font-bold tracking-tight text-ink">{{ $t("orders.title") }}</h2>
    <p v-if="error" role="alert" class="msg-error mt-2">{{ error }}</p>

    <div tabindex="0" class="table-wrap mt-5">
      <table>
        <caption class="sr-only">
          {{ $t('orders.caption') }}
        </caption>
        <thead>
          <tr>
            <th scope="col">{{ $t("orders.date") }}</th>
            <th scope="col">{{ $t("plans.plan") }}</th>
            <th scope="col">{{ $t("orders.invoice") }}</th>
            <th scope="col">{{ $t("orders.totalCol") }}</th>
            <th scope="col">{{ $t("orders.statusCol") }}</th>
            <th scope="col"><span class="sr-only">{{ $t("orders.actions") }}</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="o in billing.orders" :key="o.id">
            <td class="whitespace-nowrap font-mono text-xs">{{ o.order_date }}</td>
            <td class="text-ink">
              <span class="capitalize">{{ $t(`plan.${o.product}`, o.product) }}</span>
              <span v-if="o.promo_code" class="block font-mono text-xs text-muted">{{ o.promo_code }}</span>
            </td>
            <td class="whitespace-nowrap font-mono text-xs">{{ o.invoice_number ?? "—" }}</td>
            <td class="whitespace-nowrap font-mono">{{ formatPrice(o.total ?? o.price) }}</td>
            <td>
              <span :class="['badge', (STATUS[o.invoice_status] ?? STATUS.unpaid).classes]">
                {{ STATUS[o.invoice_status] ? $t(`orders.s.${o.invoice_status}`) : "—" }}
              </span>
            </td>
            <td class="text-right">
              <div class="flex flex-wrap justify-end gap-2">
                <button
                  v-if="o.invoice_number && o.invoice_status !== 'cancelled'"
                  type="button"
                  :disabled="downloadingId === o.id"
                  :aria-label="$t('orders.dlInvoiceLabel', { number: o.invoice_number })"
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
                  :aria-label="$t('orders.dlCreditLabel', { number: o.invoice_number })"
                  class="btn btn-ghost btn-sm"
                  @click="downloadCreditNote(o)"
                >
                  <Icon name="download" class="h-3.5 w-3.5" />
                  {{ $t('orders.creditNote') }}
                </button>
                <button
                  v-if="o.invoice_status === 'unpaid' && billing.paymentInfo?.card_enabled"
                  type="button"
                  :disabled="payingId === o.id"
                  :aria-label="$t('orders.payLabel', { number: o.invoice_number })"
                  class="btn btn-primary btn-sm"
                  @click="payByCard(o)"
                >
                  {{ payingId === o.id ? $t("orders.opening") : $t("orders.payCard") }}
                </button>
                <button
                  v-if="o.invoice_status === 'unpaid'"
                  type="button"
                  :disabled="cancellingId === o.id"
                  :aria-label="$t('orders.cancelLabel', { number: o.invoice_number })"
                  class="btn btn-ghost btn-sm"
                  @click="cancel(o)"
                >
                  {{ cancellingId === o.id ? $t("orders.cancelling") : $t("orders.cancel") }}
                </button>
              </div>
            </td>
          </tr>
          <tr v-if="billing.orders.length === 0">
            <td class="py-6 text-center text-muted" colspan="6">{{ $t('orders.none') }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
