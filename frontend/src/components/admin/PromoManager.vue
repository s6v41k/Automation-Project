<script setup>
import { onMounted, ref } from "vue";
import { useOpsStore } from "../../stores/ops";
import { useToastStore } from "../../stores/toast";
import SwapText from "../ui/SwapText.vue";

// Discount codes customers can type at checkout. Codes are paused, never deleted,
// so an old order still points at a code that exists.
const ops = useOpsStore();
const toasts = useToastStore();

const first = ref(true);
const busy = ref(false);
const error = ref("");
const showNew = ref(false);
const form = ref({ code: "", percent_off: 10, max_uses: "", expires_on: "" });
const today = new Date().toISOString().slice(0, 10);

async function run(action, success) {
  error.value = "";
  busy.value = true;
  try {
    await action();
    if (success) toasts.success(success);
  } catch (err) {
    error.value = err.message ?? "That didn't work.";
  } finally {
    busy.value = false;
  }
}

onMounted(async () => {
  await run(() => ops.fetchPromos());
  first.value = false;
});

async function create() {
  await run(async () => {
    await ops.createPromo({
      code: form.value.code,
      percent_off: Number(form.value.percent_off),
      max_uses: form.value.max_uses === "" ? null : Number(form.value.max_uses),
      expires_on: form.value.expires_on || null,
    });
    form.value = { code: "", percent_off: 10, max_uses: "", expires_on: "" };
    showNew.value = false;
  }, "Code created. It works straight away.");
}

const setActive = (promo, active) =>
  run(() => ops.setPromoActive(promo.id, active), active ? `${promo.code} is live again.` : `${promo.code} is paused.`);

function state(promo) {
  if (!promo.active) return { label: "Paused", cls: "badge-muted" };
  if (promo.expires_on && promo.expires_on < today) return { label: "Expired", cls: "badge-warn" };
  if (promo.max_uses !== null && promo.used_count >= promo.max_uses) return { label: "Used up", cls: "badge-warn" };
  return { label: "Live", cls: "badge-ok" };
}
</script>

<template>
  <section aria-labelledby="promos-heading">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <p class="eyebrow">// 06 Promo codes</p>
        <h2 id="promos-heading" class="font-display mt-2 text-2xl font-bold text-ink">
          Promo codes
          <span class="ml-1 font-mono text-sm font-normal text-muted">({{ ops.promos.length }})</span>
        </h2>
        <p class="mt-1 text-sm text-ink-soft">
          A percentage off any plan, typed by the customer at checkout. VAT is worked out on the discounted price.
        </p>
      </div>
      <button type="button" class="btn btn-ghost btn-sm" :aria-expanded="showNew" @click="showNew = !showNew">
        {{ showNew ? "Cancel" : "New code" }}
      </button>
    </div>

    <p v-if="error" role="alert" class="notice notice-bad mt-4">{{ error }}</p>

    <Transition name="step">
      <form v-if="showNew" class="card mt-4 grid gap-3 p-4 sm:grid-cols-[1fr_6rem_7rem_9rem_auto] sm:items-end" @submit.prevent="create">
        <div>
          <label for="pc-code" class="label">Code</label>
          <input id="pc-code" v-model="form.code" class="input mt-1 font-mono uppercase" required minlength="3" maxlength="30" autocomplete="off" />
        </div>
        <div>
          <label for="pc-percent" class="label">% off</label>
          <input id="pc-percent" v-model="form.percent_off" class="input mt-1 font-mono" type="number" min="1" max="90" required />
        </div>
        <div>
          <label for="pc-uses" class="label">Max uses</label>
          <input id="pc-uses" v-model="form.max_uses" class="input mt-1 font-mono" type="number" min="1" placeholder="no limit" />
        </div>
        <div>
          <label for="pc-expires" class="label">Expires</label>
          <input id="pc-expires" v-model="form.expires_on" class="input mt-1 font-mono" type="date" :min="today" />
        </div>
        <button type="submit" class="btn btn-primary" :disabled="busy"><SwapText :text="busy ? 'Creating…' : 'Create'" /></button>
      </form>
    </Transition>

    <div tabindex="0" class="table-wrap mt-4">
      <table>
        <thead>
          <tr>
            <th scope="col">Code</th>
            <th scope="col">Discount</th>
            <th scope="col">Used</th>
            <th scope="col">Expires</th>
            <th scope="col">Status</th>
            <th scope="col"><span class="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody>
          <template v-if="first">
            <tr v-for="n in 2" :key="n">
              <td colspan="6"><div class="skeleton h-6 w-full" /></td>
            </tr>
          </template>
          <template v-else>
            <tr v-for="p in ops.promos" :key="p.id">
              <td class="font-mono font-medium text-ink">{{ p.code }}</td>
              <td class="font-mono">{{ p.percent_off }}%</td>
              <td class="whitespace-nowrap font-mono text-xs">{{ p.used_count }}{{ p.max_uses !== null ? ` / ${p.max_uses}` : "" }}</td>
              <td class="whitespace-nowrap font-mono text-xs">{{ p.expires_on ?? "never" }}</td>
              <td><span class="badge" :class="state(p).cls">{{ state(p).label }}</span></td>
              <td class="text-right">
                <button
                  v-if="p.active"
                  type="button"
                  class="btn btn-danger btn-sm"
                  :disabled="busy"
                  :aria-label="`Pause ${p.code}`"
                  @click="setActive(p, false)"
                >
                  Pause
                </button>
                <button v-else type="button" class="btn btn-ghost btn-sm" :disabled="busy" :aria-label="`Resume ${p.code}`" @click="setActive(p, true)">
                  Resume
                </button>
              </td>
            </tr>
            <tr v-if="ops.promos.length === 0">
              <td class="py-6 text-center text-muted" colspan="6">No codes yet.</td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
  </section>
</template>
