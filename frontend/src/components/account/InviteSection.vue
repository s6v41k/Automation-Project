<script setup>
import { computed, onMounted, ref } from "vue";
import { useBillingStore } from "../../stores/billing";
import { useToastStore } from "../../stores/toast";
import SwapText from "../ui/SwapText.vue";
import PopNumber from "../ui/PopNumber.vue";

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
    toasts.success("Invite link copied.");
    setTimeout(() => (copied.value = false), 2000);
  } catch {
    copyError.value = true;
  }
}
</script>

<template>
  <section id="invite" aria-labelledby="invite-heading" class="mt-14 scroll-mt-24">
    <p class="eyebrow">// Invite friends</p>
    <h2 id="invite-heading" class="font-display mt-2 text-2xl font-bold tracking-tight text-ink">Give 10%, get 30 days</h2>

    <div v-if="info" class="card ticks mt-5 p-6">
      <p class="text-sm text-ink-soft">
        A friend who uses your code gets {{ info.percent_off }}% off their first plan. When they've paid, {{ info.reward_days }}
        days are added to your access.
      </p>

      <div class="mt-5 flex flex-wrap items-center gap-3">
        <code class="rounded-sm border border-rule-strong bg-paper px-3 py-2 font-mono text-sm text-ink" aria-label="Your invite code">{{ info.code }}</code>
        <button type="button" class="btn btn-ghost" @click="copy">
          <SwapText :text="copied ? 'Copied' : 'Copy invite link'" />
        </button>
      </div>
      <p class="hint mt-2 break-all">{{ link }}</p>
      <p v-if="copyError" role="alert" class="msg-error mt-2">Could not copy. Select the link and copy it by hand.</p>

      <dl class="mt-6 grid grid-cols-2 gap-4 border-t border-rule pt-5 text-sm">
        <div>
          <dt class="text-muted">Friends who paid</dt>
          <dd class="font-display text-2xl font-bold text-ink"><PopNumber :value="info.friends_paid" /></dd>
        </div>
        <div>
          <dt class="text-muted">Days earned</dt>
          <dd class="font-display text-2xl font-bold text-ink"><PopNumber :value="info.days_earned" /></dd>
        </div>
      </dl>
    </div>
    <div v-else-if="failed" role="alert" class="notice notice-bad mt-5">We couldn't load your invite code.</div>
    <div v-else class="skeleton mt-5 h-44 w-full" aria-hidden="true" />
  </section>
</template>
