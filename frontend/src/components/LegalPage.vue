<script setup>
import { RouterLink } from "vue-router";
import { LEGAL_LINKS, LEGAL_UPDATED } from "../config/company";

defineProps({
  title: { type: String, required: true },
});
</script>

<template>
  <article class="mx-auto max-w-3xl px-6 py-14">
    <nav :aria-label="$t('legalpage.docs')" class="mb-10 flex flex-wrap gap-2">
      <RouterLink
        v-for="link in LEGAL_LINKS"
        :key="link.to"
        :to="link.to"
        class="rounded-full border border-rule-strong px-3 py-1 font-mono text-[11px] uppercase tracking-wider text-ink-soft transition hover:border-accent hover:text-ink"
        active-class="!border-accent !bg-accent/15 !text-accent"
      >
        {{ $t(link.key) }}
      </RouterLink>
    </nav>

    <p class="eyebrow">{{ $t("legalpage.eyebrow") }}</p>
    <h1 class="font-display mt-2 text-4xl font-bold tracking-tight text-ink">{{ title }}</h1>
    <p class="mt-2 font-mono text-xs text-muted">{{ $t("legalpage.updated", { date: LEGAL_UPDATED }) }}</p>
    <p v-if="$i18n.locale !== 'en'" role="note" class="notice notice-info mt-4 text-sm">{{ $t("legalpage.englishOnly") }}</p>

    <div class="legal mt-8">
      <slot />
    </div>
  </article>
</template>
