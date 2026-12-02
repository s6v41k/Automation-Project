<script setup>
import { ref, onMounted } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { ApiError } from "../api/client";

const route = useRoute();
const auth = useAuthStore();
const status = ref("verifying"); // "verifying" | "ok" | "error"
const error = ref(null);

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
  } catch (err) {
    status.value = "error";
    error.value = err instanceof ApiError ? err.message : "Could not verify this email.";
  }
});
</script>

<template>
  <div class="mx-auto max-w-sm px-6 py-20 text-center">
    <p v-if="status === 'verifying'" class="text-slate-400">Verifying…</p>

    <template v-else-if="status === 'ok'">
      <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Email confirmed</h1>
      <p class="mt-2 text-sm text-slate-500">Your account is active. You can log in now.</p>
      <RouterLink
        to="/login"
        class="mt-8 block w-full rounded-lg bg-violet-600 py-2.5 text-sm font-semibold text-white hover:bg-violet-700"
      >
        Log in
      </RouterLink>
    </template>

    <template v-else>
      <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Link invalid or expired</h1>
      <p class="mt-2 text-sm text-red-600">{{ error }}</p>
      <RouterLink to="/register" class="mt-8 block text-sm font-medium text-violet-600 hover:text-violet-700">
        Sign up again
      </RouterLink>
    </template>
  </div>
</template>
