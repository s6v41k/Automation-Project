<script setup>
import { computed, onMounted, ref } from "vue";
import { useBillingStore } from "../../stores/billing";
import { useToastStore } from "../../stores/toast";
import SwapText from "../ui/SwapText.vue";
import PopNumber from "../ui/PopNumber.vue";
import { t } from "../../i18n";

// Invite friends: your code gives them a discount on a first plan, and you get free days
// once they've paid. Server: GET /referrals/me.
const billing = useBillingStore();
const toasts = useToastStore();
const failed = ref(false);
const copied = ref(false);
const copyError = ref(false);

const info = computed(() => billing.referral);
const link = computed(() => (info.value ? `${window.location.origin}/register?ref=${info.value.code}` : ""));

onMounted(() => billing.fetchReferral().catch(() => (failed.value = true)));

async function copy() {
  copyError.value = false;
  try {
    await navigator.clipboard.writeText(link.value);
    copied.value = true;
    toasts.success(t("invite.copiedToast"));
    setTimeout(() => (copied.value = false), 2000);
  } catch {
    copyError.value = true;
  }
}
</script>

<template>
  <section id="invite" aria-labelledby="invite-heading" class="mt-14 scroll-mt-24">
    <p class="eyebrow">{{ $t("invite.eyebrow") }}</p>
    <h2 id="invite-heading" class="font-display mt-2 text-2xl font-bold tracking-tight text-ink">{{ $t("invite.title") }}</h2>

    <div v-if="info" class="card ticks mt-5 p-6">
      <p class="text-sm text-ink-soft">
        {{ $t("invite.text", { percent: info.percent_off, days: info.reward_days }) }}
      </p>

      <div class="mt-5 flex flex-wrap items-center gap-3">
        <code class="rounded-sm border border-rule-strong bg-paper px-3 py-2 font-mono text-sm text-ink" :aria-label="$t('invite.codeLabel')">{{ info.code }}</code>
        <button type="button" class="btn btn-ghost" @click="copy">
          <SwapText :text="copied ? $t('invite.copied') : $t('invite.copy')" />
        </button>
      </div>
      <p class="hint mt-2 break-all">{{ link }}</p>
      <p v-if="copyError" role="alert" class="msg-error mt-2">{{ $t('invite.copyFailed') }}</p>

      <dl class="mt-6 grid grid-cols-2 gap-4 border-t border-rule pt-5 text-sm">
        <div>
          <dt class="text-muted">{{ $t('invite.friends') }}</dt>
          <dd class="font-display text-2xl font-bold text-ink"><PopNumber :value="info.friends_paid" /></dd>
        </div>
        <div>
          <dt class="text-muted">{{ $t('invite.earned') }}</dt>
          <dd class="font-display text-2xl font-bold text-ink"><PopNumber :value="info.days_earned" /></dd>
        </div>
      </dl>
    </div>
    <div v-else-if="failed" role="alert" class="notice notice-bad mt-5">{{ $t('invite.failed') }}</div>
    <div v-else class="skeleton mt-5 h-44 w-full" aria-hidden="true" />
  </section>
</template>
