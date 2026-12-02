<script setup>
import { RouterLink } from "vue-router";
</script>

<template>
  <div class="mx-auto max-w-sm px-6 py-24 text-center">
    <p class="text-sm font-semibold uppercase tracking-wide text-violet-600">404</p>
    <h1 class="mt-2 text-2xl font-extrabold tracking-tight text-slate-900">Page not found</h1>
    <p class="mt-2 text-sm text-slate-500">That page doesn't exist, or you don't have access to it.</p>
    <RouterLink
      to="/"
      class="mt-8 inline-block rounded-lg bg-violet-600 px-4 py-2 text-sm font-semibold text-white hover:bg-violet-700"
    >
      Back to courses
    </RouterLink>
  </div>
</template>
