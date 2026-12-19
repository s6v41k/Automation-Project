<script setup>
import { useI18n } from "vue-i18n";
import { LOCALES, setLocale } from "../../i18n";

// A native <select>: it works with a keyboard, a screen reader and a phone's picker with no extra code.
const { locale } = useI18n();
</script>

<template>
  <label class="lang">
    <span class="sr-only">{{ $t("nav.language") }}</span>
    <select :value="locale" @change="setLocale($event.target.value)">
      <option v-for="l in LOCALES" :key="l.code" :value="l.code" :lang="l.code">{{ l.short }}</option>
    </select>
  </label>
</template>

<style scoped>
.lang select {
  height: 2rem;
  cursor: pointer;
  border-radius: 0.375rem;
  border: 1px solid transparent;
  background: transparent;
  padding: 0 0.25rem;
  font-family: var(--font-mono);
  font-size: 0.75rem;
  font-weight: 500;
  letter-spacing: 0.06em;
  color: var(--color-ink-soft);
}
.lang select:hover,
.lang select:focus-visible {
  border-color: var(--color-rule-strong);
  color: var(--color-ink);
}
.lang option {
  background: var(--color-panel);
  color: var(--color-ink);
}
</style>
