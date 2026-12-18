<script setup>
import { ref } from "vue";
import { useAuthStore } from "../../stores/auth";
import { useToastStore } from "../../stores/toast";
import { ApiError } from "../../api/client";
import { useShake } from "../../composables/motion";
import PasswordInput from "../ui/PasswordInput.vue";
import SwapText from "../ui/SwapText.vue";

const auth = useAuthStore();
const toasts = useToastStore();

const currentPassword = ref("");
const newPassword = ref("");
const error = ref(null);
const saving = ref(false);
const { el: formEl, shake } = useShake();

async function submit() {
  error.value = null;
  saving.value = true;
  try {
    await auth.changePassword(currentPassword.value, newPassword.value);
    toasts.success("Password updated. Other sessions were signed out.");
    currentPassword.value = "";
    newPassword.value = "";
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not change the password.";
    shake();
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <section id="password" aria-labelledby="password-heading" class="mt-14 scroll-mt-24">
    <p class="eyebrow">// 05 Security</p>
    <h2 id="password-heading" class="font-display mt-2 text-2xl font-bold tracking-tight text-ink">Change password</h2>
    <p class="mt-1 text-sm text-ink-soft">Changing it signs you out everywhere else.</p>

    <form ref="formEl" class="card mt-5 max-w-md space-y-4 p-6" @submit.prevent="submit">
      <PasswordInput id="current-password" v-model="currentPassword" label="Current password" autocomplete="current-password" />
      <PasswordInput
        id="new-password"
        v-model="newPassword"
        label="New password"
        autocomplete="new-password"
        :minlength="8"
        :maxlength="72"
        hint="At least 8 characters."
      />
      <p v-if="error" role="alert" class="msg-error">{{ error }}</p>
      <button type="submit" :disabled="saving" class="btn btn-ghost">
        <SwapText :text="saving ? 'Saving…' : 'Update password'" />
      </button>
    </form>
  </section>
</template>
