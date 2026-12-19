<script setup>
import { computed, ref } from "vue";
import { RouterLink, useRouter, useRoute } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { useToastStore } from "../stores/toast";
import { ApiError } from "../api/client";
import { useShake } from "../composables/motion";
import AuthCard from "../components/ui/AuthCard.vue";
import PasswordInput from "../components/ui/PasswordInput.vue";
import SwapText from "../components/ui/SwapText.vue";
import { t } from "../i18n";

const email = ref("");
const password = ref("");
const code = ref("");
const step = ref("password"); // "password" | "otp"
const error = ref(null);
const needsVerification = ref(false);
const submitting = ref(false);
const resent = ref(false);

const auth = useAuthStore();
const toasts = useToastStore();
const router = useRouter();
const route = useRoute();
const { el: formEl, shake } = useShake();

const card = computed(() =>
  step.value === "password"
    ? { eyebrow: t("auth.login.eyebrow1"), title: t("auth.login.title"), subtitle: t("auth.login.subtitle") }
    : {
        eyebrow: t("auth.login.eyebrow2"),
        title: t("auth.checkEmail"),
        subtitle: t("auth.login.otpSubtitle", { email: email.value }),
      }
);

function fail(message) {
  error.value = message;
  shake();
}

async function submitPassword() {
  error.value = null;
  needsVerification.value = false;
  submitting.value = true;
  try {
    await auth.login(email.value, password.value);
    step.value = "otp";
  } catch (err) {
    if (err instanceof ApiError && err.status === 403) needsVerification.value = true;
    fail(err instanceof ApiError ? err.message : t("auth.login.failed"));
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
    fail(err instanceof ApiError ? err.message : t("auth.login.badCode"));
  } finally {
    submitting.value = false;
  }
}

async function resendCode() {
  error.value = null;
  try {
    await auth.login(email.value, password.value);
    toasts.success(t("auth.login.newCode"));
  } catch (err) {
    fail(err instanceof ApiError ? err.message : t("auth.login.newCodeFailed"));
  }
}
</script>

<template>
  <AuthCard v-bind="card">
    <p v-if="route.query.expired && step === 'password'" role="status" class="notice notice-warn mb-5">
      {{ $t('auth.login.expired') }}
    </p>

    <Transition name="step" mode="out-in">
      <form v-if="step === 'password'" key="password" ref="formEl" class="space-y-4" @submit.prevent="submitPassword">
        <div>
          <label for="email" class="label">{{ $t('auth.email') }}</label>
          <input
            id="email"
            v-model="email"
            type="email"
            required
            autocomplete="email"
            class="input mt-1"
          />
        </div>
        <div>
          <PasswordInput id="password" v-model="password" :label="$t('auth.password')" autocomplete="current-password" />
          <p class="mt-2 text-right text-xs">
            <RouterLink to="/forgot-password" class="link">{{ $t('auth.login.forgot') }}</RouterLink>
          </p>
        </div>

        <p v-if="error" role="alert" class="msg-error">{{ error }}</p>
        <button
          v-if="needsVerification && !resent"
          type="button"
          class="link text-sm font-medium"
          @click="resendVerification"
        >
          {{ $t('auth.login.resendVerify') }}
        </button>
        <p v-if="resent" role="status" class="msg-ok">{{ $t('auth.login.resentVerify') }}</p>

        <button type="submit" :disabled="submitting" class="btn btn-primary w-full">
          <SwapText :text="submitting ? $t('auth.login.checking') : $t('auth.login.continue')" />
        </button>

        <p class="pt-1 text-center text-sm text-ink-soft">
          {{ $t('auth.login.noAccount') }} <RouterLink to="/register" class="link font-medium">{{ $t('nav.signup') }}</RouterLink>
        </p>
      </form>

      <form v-else key="otp" ref="formEl" class="space-y-4" @submit.prevent="submitOtp">
        <div>
          <label for="code" class="label">{{ $t('auth.login.code') }}</label>
          <input
            id="code"
            v-model="code"
            type="text"
            inputmode="numeric"
            autocomplete="one-time-code"
            maxlength="6"
            required
            placeholder="000000"
            class="input mt-1 text-center font-mono text-2xl tracking-[0.5em]"
          />
        </div>

        <p v-if="error" role="alert" class="msg-error">{{ error }}</p>

        <button type="submit" :disabled="submitting" class="btn btn-primary w-full">
          <SwapText :text="submitting ? $t('auth.login.verifying') : $t('auth.login.verify')" />
        </button>

        <div class="flex items-center justify-between text-sm">
          <button type="button" class="text-ink-soft transition-colors hover:text-ink" @click="step = 'password'">
            {{ $t('auth.login.back') }}
          </button>
          <button type="button" class="link font-medium" @click="resendCode">{{ $t('auth.login.resendCode') }}</button>
        </div>
      </form>
    </Transition>
  </AuthCard>
</template>
