<script setup>
import { computed, ref } from "vue";
import { RouterLink } from "vue-router";
import { useAuthStore } from "../stores/auth";
import AuthCard from "../components/ui/AuthCard.vue";
import SwapText from "../components/ui/SwapText.vue";
import Icon from "../components/ui/Icon.vue";

const email = ref("");
const submitting = ref(false);
const done = ref(false);

const auth = useAuthStore();

const card = computed(() =>
  done.value
    ? { eyebrow: "// 02 Sent", title: "Check your email" }
    : { eyebrow: "// 01 Recovery", title: "Forgot password", subtitle: "We'll email you a link to reset it." }
);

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
  <AuthCard v-bind="card">
    <Transition name="step" mode="out-in">
      <div v-if="done" key="done">
        <Icon name="mail" class="animate-pop h-9 w-9 text-accent" />
        <p class="mt-3 text-sm text-ink-soft">
          If an account exists for <span class="font-medium text-ink">{{ email }}</span>, we've sent a password reset link.
        </p>
        <RouterLink to="/login" class="btn btn-primary mt-6 w-full">Back to log in</RouterLink>
      </div>

      <form v-else key="form" class="space-y-4" @submit.prevent="onSubmit">
        <div>
          <label for="email" class="label">Email</label>
          <input id="email" v-model="email" type="email" required autocomplete="email" class="input mt-1" />
        </div>
        <button type="submit" :disabled="submitting" class="btn btn-primary w-full">
          <SwapText :text="submitting ? 'Sending…' : 'Send reset link'" />
        </button>
        <p class="text-center text-sm text-ink-soft">
          <RouterLink to="/login" class="link">Back to log in</RouterLink>
        </p>
      </form>
    </Transition>
  </AuthCard>
</template>
