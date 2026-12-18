<script setup>
// A circle that draws itself, then the tick. Decorative: the message next to it
// says what happened.
defineProps({
  size: { type: String, default: "h-14 w-14" },
});
</script>

<template>
  <svg :class="['text-success', size]" viewBox="0 0 52 52" fill="none" aria-hidden="true">
    <circle
      cx="26"
      cy="26"
      r="23"
      stroke="currentColor"
      stroke-opacity="0.25"
      stroke-width="2.5"
    />
    <circle
      class="animate-draw"
      style="--len: 145"
      cx="26"
      cy="26"
      r="23"
      stroke="currentColor"
      stroke-width="2.5"
      stroke-linecap="round"
      stroke-dasharray="145"
      transform="rotate(-90 26 26)"
    />
    <path
      class="animate-draw"
      style="--len: 32; animation-delay: 0.45s"
      d="M15 27.5 22.5 35 37.5 18"
      stroke="currentColor"
      stroke-width="3.2"
      stroke-linecap="round"
      stroke-linejoin="round"
      stroke-dasharray="32"
    />
  </svg>
</template>
