<script setup>
import { computed, ref } from "vue";
import { RouterLink } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { useToastStore } from "../stores/toast";
import { ApiError } from "../api/client";
import { useShake } from "../composables/motion";
import AuthCard from "../components/ui/AuthCard.vue";
import PasswordInput from "../components/ui/PasswordInput.vue";
import AppCheckbox from "../components/ui/AppCheckbox.vue";
import SwapText from "../components/ui/SwapText.vue";
import Icon from "../components/ui/Icon.vue";

const email = ref("");
const password = ref("");
// Deliberately starts unticked — consent has to be an active choice.
const acceptTerms = ref(false);
const error = ref(null);
const submitting = ref(false);
const done = ref(false);

const auth = useAuthStore();
const toasts = useToastStore();
const { el: formEl, shake } = useShake();

const card = computed(() =>
  done.value
    ? { eyebrow: "// 02 Confirm", title: "Check your email" }
    : { eyebrow: "// 01 New account", title: "Sign up", subtitle: "Create a LoopCasts account." }
);

async function onSubmit() {
  error.value = null;
  submitting.value = true;
  try {
    await auth.register(email.value, password.value, acceptTerms.value);
    done.value = true;
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not create an account.";
    shake();
  } finally {
    submitting.value = false;
  }
}

async function resend() {
  try {
    await auth.resendVerification(email.value);
  } finally {
    toasts.success("Sent again — check your inbox.");
  }
}
</script>

<template>
  <AuthCard v-bind="card">
    <Transition name="step" mode="out-in">
      <div v-if="done" key="done">
        <div class="flex items-center gap-3 text-accent">
          <Icon name="mail" class="animate-pop h-9 w-9" />
        </div>
        <p class="mt-3 text-sm text-ink-soft">
          If we can create an account for <span class="font-medium text-ink">{{ email }}</span>, a confirmation link is on its way. Click it to activate the account, then log in.
        </p>
        <button type="button" class="link mt-3 text-sm font-medium" @click="resend">Didn't get it? Resend</button>
        <RouterLink to="/login" class="btn btn-primary mt-6 w-full">Back to log in</RouterLink>
      </div>

      <form v-else key="form" ref="formEl" class="space-y-4" @submit.prevent="onSubmit">
        <div>
          <label for="email" class="label">Email</label>
          <input id="email" v-model="email" type="email" required autocomplete="email" class="input mt-1" />
        </div>
        <PasswordInput
          id="password"
          v-model="password"
          label="Password"
          autocomplete="new-password"
          :minlength="8"
          :maxlength="72"
          hint="At least 8 characters. Avoid common passwords."
        />

        <AppCheckbox id="accept-terms" v-model="acceptTerms" required>
          I agree to the
          <RouterLink to="/terms" target="_blank" class="link font-medium">Terms of Service</RouterLink>
          and have read the
          <RouterLink to="/privacy" target="_blank" class="link font-medium">Privacy Policy</RouterLink>.
        </AppCheckbox>

        <p v-if="error" role="alert" class="msg-error">{{ error }}</p>

        <button type="submit" :disabled="submitting || !acceptTerms" class="btn btn-primary w-full">
          <SwapText :text="submitting ? 'Creating account…' : 'Sign up'" />
        </button>

        <p class="pt-1 text-center text-sm text-ink-soft">
          Already have an account? <RouterLink to="/login" class="link font-medium">Log in</RouterLink>
        </p>
      </form>
    </Transition>
  </AuthCard>
</template>
