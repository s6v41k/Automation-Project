<script setup>
import { ref } from "vue";
import { RouterLink } from "vue-router";
import { useBillingStore } from "../../stores/billing";
import { ApiError } from "../../api/client";
import { formatAccessPeriod, formatPrice } from "../../utils/format";

const billing = useBillingStore();

const selected = ref(null);
// Deliberately starts unticked — consent has to be an active choice.
const acceptTerms = ref(false);
const placing = ref(false);
const error = ref(null);
const placed = ref(null);

function select(plan) {
  selected.value = plan;
  acceptTerms.value = false;
  error.value = null;
  placed.value = null;
}

async function placeOrder() {
  error.value = null;
  placing.value = true;
  try {
    placed.value = await billing.buy(selected.value.product, acceptTerms.value);
    selected.value = null;
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not place the order. Please try again.";
  } finally {
    placing.value = false;
  }
}
</script>

<template>
  <section aria-labelledby="plans-heading" class="mt-10">
    <h2 id="plans-heading" class="text-lg font-semibold text-slate-900">Plans</h2>
    <p class="mt-1 text-sm text-slate-600">
      Prices include VAT. Plans don't renew automatically: nothing is charged unless you place an order, and an
      unpaid order can be cancelled any time.
    </p>

    <ul class="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
      <li
        v-for="plan in billing.products"
        :key="plan.product"
        class="flex flex-col rounded-xl border border-slate-200 bg-white p-4"
      >
        <p class="text-xs font-semibold uppercase tracking-wide text-slate-500">{{ plan.product }}</p>
        <p class="mt-1 text-xl font-bold text-slate-900">{{ formatPrice(plan.total) }}</p>
        <p class="text-xs text-slate-500">
          incl. VAT ({{ formatPrice(plan.price) }} + {{ formatPrice(plan.vat_amount) }})
        </p>
        <p class="mt-2 text-xs text-slate-600">
          {{
            formatAccessPeriod(plan.duration_days)
              ? `${formatAccessPeriod(plan.duration_days)} of access`
              : "One-off purchase"
          }}
        </p>
        <button
          type="button"
          :aria-label="`Choose the ${plan.product} plan`"
          class="mt-4 w-full rounded-lg bg-violet-600 py-1.5 text-xs font-semibold text-white hover:bg-violet-700"
          @click="select(plan)"
        >
          Choose
        </button>
      </li>
    </ul>

    <!-- review + consent before anything is ordered -->
    <form
      v-if="selected"
      aria-labelledby="order-heading"
      class="mt-6 rounded-2xl border border-violet-200 bg-white p-6"
      @submit.prevent="placeOrder"
    >
      <h3 id="order-heading" class="font-semibold text-slate-900">Review your order</h3>
      <dl class="mt-3 space-y-1 text-sm">
        <div class="flex justify-between">
          <dt class="text-slate-600">Plan</dt>
          <dd class="font-medium capitalize text-slate-900">{{ selected.product }}</dd>
        </div>
        <div class="flex justify-between">
          <dt class="text-slate-600">Price excl. VAT</dt>
          <dd class="text-slate-900">{{ formatPrice(selected.price) }}</dd>
        </div>
        <div class="flex justify-between">
          <dt class="text-slate-600">VAT</dt>
          <dd class="text-slate-900">{{ formatPrice(selected.vat_amount) }}</dd>
        </div>
        <div class="flex justify-between border-t border-slate-200 pt-1 font-semibold">
          <dt class="text-slate-900">Total to pay</dt>
          <dd class="text-slate-900">{{ formatPrice(selected.total) }}</dd>
        </div>
      </dl>

      <ul class="mt-4 list-disc space-y-1 pl-5 text-sm text-slate-600">
        <li>You'll get an invoice by email and pay it by bank transfer.</li>
        <li>Your plan starts once we've matched your payment (payments are processed daily).</li>
        <li>It does not renew automatically, and you can cancel this order until it's paid.</li>
        <li v-if="selected.product === 'team'">
          For team licences, our
          <RouterLink to="/dpa" target="_blank" class="font-medium text-violet-700 underline">
            Data Processing Agreement
          </RouterLink>
          applies.
        </li>
      </ul>

      <div class="mt-4 flex items-start gap-3">
        <input
          id="order-consent"
          v-model="acceptTerms"
          type="checkbox"
          required
          class="mt-0.5 h-4 w-4 shrink-0 rounded border-slate-500 accent-violet-600"
        />
        <label for="order-consent" class="text-sm text-slate-700">
          I agree to the
          <RouterLink to="/terms" target="_blank" class="font-medium text-violet-700 underline">Terms of Service</RouterLink>
          and the
          <RouterLink to="/refunds" target="_blank" class="font-medium text-violet-700 underline">Refund Policy</RouterLink>, and I ask for access to start as soon as my payment is matched.
        </label>
      </div>

      <p v-if="error" role="alert" class="mt-3 text-sm text-red-700">{{ error }}</p>

      <div class="mt-5 flex flex-wrap gap-3">
        <button
          type="submit"
          :disabled="placing || !acceptTerms"
          class="rounded-lg bg-violet-600 px-4 py-2 text-sm font-semibold text-white hover:bg-violet-700 disabled:opacity-50"
        >
          {{ placing ? "Placing order…" : "Order with obligation to pay" }}
        </button>
        <button
          type="button"
          class="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          @click="selected = null"
        >
          Cancel
        </button>
      </div>
    </form>

    <!-- how to pay, straight after ordering -->
    <div
      v-if="placed"
      role="status"
      class="mt-6 rounded-2xl border border-emerald-200 bg-emerald-50 p-6 text-sm text-emerald-900"
    >
      <h3 class="font-semibold">Order placed — invoice {{ placed.invoice_number }}</h3>
      <p class="mt-2">Pay {{ formatPrice(placed.total) }} by bank transfer:</p>
      <dl v-if="billing.paymentInfo?.iban" class="mt-2 space-y-1">
        <div class="flex gap-2">
          <dt class="w-28 shrink-0 font-medium">To</dt>
          <dd>{{ billing.paymentInfo.beneficiary }}</dd>
        </div>
        <div class="flex gap-2">
          <dt class="w-28 shrink-0 font-medium">IBAN</dt>
          <dd>{{ billing.paymentInfo.iban }}</dd>
        </div>
        <div class="flex gap-2">
          <dt class="w-28 shrink-0 font-medium">Reference</dt>
          <dd class="font-semibold">{{ placed.invoice_number }}</dd>
        </div>
      </dl>
      <p v-else class="mt-2">
        Use <strong>{{ placed.invoice_number }}</strong> as the payment reference. Our bank details are in the
        email we've just sent you.
      </p>
      <p class="mt-3">
        Please include the reference — it's how we match your payment. Your plan starts once we have.
      </p>
      <button
        type="button"
        class="mt-4 text-sm font-medium text-emerald-900 underline"
        @click="placed = null"
      >
        Dismiss
      </button>
    </div>
  </section>
</template>
