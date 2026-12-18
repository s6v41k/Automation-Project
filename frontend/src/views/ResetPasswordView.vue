<script setup>
import { computed, ref } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { ApiError } from "../api/client";
import { useShake } from "../composables/motion";
import { confettiBurst } from "../utils/confetti";
import AuthCard from "../components/ui/AuthCard.vue";
import PasswordInput from "../components/ui/PasswordInput.vue";
import SwapText from "../components/ui/SwapText.vue";
import SuccessCheck from "../components/ui/SuccessCheck.vue";

const route = useRoute();
const auth = useAuthStore();

const password = ref("");
const error = ref(null);
const submitting = ref(false);
const done = ref(false);
const { el: formEl, shake } = useShake();
const checkEl = ref(null);

const card = computed(() =>
  done.value
    ? { eyebrow: "// 02 Done", title: "Password updated" }
    : { eyebrow: "// 01 Recovery", title: "Set a new password" }
);

async function onSubmit() {
  error.value = null;
  const token = route.query.token;
  if (!token) {
    error.value = "Missing reset token.";
    shake();
    return;
  }
  submitting.value = true;
  try {
    await auth.resetPassword(token, password.value);
    done.value = true;
    requestAnimationFrame(() => checkEl.value && confettiBurst(checkEl.value));
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not reset the password.";
    shake();
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <AuthCard v-bind="card">
    <Transition name="step" mode="out-in">
      <div v-if="done" key="done">
        <div ref="checkEl" class="inline-block"><SuccessCheck /></div>
        <p class="mt-3 text-sm text-ink-soft">You can log in with your new password now.</p>
        <RouterLink to="/login" class="btn btn-primary mt-6 w-full">Log in</RouterLink>
      </div>

      <form v-else key="form" ref="formEl" class="space-y-4" @submit.prevent="onSubmit">
        <PasswordInput
          id="password"
          v-model="password"
          label="New password"
          autocomplete="new-password"
          :minlength="8"
          :maxlength="72"
          hint="At least 8 characters."
        />
        <p v-if="error" role="alert" class="msg-error">{{ error }}</p>
        <button type="submit" :disabled="submitting" class="btn btn-primary w-full">
          <SwapText :text="submitting ? 'Saving…' : 'Reset password'" />
        </button>
      </form>
    </Transition>
  </AuthCard>
</template>
