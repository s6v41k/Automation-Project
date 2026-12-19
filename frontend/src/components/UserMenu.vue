<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";
import Icon from "./ui/Icon.vue";

const auth = useAuthStore();
const route = useRoute();
const router = useRouter();

const open = ref(false);
const root = ref(null);
const trigger = ref(null);

const initial = computed(() => (auth.user?.email?.[0] ?? "A").toUpperCase());

function close(returnFocus = false) {
  open.value = false;
  if (returnFocus) trigger.value?.focus();
}
function onDocumentClick(event) {
  if (open.value && root.value && !root.value.contains(event.target)) close();
}
function onKeydown(event) {
  if (event.key === "Escape" && open.value) close(true);
}
function logout() {
  close();
  auth.logout();
  router.push({ name: "login" });
}

onMounted(async () => {
  document.addEventListener("click", onDocumentClick);
  document.addEventListener("keydown", onKeydown);
  // The header needs the email for the avatar; ignore failures — an expired
  // session is handled globally.
  if (auth.isAuthenticated && !auth.user) await auth.fetchMe().catch(() => {});
});
onBeforeUnmount(() => {
  document.removeEventListener("click", onDocumentClick);
  document.removeEventListener("keydown", onKeydown);
});
watch(() => route.fullPath, () => close());
</script>

<template>
  <div ref="root" class="relative">
    <button
      ref="trigger"
      type="button"
      :aria-expanded="open"
      aria-haspopup="true"
      aria-controls="user-menu"
      class="group flex items-center gap-2 rounded-full border border-rule-strong py-1 pl-1 pr-3 text-sm font-medium text-ink-soft transition hover:border-accent hover:text-ink"
      @click="open = !open"
    >
      <span
        class="flex h-7 w-7 items-center justify-center rounded-full bg-accent font-display text-sm font-bold text-on-accent"
        aria-hidden="true"
      >
        {{ initial }}
      </span>
      <span class="sr-only sm:hidden">{{ $t('menu.account') }}</span>
      <span class="hidden max-w-[9rem] truncate sm:inline">{{ auth.user?.email ?? $t('menu.accountFallback') }}</span>
      <Icon name="chevron" :class="['h-4 w-4 transition-transform duration-300', open && 'rotate-180']" />
    </button>

    <Transition name="menu">
      <div
        v-if="open"
        id="user-menu"
        class="absolute right-0 top-full z-30 mt-2 w-60 origin-top-right rounded-lg border border-rule-strong bg-panel-2 p-1.5 shadow-2xl shadow-black/50"
      >
        <p class="truncate px-3 pb-2 pt-1.5 font-mono text-[11px] uppercase tracking-wider text-muted">
          {{ $t('menu.signedIn', { email: auth.user?.email }) }}
        </p>
        <RouterLink
          v-for="item in [
            { to: '/account', label: $t('menu.myAccount'), icon: 'user' },
            { to: '/account#plans', label: $t('menu.plans'), icon: 'copy' },
            { to: '/account#data', label: $t('menu.data'), icon: 'download' },
          ]"
          :key="item.to"
          :to="item.to"
          class="menu-item"
        >
          <Icon :name="item.icon" class="h-4 w-4 text-accent" />
          {{ item.label }}
        </RouterLink>
        <RouterLink v-if="auth.user?.is_staff" to="/admin" class="menu-item">
          <Icon name="lock" class="h-4 w-4 text-accent" />
          {{ $t('menu.ops') }}
        </RouterLink>
        <div class="my-1 border-t border-rule" />
        <button type="button" class="menu-item w-full text-left" @click="logout">
          <Icon name="logout" class="h-4 w-4 text-accent" />
          {{ $t('menu.logout') }}
        </button>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.menu-item {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  border-radius: 0.375rem;
  padding: 0.5rem 0.75rem;
  font-size: 0.875rem;
  color: var(--color-ink-soft);
  transition: background-color 0.15s, color 0.15s;
}
.menu-item:hover,
.menu-item:focus-visible {
  background: rgb(var(--glow) / 0.1);
  color: var(--color-ink);
}

/* the panel grows out of the button: clipped, then un-clipped, with a slight scale */
.menu-enter-active {
  transition: clip-path 0.32s cubic-bezier(0.2, 0.8, 0.2, 1), opacity 0.2s ease, transform 0.32s cubic-bezier(0.2, 0.8, 0.2, 1);
}
.menu-leave-active {
  transition: clip-path 0.18s ease-in, opacity 0.18s ease-in, transform 0.18s ease-in;
}
.menu-enter-from,
.menu-leave-to {
  clip-path: inset(0 0 100% 0 round 12px);
  opacity: 0;
  transform: translateY(-6px) scale(0.96);
}
.menu-enter-to,
.menu-leave-from {
  clip-path: inset(0 0 0 0 round 12px);
}
</style>
