<script setup>
import { computed, ref } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { ApiError } from "../api/client";
import AuthCard from "../components/ui/AuthCard.vue";
import SuccessCheck from "../components/ui/SuccessCheck.vue";
import SwapText from "../components/ui/SwapText.vue";
import Icon from "../components/ui/Icon.vue";
import { t } from "../i18n";

const route = useRoute();
const auth = useAuthStore();

const token = route.query.token;
const status = ref(token ? "confirm" : "invalid"); // confirm | done | invalid
const error = ref(null);
const submitting = ref(false);

const card = computed(
  () =>
    ({
      confirm: { eyebrow: t("unsub.eyebrow"), title: t("unsub.confirmTitle") },
      done: { eyebrow: t("unsub.eyebrow"), title: t("unsub.doneTitle") },
      invalid: { eyebrow: t("unsub.eyebrow"), title: t("unsub.invalidTitle") },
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
      error.value = t("common.wrong");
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
          {{ $t("unsub.confirmText") }}
        </p>
        <p v-if="error" role="alert" class="msg-error mt-4">{{ error }}</p>
        <button type="button" :disabled="submitting" class="btn btn-primary mt-7 w-full" @click="confirm">
          <SwapText :text="submitting ? $t('unsub.working') : $t('unsub.button')" />
        </button>
      </div>

      <div v-else-if="status === 'done'" key="done">
        <SuccessCheck />
        <p class="mt-3 text-sm text-ink-soft" role="status">
          {{ $t("unsub.doneText") }}
        </p>
        <RouterLink to="/" class="btn btn-ghost mt-6 w-full">{{ $t('common.backHome') }}</RouterLink>
      </div>

      <div v-else key="invalid">
        <Icon name="warn" class="h-9 w-9 text-amber" />
        <p class="mt-3 text-sm text-ink-soft">
          {{ $t('unsub.invalidText') }}
        </p>
        <RouterLink to="/account#preferences" class="btn btn-ghost mt-6 w-full">{{ $t('unsub.toAccount') }}</RouterLink>
      </div>
    </Transition>
  </AuthCard>
</template>
