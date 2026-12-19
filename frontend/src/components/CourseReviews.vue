<script setup>
import { computed, onMounted, ref } from "vue";
import { RouterLink } from "vue-router";
import { apiFetch, ApiError } from "../api/client";
import { useAuthStore } from "../stores/auth";
import { useToastStore } from "../stores/toast";
import { formatDay } from "../utils/format";
import StarRating from "./ui/StarRating.vue";
import SwapText from "./ui/SwapText.vue";

// Reviews of one course: the average and a bar per star count, the latest
// reviews, and (for someone who has started the course) a form to write theirs.
const props = defineProps({ courseId: { type: [String, Number], required: true } });
const emit = defineEmits(["changed"]);

const auth = useAuthStore();
const toasts = useToastStore();

const data = ref(null);
const loading = ref(true);
const loadingMore = ref(false);
const error = ref("");

const mine = ref(null); // { can_review, review } for a signed-in customer
const editing = ref(false);
const form = ref({ rating: 0, author: "", text: "" });
const saving = ref(false);
const formError = ref("");
const confirmingRemove = ref(false);
const reporting = ref(null); // id of the review whose reason picker is open
const reported = ref(new Set()); // ids reported in this visit
const bars = ref(false); // flips on after load so the bars grow in

const hasMore = computed(() => data.value && data.value.items.length < data.value.count);
const widest = computed(() => Math.max(1, ...Object.values(data.value?.histogram ?? {})));

async function load(offset = 0) {
  const page = await apiFetch(`/courses/${props.courseId}/reviews?limit=10&offset=${offset}`);
  data.value = offset === 0 ? page : { ...page, items: [...data.value.items, ...page.items] };
}

async function loadMine() {
  if (!auth.isAuthenticated) return;
  mine.value = await apiFetch(`/me/courses/${props.courseId}/review`, { token: auth.token }).catch(() => null);
}

onMounted(async () => {
  try {
    await Promise.all([load(), loadMine()]);
    requestAnimationFrame(() => (bars.value = true));
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not load the reviews.";
  } finally {
    loading.value = false;
  }
});

async function more() {
  loadingMore.value = true;
  try {
    await load(data.value.items.length);
  } finally {
    loadingMore.value = false;
  }
}

function startEditing() {
  const r = mine.value?.review;
  form.value = { rating: r?.rating ?? 0, author: r?.author ?? "", text: r?.text ?? "" };
  formError.value = "";
  editing.value = true;
}

async function save() {
  formError.value = "";
  if (!form.value.rating) {
    formError.value = "Pick a number of stars first.";
    return;
  }
  if (form.value.author.trim().length < 2) {
    formError.value = "Enter the name to show next to your review.";
    return;
  }
  saving.value = true;
  try {
    await apiFetch(`/courses/${props.courseId}/review`, {
      method: "PUT",
      token: auth.token,
      body: { rating: form.value.rating, author: form.value.author, text: form.value.text },
    });
    toasts.success(mine.value?.review ? "Your review is updated." : "Thanks, your review is up.");
    editing.value = false;
    await Promise.all([load(), loadMine()]);
    emit("changed");
  } catch (err) {
    formError.value = err instanceof ApiError ? err.message : "Could not save your review.";
  } finally {
    saving.value = false;
  }
}

const REASONS = [
  { value: "spam", label: "Spam" },
  { value: "abuse", label: "Abusive" },
  { value: "off_topic", label: "Off topic" },
  { value: "other", label: "Other" },
];

async function report(review, reason) {
  try {
    await apiFetch(`/reviews/${review.id}/report`, { method: "POST", token: auth.token, body: { reason } });
    reported.value = new Set([...reported.value, review.id]);
    reporting.value = null;
    toasts.success("Thanks, a member of staff will take a look.");
  } catch (err) {
    formError.value = err instanceof ApiError ? err.message : "Could not send your report.";
    reporting.value = null;
  }
}

async function remove() {
  if (!confirmingRemove.value) {
    confirmingRemove.value = true;
    setTimeout(() => (confirmingRemove.value = false), 4000);
    return;
  }
  confirmingRemove.value = false;
  try {
    await apiFetch(`/courses/${props.courseId}/review`, { method: "DELETE", token: auth.token });
    toasts.success("Your review is removed.");
    editing.value = false;
    await Promise.all([load(), loadMine()]);
    emit("changed");
  } catch (err) {
    formError.value = err instanceof ApiError ? err.message : "Could not remove your review.";
  }
}
</script>

<template>
  <section aria-labelledby="reviews-heading">
    <p class="eyebrow">// Reviews</p>
    <h2 id="reviews-heading" class="font-display mt-1 text-2xl font-bold text-ink">What customers say</h2>

    <div v-if="loading" class="card mt-4 p-6" aria-busy="true">
      <p class="sr-only" role="status">Loading reviews…</p>
      <div class="skeleton h-10 w-40" />
      <div class="skeleton mt-4 h-24 w-full" />
    </div>
    <p v-else-if="error" role="alert" class="notice notice-bad mt-4">{{ error }}</p>

    <template v-else>
      <div class="card ticks mt-4 grid gap-6 p-6 sm:grid-cols-[auto_1fr] sm:gap-10">
        <div class="text-center sm:text-left">
          <p class="font-display text-5xl font-bold text-ink">{{ data.average ?? "—" }}</p>
          <StarRating :model-value="data.average ?? 0" size="h-5 w-5" class="mt-2" :label="data.average ? `${data.average} out of 5 stars` : 'No ratings yet'" />
          <p class="mt-2 font-mono text-xs text-muted">
            {{ data.count === 0 ? "No ratings yet" : `${data.count} ${data.count === 1 ? "rating" : "ratings"}` }}
          </p>
        </div>
        <ul class="space-y-1.5 self-center" aria-label="Ratings by number of stars">
          <li v-for="stars in [5, 4, 3, 2, 1]" :key="stars" class="flex items-center gap-3 font-mono text-xs text-muted">
            <span class="w-9 shrink-0">{{ stars }} ★</span>
            <span class="h-2 flex-1 overflow-hidden rounded-full bg-paper-deep">
              <span
                class="block h-full origin-left rounded-full bg-amber transition-[width] duration-700 ease-out"
                :style="{ width: bars ? `${(data.histogram[stars] / widest) * 100}%` : '0%', transitionDelay: `${(5 - stars) * 70}ms` }"
              />
            </span>
            <span class="w-6 shrink-0 text-right">{{ data.histogram[stars] }}</span>
          </li>
        </ul>
      </div>

      <!-- your review -->
      <div class="card mt-4 p-6">
        <p v-if="!auth.isAuthenticated" class="text-sm text-ink-soft">
          Watched this course?
          <RouterLink :to="{ name: 'login', query: { redirect: `/courses/${props.courseId}` } }" class="link">Log in</RouterLink>
          to leave a review.
        </p>
        <p v-else-if="mine && !mine.can_review" class="text-sm text-ink-soft">
          Reviews come from people who have started the course. Watch a lesson, then come back and tell others what you think.
        </p>
        <Transition v-else-if="mine" name="step" mode="out-in">
          <form v-if="editing" key="form" class="space-y-4" novalidate @submit.prevent="save">
            <div>
              <p class="label">Your rating</p>
              <StarRating v-model="form.rating" editable label="Your rating" />
            </div>
            <div>
              <label for="review-author" class="label">Name shown next to it</label>
              <input id="review-author" v-model="form.author" class="input sm:max-w-xs" maxlength="40" autocomplete="nickname" />
              <p class="mt-1 text-xs text-muted">Public. A first name or a nickname is enough; please don't use your email address.</p>
            </div>
            <div>
              <label for="review-text" class="label">Your thoughts <span class="text-muted">(optional)</span></label>
              <textarea id="review-text" v-model="form.text" class="input min-h-24" maxlength="1000" rows="4" />
              <p class="mt-1 text-right font-mono text-xs text-muted">{{ form.text.length }}/1000</p>
            </div>
            <p v-if="formError" role="alert" class="notice notice-bad">{{ formError }}</p>
            <div class="flex flex-wrap items-center gap-3">
              <button type="submit" class="btn btn-primary btn-sm" :disabled="saving">
                <SwapText :text="saving ? 'Saving…' : mine.review ? 'Save changes' : 'Post review'" />
              </button>
              <button type="button" class="btn btn-ghost btn-sm" @click="editing = false">Cancel</button>
              <button
                v-if="mine.review"
                type="button"
                class="btn btn-sm ml-auto"
                :class="confirmingRemove ? 'btn-danger' : 'btn-ghost'"
                @click="remove"
              >
                {{ confirmingRemove ? "Click again to remove" : "Remove my review" }}
              </button>
            </div>
          </form>
          <div v-else-if="mine.review" key="mine" class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p class="font-mono text-xs uppercase tracking-[0.16em] text-muted">Your review</p>
              <StarRating :model-value="mine.review.rating" class="mt-1" />
            </div>
            <button type="button" class="btn btn-ghost btn-sm" @click="startEditing">Edit</button>
          </div>
          <div v-else key="prompt" class="flex flex-wrap items-center justify-between gap-3">
            <p class="text-sm text-ink-soft">You've started this course. How is it going?</p>
            <button type="button" class="btn btn-primary btn-sm" @click="startEditing">Write a review</button>
          </div>
        </Transition>
      </div>

      <ul v-if="data.items.length" class="mt-4 space-y-3">
        <li v-for="(r, i) in data.items" :key="r.id" class="card rise p-5" :style="{ '--i': Math.min(i, 8) }">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <p class="flex items-center gap-3">
              <StarRating :model-value="r.rating" />
              <span class="text-sm font-medium text-ink">{{ r.author }}</span>
            </p>
            <time class="font-mono text-xs text-muted" :datetime="r.created_at">{{ formatDay(r.created_at) }}</time>
          </div>
          <p v-if="r.text" class="mt-3 whitespace-pre-line text-sm text-ink-soft">{{ r.text }}</p>
          <div v-if="auth.isAuthenticated && r.id !== mine?.review?.id" class="mt-3 text-right text-xs">
            <Transition name="swap" mode="out-in">
              <span v-if="reported.has(r.id)" key="done" class="text-muted">Reported</span>
              <span v-else-if="reporting === r.id" key="pick" class="inline-flex flex-wrap items-center justify-end gap-1.5">
                <span class="text-muted">Why?</span>
                <button
                  v-for="reason in REASONS"
                  :key="reason.value"
                  type="button"
                  class="rounded-full border border-rule-strong px-2.5 py-0.5 font-mono text-[11px] uppercase tracking-wider text-ink-soft transition hover:border-accent hover:text-ink"
                  @click="report(r, reason.value)"
                >
                  {{ reason.label }}
                </button>
                <button type="button" class="px-1 text-muted hover:text-ink" aria-label="Cancel report" @click="reporting = null">×</button>
              </span>
              <button v-else key="link" type="button" class="text-muted underline-offset-2 hover:text-ink hover:underline" @click="reporting = r.id">
                Report
              </button>
            </Transition>
          </div>
        </li>
      </ul>
      <p v-else-if="data.count === 0" class="mt-4 text-sm text-muted">Be the first to review this course.</p>

      <button v-if="hasMore" type="button" class="btn btn-ghost btn-sm mt-3" :disabled="loadingMore" @click="more">
        <SwapText :text="loadingMore ? 'Loading…' : `Show more (${data.count - data.items.length})`" />
      </button>
    </template>
  </section>
</template>
