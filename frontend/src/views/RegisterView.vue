<script setup>
import { computed, ref } from "vue";
import { RouterLink } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { useToastStore } from "../stores/toast";
import { ApiError } from "../api/client";
import { useShake } from "../composables/motion";
import AuthCard from "../components/ui/AuthCard.vue";
import PasswordInput from "../components/ui/PasswordInput.vue";
import AppCheckbox from "../components/ui/AppCheckbox.vue";
import SwapText from "../components/ui/SwapText.vue";
import Icon from "../components/ui/Icon.vue";
import { t } from "../i18n";

const email = ref("");
const password = ref("");
// Deliberately starts unticked — consent has to be an active choice.
const acceptTerms = ref(false);
const error = ref(null);
const submitting = ref(false);
const done = ref(false);

const auth = useAuthStore();
const toasts = useToastStore();
const { el: formEl, shake } = useShake();

const card = computed(() =>
  done.value
    ? { eyebrow: t("auth.reg.eyebrow2"), title: t("auth.checkEmail") }
    : { eyebrow: t("auth.reg.eyebrow1"), title: t("auth.reg.title"), subtitle: t("auth.reg.subtitle") }
);

async function onSubmit() {
  error.value = null;
  submitting.value = true;
  try {
    await auth.register(email.value, password.value, acceptTerms.value);
    done.value = true;
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t("auth.reg.failed");
    shake();
  } finally {
    submitting.value = false;
  }
}

async function resend() {
  try {
    await auth.resendVerification(email.value);
  } finally {
    toasts.success(t("auth.reg.resent"));
  }
}
</script>

<template>
  <AuthCard v-bind="card">
    <Transition name="step" mode="out-in">
      <div v-if="done" key="done">
        <div class="flex items-center gap-3 text-accent">
          <Icon name="mail" class="animate-pop h-9 w-9" />
        </div>
        <p class="mt-3 text-sm text-ink-soft">
          {{ $t("auth.reg.sentA") }} <span class="font-medium text-ink">{{ email }}</span>{{ $t("auth.reg.sentB") }}
        </p>
        <button type="button" class="link mt-3 text-sm font-medium" @click="resend">{{ $t('auth.reg.resend') }}</button>
        <RouterLink to="/login" class="btn btn-primary mt-6 w-full">{{ $t('auth.backToLogin') }}</RouterLink>
      </div>

      <form v-else key="form" ref="formEl" class="space-y-4" @submit.prevent="onSubmit">
        <div>
          <label for="email" class="label">{{ $t('auth.email') }}</label>
          <input id="email" v-model="email" type="email" required autocomplete="email" class="input mt-1" />
        </div>
        <PasswordInput
          id="password"
          v-model="password"
          :label="$t('auth.password')"
          autocomplete="new-password"
          :minlength="8"
          :maxlength="72"
          :hint="$t('auth.reg.hint')"
        />

        <AppCheckbox id="accept-terms" v-model="acceptTerms" required>
          {{ $t("auth.reg.agreeA") }}
          <RouterLink to="/terms" target="_blank" class="link font-medium">{{ $t("legal.terms") }}</RouterLink>
          {{ $t("auth.reg.agreeB") }}
          <RouterLink to="/privacy" target="_blank" class="link font-medium">{{ $t("legal.privacy") }}</RouterLink>{{ $t("auth.reg.agreeEnd") }}
        </AppCheckbox>

        <p v-if="error" role="alert" class="msg-error">{{ error }}</p>

        <button type="submit" :disabled="submitting || !acceptTerms" class="btn btn-primary w-full">
          <SwapText :text="submitting ? $t('auth.reg.creating') : $t('auth.reg.title')" />
        </button>

        <p class="pt-1 text-center text-sm text-ink-soft">
          {{ $t('auth.reg.have') }} <RouterLink to="/login" class="link font-medium">{{ $t('nav.login') }}</RouterLink>
        </p>
      </form>
    </Transition>
  </AuthCard>
</template>
