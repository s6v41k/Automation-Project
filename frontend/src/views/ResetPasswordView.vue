<script setup>
import { computed, ref } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { ApiError } from "../api/client";
import { useShake } from "../composables/motion";
import { confettiBurst } from "../utils/confetti";
import AuthCard from "../components/ui/AuthCard.vue";
import PasswordInput from "../components/ui/PasswordInput.vue";
import SwapText from "../components/ui/SwapText.vue";
import SuccessCheck from "../components/ui/SuccessCheck.vue";
import { t } from "../i18n";

const route = useRoute();
const auth = useAuthStore();

const password = ref("");
const error = ref(null);
const submitting = ref(false);
const done = ref(false);
const { el: formEl, shake } = useShake();
const checkEl = ref(null);

const card = computed(() =>
  done.value
    ? { eyebrow: t("auth.reset.done"), title: t("auth.reset.updated") }
    : { eyebrow: t("auth.forgot.eyebrow1"), title: t("auth.reset.title") }
);

async function onSubmit() {
  error.value = null;
  const token = route.query.token;
  if (!token) {
    error.value = t("auth.reset.missing");
    shake();
    return;
  }
  submitting.value = true;
  try {
    await auth.resetPassword(token, password.value);
    done.value = true;
    requestAnimationFrame(() => checkEl.value && confettiBurst(checkEl.value));
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t("auth.reset.failed");
    shake();
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <AuthCard v-bind="card">
    <Transition name="step" mode="out-in">
      <div v-if="done" key="done">
        <div ref="checkEl" class="inline-block"><SuccessCheck /></div>
        <p class="mt-3 text-sm text-ink-soft">{{ $t('auth.reset.now') }}</p>
        <RouterLink to="/login" class="btn btn-primary mt-6 w-full">{{ $t('nav.login') }}</RouterLink>
      </div>

      <form v-else key="form" ref="formEl" class="space-y-4" @submit.prevent="onSubmit">
        <PasswordInput
          id="password"
          v-model="password"
          :label="$t('auth.newPassword')"
          autocomplete="new-password"
          :minlength="8"
          :maxlength="72"
          :hint="$t('auth.reset.hint')"
        />
        <p v-if="error" role="alert" class="msg-error">{{ error }}</p>
        <button type="submit" :disabled="submitting" class="btn btn-primary w-full">
          <SwapText :text="submitting ? $t('auth.reset.saving') : $t('auth.reset.submit')" />
        </button>
      </form>
    </Transition>
  </AuthCard>
</template>
