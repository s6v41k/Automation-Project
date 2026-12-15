<script setup>
import { ref } from "vue";
import { RouterLink, useRouter } from "vue-router";
import { useAuthStore } from "../../stores/auth";
import { ApiError } from "../../api/client";

const auth = useAuthStore();
const router = useRouter();

const downloading = ref(false);
const downloadError = ref(null);

const confirming = ref(false);
const password = ref("");
const deleting = ref(false);
const deleteError = ref(null);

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
  } catch (err) {
    downloadError.value = err instanceof ApiError ? err.message : "Could not download your data.";
  } finally {
    downloading.value = false;
  }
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
  } finally {
    deleting.value = false;
  }
}
</script>

<template>
  <section aria-labelledby="data-heading" class="mt-10">
    <h2 id="data-heading" class="text-lg font-semibold text-slate-900">Your data</h2>

    <div class="mt-4 space-y-8 rounded-2xl border border-slate-200 bg-white p-6">
      <div>
        <h3 class="font-medium text-slate-900">Download a copy</h3>
        <p class="mt-1 text-sm text-slate-600">
          Everything we hold about you — account details, orders, invoices and payments — as a JSON file.
        </p>
        <p v-if="downloadError" role="alert" class="mt-2 text-sm text-red-700">{{ downloadError }}</p>
        <button
          type="button"
          :disabled="downloading"
          class="mt-3 rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          @click="download"
        >
          {{ downloading ? "Preparing…" : "Download my data" }}
        </button>
      </div>

      <div class="border-t border-slate-200 pt-6">
        <h3 class="font-medium text-slate-900">Delete your account</h3>
        <p class="mt-1 text-sm text-slate-600">
          This permanently erases your account and sign-in data, and you lose access straight away — including
          any time left on your plan (see the
          <RouterLink to="/refunds" class="font-medium text-violet-700 underline">Refund Policy</RouterLink>). It
          can't be undone. Invoices and the orders behind them are kept, no longer linked to you, because
          accounting law requires it (details in the
          <RouterLink to="/privacy" class="font-medium text-violet-700 underline">Privacy Policy</RouterLink>).
        </p>

        <button
          v-if="!confirming"
          type="button"
          class="mt-3 rounded-lg border border-red-300 px-4 py-2 text-sm font-medium text-red-700 hover:bg-red-50"
          @click="confirming = true"
        >
          Delete my account…
        </button>

        <form v-else class="mt-4 max-w-sm space-y-3" @submit.prevent="remove">
          <div>
            <label for="delete-password" class="block text-sm font-medium text-slate-700">
              Enter your password to confirm
            </label>
            <input
              id="delete-password"
              v-model="password"
              type="password"
              required
              autocomplete="current-password"
              class="mt-1 w-full rounded-lg border border-slate-500 px-3 py-2 text-sm focus:border-violet-600 focus:outline-none focus:ring-2 focus:ring-violet-200"
            />
          </div>
          <p v-if="deleteError" role="alert" class="text-sm text-red-700">{{ deleteError }}</p>
          <div class="flex flex-wrap gap-3">
            <button
              type="submit"
              :disabled="deleting"
              class="rounded-lg bg-red-700 px-4 py-2 text-sm font-semibold text-white hover:bg-red-800 disabled:opacity-50"
            >
              {{ deleting ? "Deleting…" : "Permanently delete my account" }}
            </button>
            <button
              type="button"
              class="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              @click="keepAccount"
            >
              Keep my account
            </button>
          </div>
        </form>
      </div>
    </div>
  </section>
</template>
