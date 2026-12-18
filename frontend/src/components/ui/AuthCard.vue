<script setup>
// The frame shared by every sign-in style page: an engineering-drawing "sheet"
// with a small annotation on top, a title, and the form in the slot.
defineProps({
  eyebrow: { type: String, required: true },
  title: { type: String, required: true },
  subtitle: { type: String, default: "" },
});
</script>

<template>
  <div class="mx-auto flex min-h-[calc(100vh-14rem)] max-w-md items-center px-6 py-14">
    <div class="card ticks w-full p-8 shadow-2xl shadow-black/40">
      <p class="eyebrow">{{ eyebrow }}</p>
      <h1 class="font-display mt-2 text-3xl font-bold tracking-tight text-ink">{{ title }}</h1>
      <p v-if="subtitle" class="mt-2 text-sm text-ink-soft">{{ subtitle }}</p>
      <div class="mt-7">
        <slot />
      </div>
    </div>
  </div>
</template>
