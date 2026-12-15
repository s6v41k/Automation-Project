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
  <section
    v-if="visible"
    aria-label="Cookie notice"
    class="fixed inset-x-0 bottom-0 z-20 border-t border-slate-200 bg-white shadow-[0_-4px_16px_rgba(15,23,42,0.08)]"
  >
    <div class="mx-auto flex max-w-6xl flex-col gap-3 px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
      <p class="text-sm text-slate-700">
        We only use storage that's strictly necessary to run the site (it keeps you logged in). No
        analytics, no advertising or tracking cookies, and nothing loaded from third parties.
        <RouterLink to="/cookies" class="font-medium text-violet-700 underline">Cookie policy</RouterLink>
      </p>
      <button
        type="button"
        class="shrink-0 rounded-lg bg-violet-600 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-violet-700"
        @click="dismiss"
      >
        Got it
      </button>
    </div>
  </section>
</template>
