<script setup>
import { ref } from "vue";
import { useOpsStore } from "../../stores/ops";
import { useToastStore } from "../../stores/toast";
import SwapText from "../ui/SwapText.vue";

// "Carry on with your course" emails. The automation can call this every day on its own;
// here staff can see who would get one and send them by hand. Nobody is emailed twice in
// three weeks, so pressing the button again is harmless.
const ops = useOpsStore();
const toasts = useToastStore();

const busy = ref("");
const error = ref("");
const run = ref(null); // the last answer: { dry_run, sent, failed, items, ... }
const confirming = ref(false);

async function go(dryRun) {
  error.value = "";
  busy.value = dryRun ? "preview" : "send";
  try {
    run.value = await ops.runContinueReminders(dryRun);
    if (!dryRun) {
      toasts.success(run.value.sent ? `Sent ${run.value.sent} reminder${run.value.sent === 1 ? "" : "s"}.` : "Nobody to remind right now.");
    }
  } catch (err) {
    error.value = err.message ?? "That didn't work.";
  } finally {
    busy.value = "";
  }
}

function send() {
  if (!confirming.value) {
    confirming.value = true;
    setTimeout(() => (confirming.value = false), 4000);
    return;
  }
  confirming.value = false;
  go(false);
}
</script>

<template>
  <section aria-labelledby="reminders-heading">
    <p class="eyebrow">// 07 Reminders</p>
    <h2 id="reminders-heading" class="font-display mt-2 text-2xl font-bold text-ink">Course reminders</h2>
    <p class="mt-1 text-sm text-ink-soft">
      Customers with a live plan who stopped partway through a course get one email with a link to their next
      lesson. Only people who left reminders on, and never more than one every three weeks.
    </p>

    <div class="card ticks mt-4 p-6">
      <div class="flex flex-wrap items-center gap-3">
        <button type="button" class="btn btn-ghost btn-sm" :disabled="!!busy" @click="go(true)">
          <SwapText :text="busy === 'preview' ? 'Checking…' : 'Preview who gets one'" />
        </button>
        <button type="button" class="btn btn-sm" :class="confirming ? 'btn-danger' : 'btn-primary'" :disabled="!!busy" @click="send">
          <SwapText :text="busy === 'send' ? 'Sending…' : confirming ? 'Click again to send' : 'Send reminders now'" />
        </button>
      </div>

      <p v-if="error" role="alert" class="notice notice-bad mt-4">{{ error }}</p>

      <Transition name="step" mode="out-in">
        <div v-if="run" :key="`${run.dry_run}-${run.sent}-${run.items.length}`" class="mt-5" role="status">
          <p class="font-mono text-xs text-muted">
            {{ run.dry_run ? "Preview" : `Sent ${run.sent}${run.failed ? `, ${run.failed} failed (will be retried)` : ""}` }}
            · idle for {{ run.idle_days }}+ days
          </p>
          <ul v-if="run.items.length" class="mt-3 divide-y divide-rule rounded border border-rule">
            <li v-for="(item, i) in run.items" :key="item.user_id" class="rise flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-sm" :style="{ '--i': Math.min(i, 8) }">
              <span class="font-mono text-xs text-ink">{{ item.email }}</span>
              <span class="text-xs text-ink-soft">{{ item.course_title }}</span>
              <span class="badge badge-muted font-mono">{{ item.completed }}/{{ item.total }}</span>
            </li>
          </ul>
          <p v-else class="mt-3 text-sm text-muted">Nobody to remind right now.</p>
        </div>
      </Transition>
    </div>
  </section>
</template>
