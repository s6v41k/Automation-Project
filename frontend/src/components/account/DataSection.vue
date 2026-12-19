<script setup>
import { saveBlob } from "../../utils/download";
import { nextTick, ref } from "vue";
import { RouterLink, useRouter } from "vue-router";
import { useAuthStore } from "../../stores/auth";
import { useToastStore } from "../../stores/toast";
import { ApiError } from "../../api/client";
import { useShake } from "../../composables/motion";
import SwapText from "../ui/SwapText.vue";
import Icon from "../ui/Icon.vue";
import { t } from "../../i18n";

const auth = useAuthStore();
const toasts = useToastStore();
const router = useRouter();

const downloading = ref(false);
const downloadError = ref(null);

const confirming = ref(false);
const password = ref("");
const deleting = ref(false);
const deleteError = ref(null);
const { el: deleteForm, shake } = useShake();

async function download() {
  downloadError.value = null;
  downloading.value = true;
  try {
    const { blob, filename } = await auth.downloadMyData();
    saveBlob(blob, filename);
    toasts.success(t("data.dlDone"));
  } catch (err) {
    downloadError.value = err instanceof ApiError ? err.message : t("data.dlFailed");
  } finally {
    downloading.value = false;
  }
}

async function startDelete() {
  confirming.value = true;
  await nextTick();
  document.getElementById("delete-password")?.focus();
}

function keepAccount() {
  confirming.value = false;
  password.value = "";
  deleteError.value = null;
}

async function remove() {
  deleteError.value = null;
  deleting.value = true;
  try {
    await auth.deleteAccount(password.value);
    router.push({ name: "catalog", query: { deleted: "1" } });
  } catch (err) {
    deleteError.value = err instanceof ApiError ? err.message : t("data.delFailed");
    shake();
  } finally {
    deleting.value = false;
  }
}
</script>

<template>
  <section id="data" aria-labelledby="data-heading" class="mt-14 scroll-mt-24">
    <p class="eyebrow">{{ $t("data.eyebrow") }}</p>
    <h2 id="data-heading" class="font-display mt-2 text-2xl font-bold tracking-tight text-ink">{{ $t("data.title") }}</h2>

    <div class="card mt-5 divide-y divide-rule">
      <div class="p-6">
        <h3 class="font-medium text-ink">{{ $t("data.dlTitle") }}</h3>
        <p class="mt-1 text-sm text-ink-soft">
          {{ $t('data.dlText') }}
        </p>
        <p v-if="downloadError" role="alert" class="msg-error mt-2">{{ downloadError }}</p>
        <button type="button" :disabled="downloading" class="btn btn-ghost mt-4" @click="download">
          <Icon name="download" class="h-4 w-4" />
          <SwapText :text="downloading ? $t('data.dlPreparing') : $t('data.dlButton')" />
        </button>
      </div>

      <div class="p-6">
        <h3 class="font-medium text-ink">{{ $t("data.delTitle") }}</h3>
        <p class="mt-1 text-sm text-ink-soft">
          {{ $t("data.delA") }} <RouterLink to="/refunds" class="link">{{ $t("legal.refunds") }}</RouterLink>{{ $t("data.delB") }}
          <RouterLink to="/privacy" class="link">{{ $t("legal.privacy") }}</RouterLink>{{ $t("data.delC") }}
        </p>

        <button v-if="!confirming" type="button" class="btn btn-danger mt-4" @click="startDelete">
          <Icon name="trash" class="h-4 w-4" />
          {{ $t('data.delStart') }}
        </button>

        <form v-else ref="deleteForm" class="mt-5 max-w-sm space-y-3" @submit.prevent="remove">
          <div>
            <label for="delete-password" class="label">{{ $t('data.delConfirmPw') }}</label>
            <input
              id="delete-password"
              v-model="password"
              type="password"
              required
              autocomplete="current-password"
              class="input mt-1"
            />
          </div>
          <p v-if="deleteError" role="alert" class="msg-error">{{ deleteError }}</p>
          <div class="flex flex-wrap gap-3">
            <button type="submit" :disabled="deleting" class="btn btn-danger-solid">
              <SwapText :text="deleting ? $t('data.delDeleting') : $t('data.delGo')" />
            </button>
            <button type="button" class="btn btn-ghost" @click="keepAccount">{{ $t('data.delKeep') }}</button>
          </div>
        </form>
      </div>
    </div>
  </section>
</template>
