<script setup>
// The hero "drawing": how an order becomes access, as a flow diagram. Every step
// here is something the system really does (checkout → invoice → daily payment
// matching → plan activation), so it's decoration that also answers "how does
// buying work?".
const STEPS = [
  { title: "Choose a plan", body: "Prices include VAT. Plans never renew by themselves." },
  { title: "Pay the invoice", body: "A bank transfer, with the invoice number as the reference." },
  { title: "We match your payment", body: "Automatically, every day — and a person checks anything unclear." },
  { title: "Your access starts", body: "We email you before it ends. Nothing is charged automatically." },
];
</script>

<template>
  <aside class="card ticks p-6 shadow-2xl shadow-black/40" aria-labelledby="flow-title">
    <div class="flex items-center justify-between font-mono text-[11px] uppercase tracking-[0.16em] text-muted">
      <span id="flow-title" class="text-ink-soft">How ordering works</span>
      <span>Sheet 01</span>
    </div>

    <ol class="mt-6">
      <li v-for="(step, i) in STEPS" :key="step.title" class="rise relative flex gap-4 pb-7 last:pb-0" :style="{ '--i': i + 3 }">
        <span
          class="relative z-10 flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-accent/60 bg-paper font-mono text-xs font-medium text-accent shadow-[0_0_18px_-4px_rgb(var(--glow)/0.7)]"
        >
          0{{ i + 1 }}
        </span>
        <div class="pt-1.5">
          <p class="font-display text-base font-semibold text-ink">{{ step.title }}</p>
          <p class="mt-0.5 text-sm text-ink-soft">{{ step.body }}</p>
        </div>

        <!-- the dashed line to the next step, with a packet travelling along it -->
        <span v-if="i < STEPS.length - 1" class="connector" aria-hidden="true">
          <i class="packet" :style="{ animationDelay: `${i * 0.7}s` }" />
        </span>
      </li>
    </ol>

    <div class="mt-6 flex items-center justify-between border-t border-rule pt-3 font-mono text-[11px] uppercase tracking-[0.16em] text-muted">
      <span>Scale 1:1</span>
      <span>Rev. 2026-12</span>
    </div>
  </aside>
</template>

<style scoped>
.connector {
  position: absolute;
  left: 19px;
  top: 44px;
  bottom: 4px;
  width: 2px;
  background: linear-gradient(to bottom, rgb(var(--glow) / 0.55) 50%, transparent 50%) 0 0 / 2px 16px repeat-y;
  animation: flow-y 0.9s linear infinite;
}
.packet {
  position: absolute;
  left: -3px;
  top: 0;
  width: 8px;
  height: 8px;
  border-radius: 9999px;
  background: var(--color-accent);
  box-shadow: 0 0 12px 2px rgb(var(--glow) / 0.8);
  animation: packet-y 2.6s ease-in-out infinite;
}
</style>
