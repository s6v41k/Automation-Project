<script setup>
import { ref } from "vue";
import { useAuthStore } from "../../stores/auth";
import { ApiError } from "../../api/client";

const auth = useAuthStore();

const currentPassword = ref("");
const newPassword = ref("");
const error = ref(null);
const saved = ref(false);
const saving = ref(false);

async function submit() {
  error.value = null;
  saved.value = false;
  saving.value = true;
  try {
    await auth.changePassword(currentPassword.value, newPassword.value);
    saved.value = true;
    currentPassword.value = "";
    newPassword.value = "";
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not change the password.";
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <section aria-labelledby="password-heading" class="mt-10">
    <h2 id="password-heading" class="text-lg font-semibold text-slate-900">Change password</h2>
    <p class="mt-1 text-sm text-slate-600">Changing it signs you out everywhere else.</p>

    <form class="mt-4 max-w-sm space-y-3" @submit.prevent="submit">
      <div>
        <label for="current-password" class="block text-sm font-medium text-slate-700">Current password</label>
        <input
          id="current-password"
          v-model="currentPassword"
          type="password"
          required
          autocomplete="current-password"
          class="mt-1 w-full rounded-lg border border-slate-500 px-3 py-2 text-sm focus:border-violet-600 focus:outline-none focus:ring-2 focus:ring-violet-200"
        />
      </div>
      <div>
        <label for="new-password" class="block text-sm font-medium text-slate-700">New password</label>
        <input
          id="new-password"
          v-model="newPassword"
          type="password"
          required
          minlength="8"
          maxlength="72"
          autocomplete="new-password"
          aria-describedby="new-password-hint"
          class="mt-1 w-full rounded-lg border border-slate-500 px-3 py-2 text-sm focus:border-violet-600 focus:outline-none focus:ring-2 focus:ring-violet-200"
        />
        <p id="new-password-hint" class="mt-1 text-xs text-slate-500">At least 8 characters.</p>
      </div>
      <p v-if="error" role="alert" class="text-sm text-red-700">{{ error }}</p>
      <p v-if="saved" role="status" class="text-sm text-emerald-700">Password updated.</p>
      <button
        type="submit"
        :disabled="saving"
        class="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
      >
        {{ saving ? "Saving…" : "Update password" }}
      </button>
    </form>
  </section>
</template>
