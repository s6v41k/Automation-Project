<script setup>
import { computed, ref } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { ApiError } from "../api/client";
import AuthCard from "../components/ui/AuthCard.vue";
import SuccessCheck from "../components/ui/SuccessCheck.vue";
import SwapText from "../components/ui/SwapText.vue";
import Icon from "../components/ui/Icon.vue";

const route = useRoute();
const auth = useAuthStore();

const token = route.query.token;
const status = ref(token ? "confirm" : "invalid"); // confirm | done | invalid
const error = ref(null);
const submitting = ref(false);

const card = computed(
  () =>
    ({
      confirm: { eyebrow: "// Email preferences", title: "Stop these emails?" },
      done: { eyebrow: "// Email preferences", title: "You're unsubscribed" },
      invalid: { eyebrow: "// Email preferences", title: "This link doesn't work" },
    })[status.value]
);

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
  <AuthCard v-bind="card">
    <Transition name="step" mode="out-in">
      <div v-if="status === 'confirm'" key="confirm">
        <p class="text-sm text-ink-soft">
          We'll stop emailing you before your plan ends, when you pause a course, and about new courses. You'll still get emails you need — login codes, invoices
          and security notices. You can turn them back on any time in your account.
        </p>
        <p v-if="error" role="alert" class="msg-error mt-4">{{ error }}</p>
        <button type="button" :disabled="submitting" class="btn btn-primary mt-7 w-full" @click="confirm">
          <SwapText :text="submitting ? 'Working…' : 'Unsubscribe'" />
        </button>
      </div>

      <div v-else-if="status === 'done'" key="done">
        <SuccessCheck />
        <p class="mt-3 text-sm text-ink-soft" role="status">
          We won't send you reminder or new-course emails any more. Plans don't renew automatically, so nothing will be
          charged either way.
        </p>
        <RouterLink to="/" class="btn btn-ghost mt-6 w-full">Back to LoopCasts</RouterLink>
      </div>

      <div v-else key="invalid">
        <Icon name="warn" class="h-9 w-9 text-amber" />
        <p class="mt-3 text-sm text-ink-soft">
          It may be incomplete or out of date. Log in and switch these emails off in your account instead.
        </p>
        <RouterLink to="/account#preferences" class="btn btn-ghost mt-6 w-full">Go to my account</RouterLink>
      </div>
    </Transition>
  </AuthCard>
</template>
