<script setup>
import { ref } from "vue";
import { useOpsStore } from "../../stores/ops";
import { useToastStore } from "../../stores/toast";
import { saveBlob } from "../../utils/download";
import SwapText from "../ui/SwapText.vue";

// A month of invoices and credit notes as a CSV for the accountant. Admin only.
const ops = useOpsStore();
const toasts = useToastStore();

const now = new Date();
const month = ref(`${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`);
const busy = ref(false);
const error = ref("");

async function download() {
  error.value = "";
  busy.value = true;
  try {
    const { blob, filename } = await ops.downloadInvoicesCsv(month.value);
    saveBlob(blob, filename);
    toasts.success(`${filename} saved.`);
  } catch (err) {
    error.value = err.message ?? "That didn't work.";
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <section aria-labelledby="export-heading">
    <p class="eyebrow">// 09 Accounting</p>
    <h2 id="export-heading" class="font-display mt-2 text-2xl font-bold text-ink">Accounting export</h2>
    <p class="mt-1 text-sm text-ink-soft">
      Every invoice dated in the month, plus a negative line for each credit note issued in it: net, VAT and total, with the
      customer's company and VAT number. Opens in Excel. Each download is logged.
    </p>
    <div class="card ticks mt-4 flex flex-wrap items-end gap-4 p-6">
      <div>
        <label for="export-month" class="label">Month</label>
        <input id="export-month" v-model="month" type="month" class="input !w-auto" required />
      </div>
      <button type="button" class="btn btn-primary btn-sm" :disabled="busy || !month" @click="download">
        <SwapText :text="busy ? 'Preparing…' : 'Download CSV'" />
      </button>
    </div>
    <p v-if="error" role="alert" class="notice notice-bad mt-4">{{ error }}</p>
  </section>
</template>
