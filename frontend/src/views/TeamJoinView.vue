<script setup>
import { computed, onMounted, ref } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { useTeamStore } from "../stores/team";
import { ApiError } from "../api/client";
import AuthCard from "../components/ui/AuthCard.vue";
import SuccessCheck from "../components/ui/SuccessCheck.vue";
import SwapText from "../components/ui/SwapText.vue";
import Icon from "../components/ui/Icon.vue";

// The page behind the link in the invitation email. Joining is a button, not
// something that happens on load: email scanners open links, and that must not join anyone.
const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const teamStore = useTeamStore();

const token = String(route.query.token ?? "");
const status = ref("loading"); // loading | invite | done | invalid
const invite = ref(null);
const error = ref(null);
const joining = ref(false);

const signedInAsOther = computed(
  () => auth.isAuthenticated && auth.user && invite.value && auth.user.email.toLowerCase() !== invite.value.email,
);

const card = computed(
  () =>
    ({
      loading: { eyebrow: "// Team invitation", title: "One moment…" },
      invite: { eyebrow: "// Team invitation", title: "Join a team" },
      done: { eyebrow: "// Team invitation", title: "You're on the team" },
      invalid: { eyebrow: "// Team invitation", title: "This invitation doesn't work" },
    })[status.value],
);

onMounted(async () => {
  if (!token) {
    status.value = "invalid";
    return;
  }
  try {
    invite.value = await teamStore.preview(token);
    if (auth.isAuthenticated && !auth.user) await auth.fetchMe().catch(() => {});
    status.value = "invite";
  } catch {
    status.value = "invalid";
  }
});

async function join() {
  error.value = null;
  joining.value = true;
  try {
    await teamStore.join(token);
    await auth.fetchMe();
    status.value = "done";
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Something went wrong. Please try again.";
  } finally {
    joining.value = false;
  }
}

function switchAccount() {
  auth.logout();
  router.go(0);
}
</script>

<template>
  <AuthCard v-bind="card">
    <Transition name="step" mode="out-in">
      <div v-if="status === 'loading'" key="loading" aria-busy="true">
        <p class="sr-only" role="status">Checking the invitation…</p>
        <div class="skeleton h-5 w-full" />
        <div class="skeleton mt-3 h-5 w-2/3" />
      </div>

      <div v-else-if="status === 'invite'" key="invite">
        <p class="text-sm text-ink-soft">
          <strong class="text-ink">{{ invite.owner_email }}</strong> invited you to their LoopCasts team licence. You'll
          get access to all courses for as long as their plan runs.
        </p>
        <p class="mt-2 text-sm text-ink-soft">
          The invitation is for <span class="font-mono text-ink">{{ invite.email }}</span>.
        </p>

        <template v-if="!auth.isAuthenticated">
          <p class="mt-5 text-sm text-ink-soft">Sign in with that address to accept. No account yet? Create one first, confirm your email, then open this link again.</p>
          <RouterLink :to="{ name: 'login', query: { redirect: `/team/join?token=${token}` } }" class="btn btn-primary mt-6 w-full">
            <Icon name="lock" class="h-4 w-4" />
            Sign in
          </RouterLink>
          <RouterLink :to="{ name: 'register' }" class="btn btn-ghost mt-3 w-full">Create an account</RouterLink>
        </template>

        <template v-else-if="signedInAsOther">
          <p role="alert" class="notice notice-bad mt-5">
            You're signed in as {{ auth.user.email }}. This invitation only works for {{ invite.email }}.
          </p>
          <button type="button" class="btn btn-ghost mt-4 w-full" @click="switchAccount">Log out and switch account</button>
        </template>

        <template v-else>
          <p v-if="error" role="alert" class="msg-error mt-5">{{ error }}</p>
          <button type="button" :disabled="joining" class="btn btn-primary mt-6 w-full" @click="join">
            <SwapText :text="joining ? 'Joining…' : 'Join the team'" />
          </button>
        </template>
      </div>

      <div v-else-if="status === 'done'" key="done">
        <SuccessCheck />
        <p class="mt-3 text-sm text-ink-soft" role="status">
          You now have access to all courses. It follows the team plan, so it renews whenever the team's plan does.
        </p>
        <RouterLink to="/" class="btn btn-primary mt-6 w-full">Browse courses</RouterLink>
      </div>

      <div v-else key="invalid">
        <Icon name="warn" class="h-9 w-9 text-amber" />
        <p class="mt-3 text-sm text-ink-soft">
          It may have expired or already been used. Ask the person who invited you to send a new one.
        </p>
        <RouterLink to="/" class="btn btn-ghost mt-6 w-full">Back to LoopCasts</RouterLink>
      </div>
    </Transition>
  </AuthCard>
</template>
