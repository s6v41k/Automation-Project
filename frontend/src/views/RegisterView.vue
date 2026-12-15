<script setup>
import { ref } from "vue";
import { RouterLink } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { ApiError } from "../api/client";

const email = ref("");
const password = ref("");
// Deliberately starts unticked — consent has to be an active choice.
const acceptTerms = ref(false);
const error = ref(null);
const submitting = ref(false);
const done = ref(false);
const resent = ref(false);

const auth = useAuthStore();

async function onSubmit() {
  error.value = null;
  submitting.value = true;
  try {
    await auth.register(email.value, password.value, acceptTerms.value);
    done.value = true;
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not create an account.";
  } finally {
    submitting.value = false;
  }
}

async function resend() {
  resent.value = false;
  try {
    await auth.resendVerification(email.value);
  } finally {
    resent.value = true;
  }
}
</script>

<template>
  <div class="mx-auto max-w-sm px-6 py-20">
    <template v-if="done">
      <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Check your email</h1>
      <p class="mt-2 text-sm text-slate-600">
        If we can create an account for <span class="font-medium text-slate-900">{{ email }}</span>, a confirmation link is on its way. Click it to activate the account, then log in.
      </p>
      <p v-if="resent" role="status" class="mt-3 text-sm text-emerald-700">Sent again — check your inbox.</p>
      <button
        v-else
        type="button"
        class="mt-3 text-sm font-medium text-violet-700 underline hover:text-violet-800"
        @click="resend"
      >
        Didn't get it? Resend
      </button>
      <RouterLink
        to="/login"
        class="mt-8 block w-full rounded-lg bg-violet-600 py-2.5 text-center text-sm font-semibold text-white hover:bg-violet-700"
      >
        Back to log in
      </RouterLink>
    </template>

    <template v-else>
      <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Sign up</h1>
      <p class="mt-2 text-sm text-slate-600">Create a LoopCasts account.</p>

      <form class="mt-8 space-y-4" @submit.prevent="onSubmit">
        <div>
          <label for="email" class="block text-sm font-medium text-slate-700">Email</label>
          <input
            id="email"
            v-model="email"
            type="email"
            required
            autocomplete="email"
            class="mt-1 w-full rounded-lg border border-slate-500 px-3 py-2 text-sm focus:border-violet-600 focus:outline-none focus:ring-2 focus:ring-violet-200"
          />
        </div>
        <div>
          <label for="password" class="block text-sm font-medium text-slate-700">Password</label>
          <input
            id="password"
            v-model="password"
            type="password"
            required
            minlength="8"
            maxlength="72"
            autocomplete="new-password"
            aria-describedby="password-hint"
            class="mt-1 w-full rounded-lg border border-slate-500 px-3 py-2 text-sm focus:border-violet-600 focus:outline-none focus:ring-2 focus:ring-violet-200"
          />
          <p id="password-hint" class="mt-1 text-xs text-slate-500">
            At least 8 characters. Avoid common passwords.
          </p>
        </div>

        <div class="flex items-start gap-3">
          <input
            id="accept-terms"
            v-model="acceptTerms"
            type="checkbox"
            required
            class="mt-0.5 h-4 w-4 shrink-0 rounded border-slate-500 accent-violet-600"
          />
          <label for="accept-terms" class="text-sm text-slate-700">
            I agree to the
            <RouterLink to="/terms" target="_blank" class="font-medium text-violet-700 underline">Terms of Service</RouterLink>
            and have read the
            <RouterLink to="/privacy" target="_blank" class="font-medium text-violet-700 underline">Privacy Policy</RouterLink>.
          </label>
        </div>

        <p v-if="error" role="alert" class="text-sm text-red-700">{{ error }}</p>

        <button
          type="submit"
          :disabled="submitting || !acceptTerms"
          class="w-full rounded-lg bg-violet-600 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-violet-700 disabled:opacity-50"
        >
          {{ submitting ? "Creating account…" : "Sign up" }}
        </button>
      </form>

      <p class="mt-6 text-center text-sm text-slate-600">
        Already have an account?
        <RouterLink to="/login" class="font-medium text-violet-700 underline hover:text-violet-800">
          Log in
        </RouterLink>
      </p>
    </template>
  </div>
</template>
