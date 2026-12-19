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

const hasMore = computed(() => ops.reviews.items.length < ops.reviews.total);

async function load(offset = 0) {
  error.value = "";
  loadingMore.value = offset > 0;
  try {
    await ops.fetchReviews(offset);
  } catch (err) {
    error.value = err.message ?? "Could not load the reviews.";
  } finally {
    loadingMore.value = false;
    first.value = false;
  }
}

onMounted(() => load());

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
  } catch (err) {
    error.value = err.message ?? "That didn't work.";
  }
}
</script>

<template>
  <section aria-labelledby="reviews-admin-heading">
    <p class="eyebrow">// 07 Reviews</p>
    <h2 id="reviews-admin-heading" class="font-display mt-2 text-2xl font-bold text-ink">
      Reviews
      <span class="ml-1 font-mono text-sm font-normal text-muted">({{ ops.reviews.total }})</span>
    </h2>
    <p class="mt-1 text-sm text-ink-soft">Reviews are public as soon as they're written. Remove spam or abuse here; the removal is logged.</p>

    <p v-if="error" role="alert" class="notice notice-bad mt-4">{{ error }}</p>

    <div class="table-wrap mt-4">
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
              <td class="max-w-xs text-xs">{{ r.text ?? "—" }}</td>
              <td class="text-right">
                <button type="button" class="btn btn-sm" :class="confirming === r.id ? 'btn-danger' : 'btn-ghost'" @click="remove(r)">
                  {{ confirming === r.id ? "Click again to remove" : "Remove" }}
                </button>
              </td>
            </tr>
            <tr v-if="ops.reviews.items.length === 0">
              <td class="py-6 text-center text-muted" colspan="6">No reviews yet.</td>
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
