<script setup>
import { computed, onMounted, ref } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { ApiError } from "../api/client";
import { confettiBurst } from "../utils/confetti";
import AuthCard from "../components/ui/AuthCard.vue";
import SuccessCheck from "../components/ui/SuccessCheck.vue";
import Icon from "../components/ui/Icon.vue";

const route = useRoute();
const auth = useAuthStore();
const status = ref("verifying"); // "verifying" | "ok" | "error"
const error = ref(null);
const checkEl = ref(null);

const card = computed(
  () =>
    ({
      verifying: { eyebrow: "// Verification", title: "Confirming your email…" },
      ok: { eyebrow: "// Verified", title: "Email confirmed" },
      error: { eyebrow: "// Verification failed", title: "Link invalid or expired" },
    })[status.value]
);

onMounted(async () => {
  const token = route.query.token;
  if (!token) {
    status.value = "error";
    error.value = "Missing verification token.";
    return;
  }
  try {
    await auth.verifyEmail(token);
    status.value = "ok";
    requestAnimationFrame(() => checkEl.value && confettiBurst(checkEl.value));
  } catch (err) {
    status.value = "error";
    error.value = err instanceof ApiError ? err.message : "Could not verify this email.";
  }
});
</script>

<template>
  <AuthCard v-bind="card">
    <Transition name="step" mode="out-in">
      <div v-if="status === 'verifying'" key="v" class="skeleton h-12 w-full" aria-busy="true">
        <span class="sr-only" role="status">Verifying…</span>
      </div>

      <div v-else-if="status === 'ok'" key="ok">
        <div ref="checkEl" class="inline-block"><SuccessCheck /></div>
        <p class="mt-3 text-sm text-ink-soft">Your account is active. You can log in now.</p>
        <RouterLink to="/login" class="btn btn-primary mt-6 w-full">Log in</RouterLink>
      </div>

      <div v-else key="err">
        <Icon name="warn" class="h-9 w-9 text-danger" />
        <p role="alert" class="msg-error mt-3">{{ error }}</p>
        <RouterLink to="/register" class="btn btn-ghost mt-6 w-full">Sign up again</RouterLink>
      </div>
    </Transition>
  </AuthCard>
</template>
