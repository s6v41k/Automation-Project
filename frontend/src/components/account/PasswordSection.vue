<script setup>
import { ref } from "vue";
import { useAuthStore } from "../../stores/auth";
import { useToastStore } from "../../stores/toast";
import { ApiError } from "../../api/client";
import { useShake } from "../../composables/motion";
import PasswordInput from "../ui/PasswordInput.vue";
import SwapText from "../ui/SwapText.vue";
import { t } from "../../i18n";

const auth = useAuthStore();
const toasts = useToastStore();

const currentPassword = ref("");
const newPassword = ref("");
const error = ref(null);
const saving = ref(false);
const { el: formEl, shake } = useShake();

async function submit() {
  error.value = null;
  saving.value = true;
  try {
    await auth.changePassword(currentPassword.value, newPassword.value);
    toasts.success(t("pw.updated"));
    currentPassword.value = "";
    newPassword.value = "";
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t("pw.failed");
    shake();
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <section id="password" aria-labelledby="password-heading" class="mt-14 scroll-mt-24">
    <p class="eyebrow">{{ $t("pw.eyebrow") }}</p>
    <h2 id="password-heading" class="font-display mt-2 text-2xl font-bold tracking-tight text-ink">{{ $t("pw.title") }}</h2>
    <p class="mt-1 text-sm text-ink-soft">{{ $t("pw.note") }}</p>

    <form ref="formEl" class="card mt-5 max-w-md space-y-4 p-6" @submit.prevent="submit">
      <PasswordInput id="current-password" v-model="currentPassword" :label="$t('pw.current')" autocomplete="current-password" />
      <PasswordInput
        id="new-password"
        v-model="newPassword"
        :label="$t('auth.newPassword')"
        autocomplete="new-password"
        :minlength="8"
        :maxlength="72"
        :hint="$t('auth.reset.hint')"
      />
      <p v-if="error" role="alert" class="msg-error">{{ error }}</p>
      <button type="submit" :disabled="saving" class="btn btn-ghost">
        <SwapText :text="saving ? $t('auth.reset.saving') : $t('pw.update')" />
      </button>
    </form>
  </section>
</template>
