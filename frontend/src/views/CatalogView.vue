<script setup>
import { ref, onMounted } from "vue";
import { useRoute } from "vue-router";
import { apiFetch, ApiError } from "../api/client";
import CourseCard from "../components/CourseCard.vue";

const route = useRoute();
const courses = ref([]);
const loading = ref(true);
const error = ref(null);

onMounted(async () => {
  try {
    courses.value = await apiFetch("/courses");
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not load courses.";
  } finally {
    loading.value = false;
  }
});
</script>

<template>
  <div class="mx-auto max-w-6xl px-6 py-16">
    <p
      v-if="route.query.deleted"
      role="status"
      class="mb-10 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
    >
      Your account has been deleted, and we've emailed you to confirm.
    </p>

    <div class="max-w-2xl">
      <h1 class="text-4xl font-extrabold tracking-tight text-slate-900">
        Learn automation, properly.
      </h1>
      <p class="mt-4 text-lg text-slate-600">
        Short, practical video courses on n8n, workflows and automation.
      </p>
    </div>

    <p v-if="loading" class="mt-12 text-slate-500">Loading courses…</p>
    <p v-else-if="error" role="alert" class="mt-12 text-red-700">{{ error }}</p>
    <p v-else-if="courses.length === 0" class="mt-12 text-slate-500">No courses available yet.</p>
    <div v-else class="mt-12 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
      <CourseCard v-for="course in courses" :key="course.id" :course="course" />
    </div>
  </div>
</template>
