<script setup>
import { ref } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { ApiError } from "../api/client";

const route = useRoute();
const auth = useAuthStore();

const password = ref("");
const error = ref(null);
const submitting = ref(false);
const done = ref(false);

async function onSubmit() {
  error.value = null;
  const token = route.query.token;
  if (!token) {
    error.value = "Missing reset token.";
    return;
  }
  submitting.value = true;
  try {
    await auth.resetPassword(token, password.value);
    done.value = true;
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not reset the password.";
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <div class="mx-auto max-w-sm px-6 py-20">
    <template v-if="done">
      <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Password updated</h1>
      <p class="mt-2 text-sm text-slate-500">You can log in with your new password now.</p>
      <RouterLink
        to="/login"
        class="mt-8 block w-full rounded-lg bg-violet-600 py-2.5 text-center text-sm font-semibold text-white hover:bg-violet-700"
      >
        Log in
      </RouterLink>
    </template>

    <template v-else>
      <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Set a new password</h1>

      <form class="mt-8 space-y-4" @submit.prevent="onSubmit">
        <div>
          <label for="password" class="block text-sm font-medium text-slate-700">New password</label>
          <input
            id="password"
            v-model="password"
            type="password"
            required
            minlength="8"
            autocomplete="new-password"
            class="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-violet-500 focus:outline-none focus:ring-1 focus:ring-violet-500"
          />
        </div>

        <p v-if="error" class="text-sm text-red-600">{{ error }}</p>

        <button
          type="submit"
          :disabled="submitting"
          class="w-full rounded-lg bg-violet-600 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-violet-700 disabled:opacity-50"
        >
          {{ submitting ? "Saving…" : "Reset password" }}
        </button>
      </form>
    </template>
  </div>
</template>
