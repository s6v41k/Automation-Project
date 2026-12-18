<script setup>
import { ref } from "vue";
import { RouterLink } from "vue-router";

// What's remembered here is just "this notice was seen" — which is itself
// strictly necessary storage, listed on the Cookie Policy page.
const STORAGE_KEY = "loopcasts_notice_v1";
const visible = ref(localStorage.getItem(STORAGE_KEY) !== "1");

function dismiss() {
  localStorage.setItem(STORAGE_KEY, "1");
  visible.value = false;
}
</script>

<template>
  <Transition name="notice-slide">
    <section
      v-if="visible"
      aria-label="Cookie notice"
      class="fixed inset-x-3 bottom-3 z-40 mx-auto max-w-3xl rounded-xl border border-rule-strong bg-panel/85 shadow-2xl shadow-black/50 backdrop-blur-xl"
    >
      <div class="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
        <p class="text-sm text-ink-soft">
          We only use storage that's strictly necessary to run the site (it keeps you logged in). No analytics,
          no advertising or tracking cookies, and nothing loaded from third parties.
          <RouterLink to="/cookies" class="link font-medium">Cookie policy</RouterLink>
        </p>
        <button type="button" class="btn btn-primary shrink-0" @click="dismiss">Got it</button>
      </div>
    </section>
  </Transition>
</template>

<style scoped>
.notice-slide-enter-active,
.notice-slide-leave-active {
  transition: opacity 0.35s ease, transform 0.35s cubic-bezier(0.2, 0.8, 0.2, 1);
}
.notice-slide-enter-from,
.notice-slide-leave-to {
  opacity: 0;
  transform: translateY(24px);
}
</style>
