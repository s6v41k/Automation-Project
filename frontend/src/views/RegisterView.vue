<script setup>
import { ref } from "vue";
import { RouterLink } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { ApiError } from "../api/client";

const email = ref("");
const password = ref("");
const error = ref(null);
const submitting = ref(false);
const done = ref(false);
const resent = ref(false);

const auth = useAuthStore();

async function onSubmit() {
  error.value = null;
  submitting.value = true;
  try {
    await auth.register(email.value, password.value);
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
      <p class="mt-2 text-sm text-slate-500">
        We sent a confirmation link to <span class="font-medium text-slate-700">{{ email }}</span>.
        Click it to activate your account, then log in.
      </p>
      <p v-if="resent" class="mt-3 text-sm text-emerald-600">Sent again — check your inbox.</p>
      <button
        v-else
        type="button"
        class="mt-3 text-sm font-medium text-violet-600 hover:text-violet-700"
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
      <p class="mt-2 text-sm text-slate-500">Create a LoopCasts account.</p>

      <form class="mt-8 space-y-4" @submit.prevent="onSubmit">
        <div>
          <label for="email" class="block text-sm font-medium text-slate-700">Email</label>
          <input
            id="email"
            v-model="email"
            type="email"
            required
            autocomplete="email"
            class="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-violet-500 focus:outline-none focus:ring-1 focus:ring-violet-500"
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
          {{ submitting ? "Creating account…" : "Sign up" }}
        </button>
      </form>

      <p class="mt-6 text-center text-sm text-slate-500">
        Already have an account?
        <RouterLink to="/login" class="font-medium text-violet-600 hover:text-violet-700">
          Log in
        </RouterLink>
      </p>
    </template>
  </div>
</template>
