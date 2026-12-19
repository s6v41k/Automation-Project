<script setup>
import { RouterLink } from "vue-router";
</script>

<template>
  <div class="mx-auto max-w-md px-6 py-28 text-center">
    <p class="font-display shimmer-text text-8xl font-bold leading-none tracking-tighter">404</p>
    <p class="eyebrow mt-5">{{ $t("nf.eyebrow") }}</p>
    <h1 class="font-display mt-3 text-2xl font-bold tracking-tight text-ink">{{ $t("nf.title") }}</h1>
    <p class="mt-2 text-sm text-ink-soft">{{ $t("nf.text") }}</p>
    <RouterLink to="/" class="btn btn-primary mt-8">{{ $t('nf.back') }}</RouterLink>
  </div>
</template>
