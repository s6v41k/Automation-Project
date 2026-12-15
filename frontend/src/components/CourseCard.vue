<script setup>
import { RouterLink } from "vue-router";
import { formatDuration } from "../utils/format";

defineProps({
  course: { type: Object, required: true },
});
</script>

<template>
  <RouterLink
    :to="{ name: 'course-detail', params: { id: course.id } }"
    class="group block rounded-2xl border border-slate-200 bg-white p-6 transition-all hover:border-violet-300 hover:shadow-lg hover:shadow-violet-100"
  >
    <span
      class="inline-block rounded-full bg-violet-50 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-violet-700"
    >
      {{ course.level }}
    </span>

    <h3 class="mt-4 text-lg font-bold text-slate-900 group-hover:text-violet-700 transition-colors">
      {{ course.title }}
    </h3>

    <!-- No per-course price: courses can't be bought one by one, only through a
         plan, so a price here would be one nobody can actually pay. -->
    <div class="mt-4 flex items-center justify-between text-sm text-slate-500">
      <span>{{ course.num_videos ?? "—" }} videos &middot; {{ formatDuration(course.total_duration) }}</span>
      <span class="font-medium text-slate-700">In every plan</span>
    </div>
  </RouterLink>
</template>
