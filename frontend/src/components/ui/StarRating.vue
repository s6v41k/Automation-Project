<script setup>
import { computed, ref } from "vue";

// Five stars. Read-only by default (a fractional average fills part of a star);
// with `editable` it becomes a row of buttons and v-model is the chosen number.
const props = defineProps({
  modelValue: { type: Number, default: 0 },
  editable: { type: Boolean, default: false },
  size: { type: String, default: "h-4 w-4" },
  label: { type: String, default: "" },
});
const emit = defineEmits(["update:modelValue"]);

const STAR = "m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.5 2.9 1-6.1L3.1 9.5l6.1-.9L12 3Z";
const hover = ref(0);
const shown = computed(() => (props.editable && hover.value ? hover.value : props.modelValue));
const fill = computed(() => `${Math.max(0, Math.min(5, shown.value)) * 20}%`);
</script>

<template>
  <!-- display: grey outlines underneath, accent stars on top, cut off at the value -->
  <span v-if="!editable" class="relative inline-flex align-middle" role="img" :aria-label="label || $t('stars.outOf', { n: modelValue })">
    <span class="inline-flex gap-0.5 text-rule-strong" aria-hidden="true">
      <svg v-for="n in 5" :key="n" viewBox="0 0 24 24" :class="size" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round">
        <path :d="STAR" />
      </svg>
    </span>
    <span class="stars-fill absolute inset-y-0 left-0 inline-flex gap-0.5 overflow-hidden text-amber" :style="{ width: fill }" aria-hidden="true">
      <svg v-for="n in 5" :key="n" viewBox="0 0 24 24" :class="[size, 'shrink-0']" fill="currentColor" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round">
        <path :d="STAR" />
      </svg>
    </span>
  </span>

  <span v-else class="inline-flex gap-1" role="group" :aria-label="label || $t('stars.yours')" @mouseleave="hover = 0">
    <button
      v-for="n in 5"
      :key="n"
      type="button"
      :aria-label="$t(n === 1 ? 'stars.one' : 'stars.many', { n })"
      :aria-pressed="modelValue === n"
      class="star-btn rounded p-0.5 transition-transform duration-150 hover:scale-110 focus-visible:scale-110"
      :class="n <= shown ? 'text-amber' : 'text-rule-strong'"
      @mouseenter="hover = n"
      @focus="hover = n"
      @blur="hover = 0"
      @click="emit('update:modelValue', n)"
    >
      <svg viewBox="0 0 24 24" class="h-7 w-7 transition-all duration-150" :fill="n <= shown ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round">
        <path :d="STAR" />
      </svg>
    </button>
  </span>
</template>

<style scoped>
.stars-fill {
  transition: width 0.7s cubic-bezier(0.2, 0.8, 0.2, 1);
}
@media (prefers-reduced-motion: reduce) {
  .stars-fill,
  .star-btn {
    transition: none;
  }
}
</style>
