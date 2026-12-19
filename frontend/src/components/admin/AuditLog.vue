<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { useOpsStore } from "../../stores/ops";
import { formatDateTime } from "../../utils/format";
import SwapText from "../ui/SwapText.vue";

// Who changed what, newest first. Entries come from the staff endpoints and the
// automation (n8n and the MCP server use the internal key and show up as "automation").
const ops = useOpsStore();
const first = ref(true);
const loadingMore = ref(false);
const error = ref("");

const hasMore = computed(() => ops.audit.items.length < ops.audit.total);

async function load(offset = 0) {
  error.value = "";
  loadingMore.value = offset > 0;
  try {
    await ops.fetchAudit(offset);
  } catch (err) {
    error.value = err.message ?? "Could not load the audit log.";
  } finally {
    loadingMore.value = false;
    first.value = false;
  }
}

onMounted(() => load());
// a change made on this page shows up at the top straight away
watch(() => ops.changes, () => load());
</script>

<template>
  <section aria-labelledby="audit-heading">
    <p class="eyebrow">// 09 Audit log</p>
    <h2 id="audit-heading" class="font-display mt-2 text-2xl font-bold text-ink">
      Audit log
      <span class="ml-1 font-mono text-sm font-normal text-muted">({{ ops.audit.total }})</span>
    </h2>
    <p class="mt-1 text-sm text-ink-soft">
      Every change made here or by the automation, with who made it. Entries can't be edited from the site.
    </p>

    <p v-if="error" role="alert" class="notice notice-bad mt-4">{{ error }}</p>

    <div tabindex="0" class="table-wrap mt-4">
      <table>
        <thead>
          <tr>
            <th scope="col">When</th>
            <th scope="col">Who</th>
            <th scope="col">Action</th>
            <th scope="col">Target</th>
            <th scope="col">Detail</th>
          </tr>
        </thead>
        <tbody>
          <template v-if="first">
            <tr v-for="n in 4" :key="n">
              <td colspan="5"><div class="skeleton h-6 w-full" /></td>
            </tr>
          </template>
          <template v-else>
            <tr v-for="e in ops.audit.items" :key="e.id">
              <td class="whitespace-nowrap font-mono text-xs">{{ formatDateTime(e.created_at) }}</td>
              <td class="font-mono text-xs" :class="e.actor.startsWith('staff:') ? 'text-ink' : 'text-muted'">
                {{ e.actor.replace("staff:", "") }}
              </td>
              <td><span class="badge badge-muted font-mono">{{ e.action }}</span></td>
              <td class="whitespace-nowrap font-mono text-xs">{{ e.target }}</td>
              <td class="text-xs">{{ e.detail ?? "—" }}</td>
            </tr>
            <tr v-if="ops.audit.items.length === 0">
              <td class="py-6 text-center text-muted" colspan="5">Nothing has been changed yet.</td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>

    <button v-if="hasMore" type="button" class="btn btn-ghost btn-sm mt-3" :disabled="loadingMore" @click="load(ops.audit.items.length)">
      <SwapText :text="loadingMore ? 'Loading…' : `Show older (${ops.audit.total - ops.audit.items.length} more)`" />
    </button>
  </section>
</template>
