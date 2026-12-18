<script setup>
import { computed } from "vue";

// Headline whose words rise out of a mask one after another. The accessible
// name is the plain sentence (the animated spans are hidden from screen
// readers, so nothing is read out word-by-word or twice). Words listed in
// `shimmer` get the sweeping highlight.
const props = defineProps({
  text: { type: String, required: true },
  shimmer: { type: Array, default: () => [] },
  as: { type: String, default: "h1" },
});

const words = computed(() => props.text.split(" "));
</script>

<template>
  <component :is="as" :aria-label="text">
    <span aria-hidden="true">
      <template v-for="(word, i) in words" :key="i">
        <span class="reveal-word" :style="{ '--i': i }"><span :class="{ 'shimmer-text': shimmer.includes(word) }">{{ word }}</span></span>{{ " " }}
      </template>
    </span>
  </component>
</template>
