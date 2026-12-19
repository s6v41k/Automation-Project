<script setup>
import { computed, onMounted, ref } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { ApiError } from "../api/client";
import { confettiBurst } from "../utils/confetti";
import AuthCard from "../components/ui/AuthCard.vue";
import SuccessCheck from "../components/ui/SuccessCheck.vue";
import Icon from "../components/ui/Icon.vue";
import { t } from "../i18n";

const route = useRoute();
const auth = useAuthStore();
const status = ref("verifying"); // "verifying" | "ok" | "error"
const error = ref(null);
const checkEl = ref(null);

const card = computed(
  () =>
    ({
      verifying: { eyebrow: t("auth.ver.eyebrow"), title: t("auth.ver.confirming") },
      ok: { eyebrow: t("auth.ver.okEyebrow"), title: t("auth.ver.okTitle") },
      error: { eyebrow: t("auth.ver.failEyebrow"), title: t("auth.ver.failTitle") },
    })[status.value]
);

onMounted(async () => {
  const token = route.query.token;
  if (!token) {
    status.value = "error";
    error.value = t("auth.ver.missing");
    return;
  }
  try {
    await auth.verifyEmail(token);
    status.value = "ok";
    requestAnimationFrame(() => checkEl.value && confettiBurst(checkEl.value));
  } catch (err) {
    status.value = "error";
    error.value = err instanceof ApiError ? err.message : t("auth.ver.failed");
  }
});
</script>

<template>
  <AuthCard v-bind="card">
    <Transition name="step" mode="out-in">
      <div v-if="status === 'verifying'" key="v" class="skeleton h-12 w-full" aria-busy="true">
        <span class="sr-only" role="status">{{ $t('auth.ver.verifying') }}</span>
      </div>

      <div v-else-if="status === 'ok'" key="ok">
        <div ref="checkEl" class="inline-block"><SuccessCheck /></div>
        <p class="mt-3 text-sm text-ink-soft">{{ $t('auth.ver.active') }}</p>
        <RouterLink to="/login" class="btn btn-primary mt-6 w-full">{{ $t('nav.login') }}</RouterLink>
      </div>

      <div v-else key="err">
        <Icon name="warn" class="h-9 w-9 text-danger" />
        <p role="alert" class="msg-error mt-3">{{ error }}</p>
        <RouterLink to="/register" class="btn btn-ghost mt-6 w-full">{{ $t('auth.ver.again') }}</RouterLink>
      </div>
    </Transition>
  </AuthCard>
</template>
