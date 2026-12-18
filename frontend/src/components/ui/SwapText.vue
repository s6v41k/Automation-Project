<script setup>
// Text that changes in place — "Sign up" → "Creating account…" — slides the old
// words out and the new ones in, instead of snapping. The wrapper is clipped so
// the motion stays inside the button.
defineProps({
  text: { type: String, required: true },
});
</script>

<template>
  <span class="relative inline-flex overflow-hidden align-middle">
    <Transition name="swap" mode="out-in">
      <span :key="text" class="inline-block whitespace-nowrap">{{ text }}</span>
    </Transition>
  </span>
</template>
