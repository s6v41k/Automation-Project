<script setup>
import { computed, onMounted, ref } from "vue";
import { useOpsStore } from "../../stores/ops";
import { useToastStore } from "../../stores/toast";
import { formatDateTime } from "../../utils/format";
import StarRating from "../ui/StarRating.vue";
import SwapText from "../ui/SwapText.vue";

// Latest course reviews, newest first. Nothing to approve: reviews are live as
// soon as they are written, and staff remove the ones that don't belong.
const ops = useOpsStore();
const toasts = useToastStore();

const first = ref(true);
const loadingMore = ref(false);
const error = ref("");
const confirming = ref(null);
const reportedOnly = ref(false);

const hasMore = computed(() => ops.reviews.items.length < ops.reviews.total);

async function load(offset = 0) {
  error.value = "";
  loadingMore.value = offset > 0;
  try {
    await ops.fetchReviews(offset, reportedOnly.value);
  } catch (err) {
    error.value = err.message ?? "Could not load the reviews.";
  } finally {
    loadingMore.value = false;
    first.value = false;
  }
}

onMounted(() => load());

function show(onlyReported) {
  reportedOnly.value = onlyReported;
  load();
}

async function keep(review) {
  try {
    await ops.dismissReports(review.id);
    toasts.success("Reports cleared. The review stays.");
    await load();
  } catch (err) {
    error.value = err.message ?? "That didn't work.";
  }
}

async function remove(review) {
  if (confirming.value !== review.id) {
    confirming.value = review.id;
    setTimeout(() => confirming.value === review.id && (confirming.value = null), 4000);
    return;
  }
  confirming.value = null;
  try {
    await ops.removeReview(review.id);
    toasts.success("Review removed.");
    await load();
  } catch (err) {
    error.value = err.message ?? "That didn't work.";
  }
}
</script>

<template>
  <section aria-labelledby="reviews-admin-heading">
    <p class="eyebrow">// 08 Reviews</p>
    <h2 id="reviews-admin-heading" class="font-display mt-2 text-2xl font-bold text-ink">
      Reviews
      <span class="ml-1 font-mono text-sm font-normal text-muted">({{ ops.reviews.total }})</span>
    </h2>
    <p class="mt-1 text-sm text-ink-soft">Reviews are public as soon as they're written. Customers can report one; remove spam or abuse here, or keep a review and clear its reports. Both are logged.</p>

    <div class="mt-4 flex gap-2" role="group" aria-label="Which reviews to show">
      <button
        v-for="tab in [{ only: false, label: 'All' }, { only: true, label: `Reported (${ops.reviews.reported})` }]"
        :key="String(tab.only)"
        type="button"
        :aria-pressed="reportedOnly === tab.only"
        :class="[
          'rounded-full border px-3.5 py-1.5 font-mono text-xs font-medium uppercase tracking-wider transition',
          reportedOnly === tab.only ? 'border-accent bg-accent/15 text-accent' : 'border-rule-strong text-ink-soft hover:border-accent/70 hover:text-ink',
        ]"
        @click="show(tab.only)"
      >
        {{ tab.label }}
      </button>
    </div>

    <p v-if="error" role="alert" class="notice notice-bad mt-4">{{ error }}</p>

    <div tabindex="0" class="table-wrap mt-4">
      <table>
        <thead>
          <tr>
            <th scope="col">When</th>
            <th scope="col">Course</th>
            <th scope="col">Rating</th>
            <th scope="col">Name shown</th>
            <th scope="col">Text</th>
            <th scope="col"><span class="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody>
          <template v-if="first">
            <tr v-for="n in 3" :key="n">
              <td colspan="6"><div class="skeleton h-6 w-full" /></td>
            </tr>
          </template>
          <template v-else>
            <tr v-for="r in ops.reviews.items" :key="r.id">
              <td class="whitespace-nowrap font-mono text-xs">{{ formatDateTime(r.created_at) }}</td>
              <td class="text-xs">{{ r.course_title }}</td>
              <td><StarRating :model-value="r.rating" /></td>
              <td class="text-xs">{{ r.author }}</td>
              <td class="max-w-xs text-xs">
                {{ r.text ?? "—" }}
                <span v-if="r.reports" class="badge badge-warn mt-1 block w-fit font-mono">
                  {{ r.reports }} {{ r.reports === 1 ? "report" : "reports" }}: {{ r.reasons.join(", ").replaceAll("_", " ") }}
                </span>
              </td>
              <td class="space-x-2 whitespace-nowrap text-right">
                <button v-if="r.reports" type="button" class="btn btn-ghost btn-sm" @click="keep(r)">Keep</button>
                <button type="button" class="btn btn-sm" :class="confirming === r.id ? 'btn-danger' : 'btn-ghost'" @click="remove(r)">
                  {{ confirming === r.id ? "Click again to remove" : "Remove" }}
                </button>
              </td>
            </tr>
            <tr v-if="ops.reviews.items.length === 0">
              <td class="py-6 text-center text-muted" colspan="6">{{ reportedOnly ? 'Nothing has been reported.' : 'No reviews yet.' }}</td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>

    <button v-if="hasMore" type="button" class="btn btn-ghost btn-sm mt-3" :disabled="loadingMore" @click="load(ops.reviews.items.length)">
      <SwapText :text="loadingMore ? 'Loading…' : `Show older (${ops.reviews.total - ops.reviews.items.length} more)`" />
    </button>
  </section>
</template>
