<script setup>
import { onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { useFavoritesStore } from "../stores/favorites";
import { useToastStore } from "../stores/toast";

// A heart that saves a course for later. Signed out, it asks you to log in first
// and brings you back to this page.
const props = defineProps({
  courseId: { type: Number, required: true },
  title: { type: String, default: "" },
  label: { type: Boolean, default: false }, // show the words next to the heart
});

const auth = useAuthStore();
const favorites = useFavoritesStore();
const toasts = useToastStore();
const router = useRouter();
const route = useRoute();
const popping = ref(false);

onMounted(() => favorites.load());

async function toggle() {
  if (!auth.isAuthenticated) {
    toasts.info("Log in to save courses.");
    router.push({ name: "login", query: { redirect: route.fullPath } });
    return;
  }
  try {
    const saved = await favorites.toggle(props.courseId);
    if (saved) {
      popping.value = true;
      setTimeout(() => (popping.value = false), 450);
    }
    toasts.success(saved ? "Saved. Find it under “Saved” in the catalogue." : "Removed from your saved courses.");
  } catch {
    toasts.info("Couldn't save that. Please try again.");
  }
}
</script>

<template>
  <button
    type="button"
    :aria-pressed="favorites.has(courseId)"
    :aria-label="`${favorites.has(courseId) ? 'Remove from saved' : 'Save for later'}${title ? ': ' + title : ''}`"
    class="fav inline-flex items-center gap-2 rounded-full border border-transparent p-1.5 text-muted transition hover:text-ink focus-visible:text-ink"
    :class="[favorites.has(courseId) && '!text-danger', label && 'border-rule-strong px-3.5 py-1.5 font-mono text-xs uppercase tracking-wider']"
    @click.stop.prevent="toggle"
  >
    <svg viewBox="0 0 24 24" class="h-5 w-5 transition-transform duration-200" :class="popping && 'fav-pop'" :fill="favorites.has(courseId) ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" aria-hidden="true">
      <path d="M12 20.5s-7.5-4.6-9.2-9.6C1.7 7.600 3.700 4.500 7 4.500c2 0 3.400 1.100 5 3 1.600-1.900 3-3 5-3 3.300 0 5.300 3.100 4.200 6.400-1.700 5-9.200 9.600-9.200 9.600Z" />
    </svg>
    <span v-if="label">{{ favorites.has(courseId) ? "Saved" : "Save" }}</span>
  </button>
</template>

<style scoped>
.fav-pop {
  animation: pop 0.45s cubic-bezier(0.2, 0.8, 0.2, 1);
}
@keyframes pop {
  0% { transform: scale(1); }
  40% { transform: scale(1.4); }
  100% { transform: scale(1); }
}
@media (prefers-reduced-motion: reduce) {
  .fav-pop { animation: none; }
}
</style>
