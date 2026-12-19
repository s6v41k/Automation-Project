<script setup>
import { onBeforeUnmount, watch } from "vue";
import { useToastStore } from "../../stores/toast";
import Icon from "./Icon.vue";
import SuccessCheck from "./SuccessCheck.vue";

const toasts = useToastStore();
const timers = new Map();

// Each toast removes itself after its duration, but pauses while the pointer or
// keyboard focus is on it, so it never vanishes while someone is reading it.
function arm(toast) {
  clear(toast.id);
  timers.set(
    toast.id,
    setTimeout(() => toasts.dismiss(toast.id), toast.duration)
  );
}
function clear(id) {
  clearTimeout(timers.get(id));
  timers.delete(id);
}

watch(
  () => toasts.toasts.length,
  () => {
    for (const toast of toasts.toasts) if (!timers.has(toast.id)) arm(toast);
  },
  { immediate: true }
);

onBeforeUnmount(() => timers.forEach((t) => clearTimeout(t)));
</script>

<template>
  <!-- A polite live region: the text of each toast is announced when it appears. -->
  <div
    aria-live="polite"
    aria-atomic="false"
    class="pointer-events-none fixed right-4 top-20 z-50 flex w-[min(22rem,calc(100vw-2rem))] flex-col gap-2"
  >
    <TransitionGroup name="toast">
      <div
        v-for="toast in toasts.toasts"
        :key="toast.id"
        class="toast pointer-events-auto flex items-start gap-3 rounded-lg border border-rule-strong bg-panel-2/95 p-3 pr-2 shadow-xl shadow-black/40 backdrop-blur"
        @mouseenter="clear(toast.id)"
        @mouseleave="arm(toast)"
        @focusin="clear(toast.id)"
        @focusout="arm(toast)"
      >
        <SuccessCheck v-if="toast.kind === 'success'" size="h-6 w-6 shrink-0" />
        <Icon v-else name="warn" class="h-6 w-6 shrink-0 text-accent" />
        <p class="flex-1 pt-0.5 text-sm text-ink">{{ toast.message }}</p>
        <button
          type="button"
          class="rounded p-1 text-muted transition-colors hover:text-ink"
          :aria-label="$t('toast.dismiss')"
          @click="toasts.dismiss(toast.id)"
        >
          <Icon name="x" class="h-4 w-4" />
        </button>
      </div>
    </TransitionGroup>
  </div>
</template>

<style scoped>
.toast-enter-active {
  transition: opacity 0.35s ease, transform 0.45s cubic-bezier(0.34, 1.56, 0.64, 1);
}
.toast-leave-active {
  transition: opacity 0.25s ease, transform 0.25s ease, max-height 0.25s ease, margin 0.25s ease, padding 0.25s ease;
  position: absolute;
  right: 0;
  left: 0;
}
.toast-enter-from {
  opacity: 0;
  transform: translateX(110%) scale(0.9);
}
.toast-leave-to {
  opacity: 0;
  transform: translateX(30%) scale(0.92);
}
.toast-move {
  transition: transform 0.3s ease;
}
</style>
