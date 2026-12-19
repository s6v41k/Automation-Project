<script setup>
import { computed, nextTick, ref } from "vue";
import { RouterLink } from "vue-router";
import { useBillingStore } from "../../stores/billing";
import { useToastStore } from "../../stores/toast";
import { ApiError } from "../../api/client";
import { formatAccessPeriod, formatPrice } from "../../utils/format";
import { forgetInvite, storedInvite } from "../../utils/invite";
import { confettiBurst } from "../../utils/confetti";
import { saveBlob } from "../../utils/download";
import { useShake } from "../../composables/motion";
import AppCheckbox from "../ui/AppCheckbox.vue";
import SwapText from "../ui/SwapText.vue";
import SuccessCheck from "../ui/SuccessCheck.vue";
import Icon from "../ui/Icon.vue";
import { t } from "../../i18n";

const billing = useBillingStore();
const toasts = useToastStore();

const selected = ref(null);
// Deliberately starts unticked — consent has to be an active choice.
const acceptTerms = ref(false);
const placing = ref(false);
const error = ref(null);
const placed = ref(null);
const placedCheck = ref(null);
const downloadingInvoice = ref(false);
const payingByCard = ref(false);
// Promo code: what the customer typed, and what the server says it is worth.
const promoInput = ref("");
const promo = ref(null);
const promoError = ref(null);
const checkingPromo = ref(false);
// The numbers shown in the review: the plan's own, or the discounted ones once a code is applied.
const pricing = computed(() => (promo.value ? promo.value : selected.value));
const invoiceError = ref(null);
const { el: formEl, shake } = useShake();

function select(plan) {
  selected.value = plan;
  removePromo();
  // Arrived through a friend's invite link: put the code in and check it.
  const invite = storedInvite();
  if (invite) {
    promoInput.value = invite;
    applyPromo();
  }
  acceptTerms.value = false;
  error.value = null;
  placed.value = null;
  invoiceError.value = null;
  nextTick(() => document.getElementById("order-review")?.scrollIntoView({ behavior: "smooth", block: "nearest" }));
}

async function applyPromo() {
  promoError.value = null;
  if (!promoInput.value.trim()) return;
  checkingPromo.value = true;
  try {
    promo.value = await billing.checkPromo(promoInput.value, selected.value.product);
  } catch (err) {
    promo.value = null;
    promoError.value = err instanceof ApiError ? err.message : t("plans.checkFailed");
  } finally {
    checkingPromo.value = false;
  }
}

function removePromo() {
  promo.value = null;
  promoInput.value = "";
  promoError.value = null;
}

async function placeOrder() {
  error.value = null;
  placing.value = true;
  try {
    placed.value = await billing.buy(selected.value.product, acceptTerms.value, promo.value?.code ?? null);
    forgetInvite();
    selected.value = null;
    await nextTick();
    if (placedCheck.value) confettiBurst(placedCheck.value);
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t("plans.orderFailed");
    shake();
  } finally {
    placing.value = false;
  }
}

async function payPlacedByCard() {
  invoiceError.value = null;
  payingByCard.value = true;
  try {
    await billing.payByCard(placed.value.id);
  } catch (err) {
    invoiceError.value = err instanceof ApiError ? err.message : t("plans.cardFailed");
    payingByCard.value = false;
  }
}

async function downloadPlacedInvoice() {
  invoiceError.value = null;
  downloadingInvoice.value = true;
  try {
    const { blob, filename } = await billing.downloadInvoice(placed.value.id);
    saveBlob(blob, filename);
  } catch (err) {
    invoiceError.value = err instanceof ApiError ? err.message : t("plans.invFailed");
  } finally {
    downloadingInvoice.value = false;
  }
}

async function copyReference() {
  try {
    await navigator.clipboard.writeText(placed.value.invoice_number);
    toasts.success(t("plans.refCopied"));
  } catch {
    toasts.info(t("plans.refCopyFailed"));
  }
}
</script>

<template>
  <section id="plans" aria-labelledby="plans-heading" class="mt-14 scroll-mt-24">
    <p class="eyebrow">{{ $t("plans.eyebrow") }}</p>
    <h2 id="plans-heading" class="font-display mt-2 text-2xl font-bold tracking-tight text-ink">{{ $t("plans.title") }}</h2>
    <p class="mt-1 text-sm text-ink-soft">
      {{ $t("plans.note") }}
    </p>

    <ul class="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
      <li
        v-for="(plan, i) in billing.products"
        :key="plan.product"
        class="rise"
        :style="{ '--i': i }"
      >
        <div
          :class="[
            'card ticks flex h-full flex-col p-4 transition-shadow',
            selected?.product === plan.product && 'border-accent shadow-[0_0_30px_-8px_rgb(var(--glow)/0.55)]',
          ]"
        >
          <p class="font-mono text-[11px] uppercase tracking-[0.16em] text-accent">{{ $t(`plan.${plan.product}`, plan.product) }}</p>
          <p class="font-display mt-2 text-2xl font-bold text-ink">{{ formatPrice(plan.total) }}</p>
          <p class="text-xs text-muted">{{ $t("plans.inclVat", { net: formatPrice(plan.price), vat: formatPrice(plan.vat_amount) }) }}</p>
          <p class="mt-3 text-xs text-ink-soft">
            {{
              formatAccessPeriod(plan.duration_days)
                ? $t("plans.access", { period: formatAccessPeriod(plan.duration_days) })
                : $t("plans.oneOff")
            }}
          </p>
          <p v-if="plan.seats" class="mt-1 text-xs text-ink-soft">{{ $t("plans.forPeople", { n: plan.seats }) }}</p>
          <button
            type="button"
            :aria-label="
              $t(selected?.product === plan.product ? 'plans.selectedLabel' : 'plans.chooseLabel', {
                plan: $t(`plan.${plan.product}`, plan.product),
              })
            "
            :aria-pressed="selected?.product === plan.product"
            :class="[
              'btn btn-sm mt-auto w-full pt-1',
              selected?.product === plan.product ? 'btn-ghost' : 'btn-primary',
            ]"
            @click="select(plan)"
          >
            <SwapText :text="selected?.product === plan.product ? $t('plans.selected') : $t('plans.choose')" />
          </button>
        </div>
      </li>
    </ul>

    <!-- review + consent before anything is ordered -->
    <Transition name="step">
      <form
        v-if="selected"
        id="order-review"
        ref="formEl"
        aria-labelledby="order-heading"
        class="card ticks mt-6 p-6"
        @submit.prevent="placeOrder"
      >
        <h3 id="order-heading" class="font-display text-lg font-semibold text-ink">{{ $t("plans.review") }}</h3>
        <dl class="mt-4 space-y-2 text-sm">
          <div class="flex justify-between">
            <dt class="text-muted">{{ $t("plans.plan") }}</dt>
            <dd class="font-medium capitalize text-ink">{{ $t(`plan.${selected.product}`, selected.product) }}</dd>
          </div>
          <div class="flex justify-between">
            <dt class="text-muted">{{ $t("plans.exVat") }}</dt>
            <dd class="font-mono text-ink">{{ formatPrice(selected.price) }}</dd>
          </div>
          <Transition name="step">
            <div v-if="promo" class="flex justify-between text-success">
              <dt>{{ $t("plans.promoLine", { code: promo.code, percent: promo.percent_off }) }}</dt>
              <dd class="font-mono">−{{ formatPrice(promo.discount) }}</dd>
            </div>
          </Transition>
          <div class="flex justify-between">
            <dt class="text-muted">{{ $t("plans.vat") }}</dt>
            <dd class="font-mono text-ink">{{ formatPrice(pricing.vat_amount) }}</dd>
          </div>
          <div class="flex justify-between border-t border-rule pt-2 text-base font-semibold">
            <dt class="text-ink">{{ $t("plans.total") }}</dt>
            <dd class="font-mono text-accent">{{ formatPrice(pricing.total) }}</dd>
          </div>
        </dl>

        <div class="mt-5">
          <label for="promo-code" class="label">{{ $t("plans.promoLabel") }} <span class="font-normal text-muted">{{ $t("plans.optional") }}</span></label>
          <div class="mt-1 flex max-w-xs gap-2">
            <input
              id="promo-code"
              v-model="promoInput"
              class="input font-mono uppercase"
              maxlength="30"
              autocomplete="off"
              :disabled="Boolean(promo)"
              @keydown.enter.prevent="applyPromo"
            />
            <button v-if="!promo" type="button" class="btn btn-ghost" :disabled="checkingPromo || !promoInput.trim()" @click="applyPromo">
              {{ checkingPromo ? $t("plans.checking") : $t("plans.apply") }}
            </button>
            <button v-else type="button" class="btn btn-ghost" @click="removePromo">{{ $t('plans.remove') }}</button>
          </div>
          <p v-if="promoError" role="alert" class="msg-error mt-2">{{ promoError }}</p>
          <p v-else-if="promo" role="status" class="hint mt-2 text-success">{{ $t('plans.applied', { percent: promo.percent_off }) }}</p>
        </div>

        <ul class="mt-5 list-disc space-y-1 pl-5 text-sm text-ink-soft marker:text-accent">
          <li v-if="billing.paymentInfo?.card_enabled">{{ $t('plans.b1card') }}</li>
          <li v-else>{{ $t('plans.b1bank') }}</li>
          <li>{{ $t("plans.b2") }}</li>
          <li>{{ $t("plans.b3") }}</li>
          <li v-if="selected.product === 'team'">
            {{ $t("plans.b4", { n: selected.seats }) }}
          </li>
          <li v-if="selected.product === 'team'">
            {{ $t("plans.b5a") }}
            <RouterLink to="/dpa" target="_blank" class="link">{{ $t("legal.dpa") }}</RouterLink> {{ $t("plans.b5b") }}
          </li>
        </ul>

        <div class="mt-5">
          <AppCheckbox id="order-consent" v-model="acceptTerms" required>
            {{ $t("plans.agreeA") }}
            <RouterLink to="/terms" target="_blank" class="link font-medium">{{ $t("legal.terms") }}</RouterLink>
            {{ $t("plans.agreeB") }}
            <RouterLink to="/refunds" target="_blank" class="link font-medium">{{ $t("legal.refunds") }}</RouterLink>{{ $t("plans.agreeC") }}
          </AppCheckbox>
        </div>

        <p v-if="error" role="alert" class="msg-error mt-4">{{ error }}</p>

        <div class="mt-6 flex flex-wrap gap-3">
          <button type="submit" :disabled="placing || !acceptTerms" class="btn btn-primary">
            <SwapText :text="placing ? $t('plans.placing') : $t('plans.order')" />
          </button>
          <button type="button" class="btn btn-ghost" @click="selected = null">{{ $t('plans.cancel') }}</button>
        </div>
      </form>
    </Transition>

    <!-- how to pay, straight after ordering -->
    <Transition name="step">
      <div v-if="placed" role="status" class="card ticks mt-6 border-success/50 p-6">
        <div class="flex items-start gap-4">
          <div ref="placedCheck" class="shrink-0"><SuccessCheck /></div>
          <div class="min-w-0 flex-1 text-sm text-ink-soft">
            <h3 class="font-display text-lg font-semibold text-ink">{{ $t("plans.placed", { number: placed.invoice_number }) }}</h3>
            <div v-if="billing.paymentInfo?.card_enabled" class="mt-3">
              <button type="button" class="btn btn-primary" :disabled="payingByCard" @click="payPlacedByCard">
                {{ payingByCard ? $t("plans.opening") : $t("plans.payCard", { total: formatPrice(placed.total) }) }}
              </button>
              <p class="mt-3">{{ $t("plans.orBank") }}</p>
            </div>
            <p v-else class="mt-2">
              {{ $t("plans.payBankA") }} <strong class="font-mono text-ink">{{ formatPrice(placed.total) }}</strong> {{ $t("plans.payBankB") }}
            </p>

            <dl v-if="billing.paymentInfo?.iban" class="mt-3 space-y-1.5">
              <div class="flex gap-3">
                <dt class="w-24 shrink-0 text-muted">{{ $t("plans.to") }}</dt>
                <dd class="text-ink">{{ billing.paymentInfo.beneficiary }}</dd>
              </div>
              <div class="flex gap-3">
                <dt class="w-24 shrink-0 text-muted">IBAN</dt>
                <dd class="font-mono text-ink">{{ billing.paymentInfo.iban }}</dd>
              </div>
              <div class="flex items-center gap-3">
                <dt class="w-24 shrink-0 text-muted">{{ $t("plans.reference") }}</dt>
                <dd class="flex items-center gap-2 font-mono font-semibold text-accent">
                  {{ placed.invoice_number }}
                  <button
                    type="button"
                    class="rounded p-1 text-muted transition-colors hover:text-accent"
                    :aria-label="$t('plans.copyRef')"
                    @click="copyReference"
                  >
                    <Icon name="copy" class="h-4 w-4" />
                  </button>
                </dd>
              </div>
            </dl>
            <p v-else class="mt-2">
              {{ $t("plans.useRefA") }} <strong class="text-ink">{{ placed.invoice_number }}</strong> {{ $t("plans.useRefB") }}
            </p>

            <p class="mt-3">
              {{ $t("plans.includeRef") }}
            </p>
            <div class="mt-4 flex flex-wrap items-center gap-4">
              <button type="button" class="btn btn-ghost btn-sm" :disabled="downloadingInvoice" @click="downloadPlacedInvoice">
                <Icon name="download" class="h-3.5 w-3.5" />
                {{ $t('plans.dlInvoice') }}
              </button>
              <button type="button" class="link text-sm font-medium" @click="placed = null">{{ $t('plans.dismiss') }}</button>
            </div>
            <p v-if="invoiceError" role="alert" class="msg-error mt-2">{{ invoiceError }}</p>
          </div>
        </div>
      </div>
    </Transition>
  </section>
</template>
