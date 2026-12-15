<script setup>
import { ref, onMounted } from "vue";
import { RouterLink } from "vue-router";
import { apiFetch, ApiError } from "../api/client";
import { formatDuration } from "../utils/format";
import { useAuthStore } from "../stores/auth";

const props = defineProps({
  id: { type: [String, Number], required: true },
});

const auth = useAuthStore();
const course = ref(null);
const loading = ref(true);
const error = ref(null);

onMounted(async () => {
  try {
    course.value = await apiFetch(`/courses/${props.id}`);
    if (auth.isAuthenticated && !auth.user) {
      await auth.fetchMe().catch(() => {});
    }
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

    <p v-if="loading" class="mt-8 text-slate-500">Loading…</p>
    <p v-else-if="error" class="mt-8 text-red-700">{{ error }}</p>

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
          <dt class="text-xs font-medium uppercase tracking-wide text-slate-500">Videos</dt>
          <dd class="mt-1 text-lg font-semibold text-slate-900">{{ course.num_videos ?? "—" }}</dd>
        </div>
        <div>
          <dt class="text-xs font-medium uppercase tracking-wide text-slate-500">Duration</dt>
          <dd class="mt-1 text-lg font-semibold text-slate-900">
            {{ formatDuration(course.total_duration) }}
          </dd>
        </div>
        <div>
          <dt class="text-xs font-medium uppercase tracking-wide text-slate-500">Access</dt>
          <dd class="mt-1 text-lg font-semibold text-slate-900">Every plan</dd>
        </div>
      </dl>

      <div class="mt-8 rounded-2xl border border-slate-200 bg-white p-6">
        <template v-if="!auth.isAuthenticated">
          <p class="text-sm text-slate-600">
            This course is included in every plan. Log in to see whether yours is active.
          </p>
          <RouterLink
            :to="{ name: 'login', query: { redirect: `/courses/${props.id}` } }"
            class="mt-4 inline-block rounded-lg bg-violet-600 px-4 py-2 text-sm font-semibold text-white hover:bg-violet-700"
          >
            Log in to access
          </RouterLink>
        </template>
        <template v-else-if="auth.user?.active">
          <p class="flex items-center gap-2 text-sm font-medium text-emerald-700">
            <span aria-hidden="true">✓</span> Included in your {{ auth.user.product }} plan.
          </p>
        </template>
        <template v-else>
          <p class="text-sm text-slate-600">
            You need an active plan to access this course. Plans don't renew automatically.
          </p>
          <RouterLink
            to="/account"
            class="mt-4 inline-block rounded-lg bg-violet-600 px-4 py-2 text-sm font-semibold text-white hover:bg-violet-700"
          >
            Choose a plan
          </RouterLink>
        </template>
      </div>
    </div>
  </div>
</template>
