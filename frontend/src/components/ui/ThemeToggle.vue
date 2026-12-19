<script setup>
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { useTheme } from "../../composables/theme";
import Icon from "./Icon.vue";

// The label says what the button will do, not what is on now.
const { t } = useI18n();
const { theme, toggle } = useTheme();
const label = computed(() => (theme.value === "light" ? t("theme.toDark") : t("theme.toLight")));
</script>

<template>
  <button type="button" class="theme-toggle" :aria-label="label" :title="label" @click="toggle">
    <Transition name="swap" mode="out-in">
      <Icon v-if="theme === 'light'" key="moon" name="moon" class="h-[18px] w-[18px]" />
      <Icon v-else key="sun" name="sun" class="h-[18px] w-[18px]" />
    </Transition>
  </button>
</template>

<style scoped>
.theme-toggle {
  display: inline-flex;
  height: 2rem;
  width: 2rem;
  align-items: center;
  justify-content: center;
  border-radius: 0.375rem;
  color: var(--color-ink-soft);
  transition: color 0.15s, background-color 0.15s;
}
.theme-toggle:hover {
  color: var(--color-ink);
  background: rgb(var(--glow) / 0.1);
}
.swap-enter-active,
.swap-leave-active {
  transition: transform 0.18s ease, opacity 0.18s ease;
}
.swap-enter-from {
  opacity: 0;
  transform: rotate(-60deg) scale(0.6);
}
.swap-leave-to {
  opacity: 0;
  transform: rotate(60deg) scale(0.6);
}
@media (prefers-reduced-motion: reduce) {
  .swap-enter-active,
  .swap-leave-active {
    transition: none;
  }
}
</style>
