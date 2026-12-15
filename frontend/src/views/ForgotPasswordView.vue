<script setup>
import { ref } from "vue";
import { RouterLink } from "vue-router";
import { useAuthStore } from "../stores/auth";

const email = ref("");
const submitting = ref(false);
const done = ref(false);

const auth = useAuthStore();

async function onSubmit() {
  submitting.value = true;
  try {
    await auth.requestPasswordReset(email.value);
  } finally {
    // Always show the same "check your email" message, success or not —
    // the endpoint itself never reveals whether the address exists.
    submitting.value = false;
    done.value = true;
  }
}
</script>

<template>
  <div class="mx-auto max-w-sm px-6 py-20">
    <template v-if="done">
      <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Check your email</h1>
      <p class="mt-2 text-sm text-slate-500">
        If an account exists for <span class="font-medium text-slate-700">{{ email }}</span>, we've sent a
        password reset link.
      </p>
      <RouterLink
        to="/login"
        class="mt-8 block w-full rounded-lg bg-violet-600 py-2.5 text-center text-sm font-semibold text-white hover:bg-violet-700"
      >
        Back to log in
      </RouterLink>
    </template>

    <template v-else>
      <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Forgot password</h1>
      <p class="mt-2 text-sm text-slate-500">We'll email you a link to reset it.</p>

      <form class="mt-8 space-y-4" @submit.prevent="onSubmit">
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
        <button
          type="submit"
          :disabled="submitting"
          class="w-full rounded-lg bg-violet-600 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-violet-700 disabled:opacity-50"
        >
          {{ submitting ? "Sending…" : "Send reset link" }}
        </button>
      </form>
    </template>
  </div>
</template>
