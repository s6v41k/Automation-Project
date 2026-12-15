<script setup>
import { RouterLink } from "vue-router";
import { LEGAL_LINKS, LEGAL_UPDATED } from "../config/company";

defineProps({
  title: { type: String, required: true },
});
</script>

<template>
  <article class="mx-auto max-w-3xl px-6 py-16">
    <nav aria-label="Legal documents" class="mb-8 flex flex-wrap gap-x-4 gap-y-1 text-sm">
      <RouterLink
        v-for="link in LEGAL_LINKS"
        :key="link.to"
        :to="link.to"
        class="text-slate-600 underline-offset-2 hover:text-slate-900 hover:underline"
        active-class="font-semibold text-slate-900"
      >
        {{ link.label }}
      </RouterLink>
    </nav>

    <h1 class="text-3xl font-extrabold tracking-tight text-slate-900">{{ title }}</h1>
    <p class="mt-2 text-sm text-slate-500">Last updated {{ LEGAL_UPDATED }}</p>

    <div class="legal mt-6">
      <slot />
    </div>
  </article>
</template>
