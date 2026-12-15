<script setup>
import { ref } from "vue";
import { RouterLink, useRouter, useRoute } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { ApiError } from "../api/client";

const email = ref("");
const password = ref("");
const code = ref("");
const step = ref("password"); // "password" | "otp"
const error = ref(null);
const needsVerification = ref(false);
const submitting = ref(false);
const resent = ref(false);

const auth = useAuthStore();
const router = useRouter();
const route = useRoute();

async function submitPassword() {
  error.value = null;
  needsVerification.value = false;
  submitting.value = true;
  try {
    await auth.login(email.value, password.value);
    step.value = "otp";
  } catch (err) {
    if (err instanceof ApiError && err.status === 403) {
      needsVerification.value = true;
      error.value = err.message;
    } else {
      error.value = err instanceof ApiError ? err.message : "Login failed.";
    }
  } finally {
    submitting.value = false;
  }
}

async function resendVerification() {
  resent.value = false;
  try {
    await auth.resendVerification(email.value);
  } finally {
    resent.value = true;
  }
}

async function submitOtp() {
  error.value = null;
  submitting.value = true;
  try {
    await auth.verifyOtp(email.value, code.value);
    router.push(route.query.redirect ?? { name: "account" });
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Invalid or expired code.";
  } finally {
    submitting.value = false;
  }
}

async function resendCode() {
  error.value = null;
  try {
    await auth.login(email.value, password.value);
  } catch {
    // ignore — the user is already on the OTP screen regardless
  }
}
</script>

<template>
  <div class="mx-auto max-w-sm px-6 py-20">
    <template v-if="step === 'password'">
      <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Log in</h1>
      <p class="mt-2 text-sm text-slate-500">Access your LoopCasts member area.</p>
      <p
        v-if="route.query.expired"
        role="status"
        class="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800"
      >
        Your session ended. Please log in again.
      </p>

      <form class="mt-8 space-y-4" @submit.prevent="submitPassword">
        <div>
          <label for="email" class="block text-sm font-medium text-slate-700">Email</label>
          <input
            id="email"
            v-model="email"
            type="email"
            required
            autocomplete="email"
            class="mt-1 w-full rounded-lg border border-slate-500 px-3 py-2 text-sm focus:border-violet-600 focus:outline-none focus:ring-1 focus:ring-violet-500"
          />
        </div>
        <div>
          <div class="flex items-center justify-between">
            <label for="password" class="block text-sm font-medium text-slate-700">Password</label>
            <RouterLink to="/forgot-password" class="text-xs text-violet-600 hover:text-violet-700">
              Forgot password?
            </RouterLink>
          </div>
          <input
            id="password"
            v-model="password"
            type="password"
            required
            autocomplete="current-password"
            class="mt-1 w-full rounded-lg border border-slate-500 px-3 py-2 text-sm focus:border-violet-600 focus:outline-none focus:ring-1 focus:ring-violet-500"
          />
        </div>

        <p v-if="error" role="alert" class="text-sm text-red-700">{{ error }}</p>
        <button
          v-if="needsVerification && !resent"
          type="button"
          class="text-sm font-medium text-violet-700 underline hover:text-violet-800"
          @click="resendVerification"
        >
          Resend verification email
        </button>
        <p v-if="resent" role="status" class="text-sm text-emerald-700">
          If that account exists, a new verification email is on its way.
        </p>

        <button
          type="submit"
          :disabled="submitting"
          class="w-full rounded-lg bg-violet-600 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-violet-700 disabled:opacity-50"
        >
          {{ submitting ? "Checking…" : "Continue" }}
        </button>
      </form>

      <p class="mt-6 text-center text-sm text-slate-500">
        No account yet?
        <RouterLink to="/register" class="font-medium text-violet-600 hover:text-violet-700">
          Sign up
        </RouterLink>
      </p>
    </template>

    <template v-else>
      <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Check your email</h1>
      <p class="mt-2 text-sm text-slate-500">
        We sent a one-time code to <span class="font-medium text-slate-700">{{ email }}</span>. Enter it below to finish logging in.
      </p>

      <form class="mt-8 space-y-4" @submit.prevent="submitOtp">
        <div>
          <label for="code" class="block text-sm font-medium text-slate-700">Login code</label>
          <input
            id="code"
            v-model="code"
            type="text"
            inputmode="numeric"
            autocomplete="one-time-code"
            maxlength="6"
            required
            placeholder="123456"
            class="mt-1 w-full rounded-lg border border-slate-500 px-3 py-2 text-center text-lg tracking-[0.3em] focus:border-violet-600 focus:outline-none focus:ring-1 focus:ring-violet-500"
          />
        </div>

        <p v-if="error" class="text-sm text-red-700">{{ error }}</p>

        <button
          type="submit"
          :disabled="submitting"
          class="w-full rounded-lg bg-violet-600 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-violet-700 disabled:opacity-50"
        >
          {{ submitting ? "Verifying…" : "Verify and log in" }}
        </button>
        <div class="flex items-center justify-between">
          <button type="button" class="text-sm text-slate-500 hover:text-slate-900" @click="step = 'password'">
            Back
          </button>
          <button type="button" class="text-sm text-violet-600 hover:text-violet-700" @click="resendCode">
            Resend code
          </button>
        </div>
      </form>
    </template>
  </div>
</template>
