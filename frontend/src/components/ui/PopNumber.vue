<script setup>
import { onMounted, ref, watch } from "vue";
import { prefersReducedMotion } from "../../composables/motion";

// A number that counts up to its value with a small pop when it lands. Used for
// stats, never for money. Screen readers get the final value straight away
// (a visually hidden copy of it); the counting is visual only.
const props = defineProps({
  value: { type: Number, required: true },
  duration: { type: Number, default: 900 },
});

const shown = ref(0);
const popped = ref(false);
let frame = 0;

function run(to) {
  cancelAnimationFrame(frame);
  if (prefersReducedMotion() || to === shown.value) {
    shown.value = to;
    return;
  }
  const from = shown.value;
  const start = performance.now();
  popped.value = false;
  const tick = (now) => {
    const t = Math.min(1, (now - start) / props.duration);
    const eased = 1 - Math.pow(1 - t, 3);
    shown.value = Math.round(from + (to - from) * eased);
    if (t < 1) {
      frame = requestAnimationFrame(tick);
    } else {
      popped.value = true;
    }
  };
  frame = requestAnimationFrame(tick);
}

onMounted(() => run(props.value));
watch(() => props.value, run);
</script>

<template>
  <span :class="['inline-block tabular-nums transition-transform duration-300', popped ? 'scale-100' : 'scale-95']">
    <span class="sr-only">{{ value }}</span>
    <span aria-hidden="true">{{ shown }}</span>
  </span>
</template>
