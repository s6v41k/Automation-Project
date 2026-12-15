<script setup>
import { ref } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { ApiError } from "../api/client";

const route = useRoute();
const auth = useAuthStore();

const token = route.query.token;
const status = ref(token ? "confirm" : "invalid"); // confirm | done | invalid
const error = ref(null);
const submitting = ref(false);

// A button, not "unsubscribe on page load": email security scanners open links
// automatically, and that must not unsubscribe anyone.
async function confirm() {
  error.value = null;
  submitting.value = true;
  try {
    await auth.unsubscribe(token);
    status.value = "done";
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) {
      status.value = "invalid";
    } else {
      error.value = "Something went wrong. Please try again.";
    }
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <div class="mx-auto max-w-sm px-6 py-20">
    <template v-if="status === 'confirm'">
      <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Stop renewal reminders?</h1>
      <p class="mt-2 text-sm text-slate-600">
        We'll stop emailing you before your plan ends. You'll still get emails you need — login codes,
        invoices and security notices. You can turn reminders back on any time in your account.
      </p>
      <p v-if="error" role="alert" class="mt-4 text-sm text-red-700">{{ error }}</p>
      <button
        type="button"
        :disabled="submitting"
        class="mt-8 w-full rounded-lg bg-violet-600 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-violet-700 disabled:opacity-50"
        @click="confirm"
      >
        {{ submitting ? "Working…" : "Unsubscribe" }}
      </button>
    </template>

    <template v-else-if="status === 'done'">
      <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">You're unsubscribed</h1>
      <p class="mt-2 text-sm text-slate-600" role="status">
        We won't send you renewal reminders any more. Plans don't renew automatically, so nothing will be
        charged either way.
      </p>
      <RouterLink to="/" class="mt-8 inline-block text-sm font-medium text-violet-700 underline">
        Back to LoopCasts
      </RouterLink>
    </template>

    <template v-else>
      <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">This link doesn't work</h1>
      <p class="mt-2 text-sm text-slate-600">
        It may be incomplete or out of date. Log in and switch reminder emails off in your account instead.
      </p>
      <RouterLink to="/account" class="mt-8 inline-block text-sm font-medium text-violet-700 underline">
        Go to my account
      </RouterLink>
    </template>
  </div>
</template>
