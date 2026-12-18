<script setup>
import { nextTick, ref } from "vue";
import { RouterLink, useRouter } from "vue-router";
import { useAuthStore } from "../../stores/auth";
import { useToastStore } from "../../stores/toast";
import { ApiError } from "../../api/client";
import { useShake } from "../../composables/motion";
import SwapText from "../ui/SwapText.vue";
import Icon from "../ui/Icon.vue";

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
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    toasts.success("Your data export has been downloaded.");
  } catch (err) {
    downloadError.value = err instanceof ApiError ? err.message : "Could not download your data.";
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
    deleteError.value = err instanceof ApiError ? err.message : "Could not delete the account.";
    shake();
  } finally {
    deleting.value = false;
  }
}
</script>

<template>
  <section id="data" aria-labelledby="data-heading" class="mt-14 scroll-mt-24">
    <p class="eyebrow">// 04 Privacy</p>
    <h2 id="data-heading" class="font-display mt-2 text-2xl font-bold tracking-tight text-ink">Your data</h2>

    <div class="card mt-5 divide-y divide-rule">
      <div class="p-6">
        <h3 class="font-medium text-ink">Download a copy</h3>
        <p class="mt-1 text-sm text-ink-soft">
          Everything we hold about you — account details, orders, invoices and payments — as a JSON file.
        </p>
        <p v-if="downloadError" role="alert" class="msg-error mt-2">{{ downloadError }}</p>
        <button type="button" :disabled="downloading" class="btn btn-ghost mt-4" @click="download">
          <Icon name="download" class="h-4 w-4" />
          <SwapText :text="downloading ? 'Preparing…' : 'Download my data'" />
        </button>
      </div>

      <div class="p-6">
        <h3 class="font-medium text-ink">Delete your account</h3>
        <p class="mt-1 text-sm text-ink-soft">
          This permanently erases your account and sign-in data, and you lose access straight away — including any
          time left on your plan (see the <RouterLink to="/refunds" class="link">Refund Policy</RouterLink>). It
          can't be undone. Invoices and the orders behind them are kept, no longer linked to you, because
          accounting law requires it (details in the <RouterLink to="/privacy" class="link">Privacy Policy</RouterLink>).
        </p>

        <button v-if="!confirming" type="button" class="btn btn-danger mt-4" @click="startDelete">
          <Icon name="trash" class="h-4 w-4" />
          Delete my account…
        </button>

        <form v-else ref="deleteForm" class="mt-5 max-w-sm space-y-3" @submit.prevent="remove">
          <div>
            <label for="delete-password" class="label">Enter your password to confirm</label>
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
              <SwapText :text="deleting ? 'Deleting…' : 'Permanently delete my account'" />
            </button>
            <button type="button" class="btn btn-ghost" @click="keepAccount">Keep my account</button>
          </div>
        </form>
      </div>
    </div>
  </section>
</template>
