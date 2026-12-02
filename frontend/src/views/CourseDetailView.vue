<script setup>
import { ref, onMounted } from "vue";
import { RouterLink } from "vue-router";
import { apiFetch, ApiError } from "../api/client";
import { formatDuration, formatPrice } from "../utils/format";

const props = defineProps({
  id: { type: [String, Number], required: true },
});

const course = ref(null);
const loading = ref(true);
const error = ref(null);

onMounted(async () => {
  try {
    course.value = await apiFetch(`/courses/${props.id}`);
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not load this course.";
  } finally {
    loading.value = false;
  }
});
</script>

<template>
  <div class="mx-auto max-w-3xl px-6 py-16">
    <RouterLink to="/" class="text-sm font-medium text-violet-600 hover:text-violet-700">
      &larr; Back to courses
    </RouterLink>

    <p v-if="loading" class="mt-8 text-slate-400">Loading…</p>
    <p v-else-if="error" class="mt-8 text-red-600">{{ error }}</p>

    <div v-else-if="course" class="mt-6">
      <span
        class="inline-block rounded-full bg-violet-50 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-violet-700"
      >
        {{ course.level }}
      </span>

      <h1 class="mt-4 text-3xl font-extrabold tracking-tight text-slate-900">
        {{ course.title }}
      </h1>

      <dl class="mt-8 grid grid-cols-3 gap-6 border-y border-slate-200 py-6">
        <div>
          <dt class="text-xs font-medium uppercase tracking-wide text-slate-400">Videos</dt>
          <dd class="mt-1 text-lg font-semibold text-slate-900">{{ course.num_videos ?? "—" }}</dd>
        </div>
        <div>
          <dt class="text-xs font-medium uppercase tracking-wide text-slate-400">Duration</dt>
          <dd class="mt-1 text-lg font-semibold text-slate-900">
            {{ formatDuration(course.total_duration) }}
          </dd>
        </div>
        <div>
          <dt class="text-xs font-medium uppercase tracking-wide text-slate-400">Price</dt>
          <dd class="mt-1 text-lg font-semibold text-slate-900">{{ formatPrice(course.price) }}</dd>
        </div>
      </dl>
    </div>
  </div>
</template>
