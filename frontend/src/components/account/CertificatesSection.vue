<script setup>
import { onMounted, ref } from "vue";
import { RouterLink } from "vue-router";
import { apiFetch, ApiError } from "../../api/client";
import { useAuthStore } from "../../stores/auth";
import { copyVerificationLink, downloadCertificate } from "../../composables/certificates";
import Icon from "../ui/Icon.vue";

// The certificates earned so far. Nothing is shown until there is one.
const auth = useAuthStore();
const items = ref([]);
const error = ref("");

onMounted(async () => {
  items.value = await apiFetch("/me/certificates", { token: auth.token }).catch(() => []);
});

async function download(item) {
  error.value = "";
  try {
    await downloadCertificate(item.code);
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not download the certificate.";
  }
}

const date = (iso) => new Date(iso).toISOString().slice(0, 10);
</script>

<template>
  <section v-if="items.length" class="mt-10" aria-labelledby="certs-heading">
    <p class="eyebrow">// Certificates</p>
    <h2 id="certs-heading" class="font-display mt-1 text-2xl font-bold text-ink">Your certificates</h2>
    <p v-if="error" role="alert" class="msg-error mt-2">{{ error }}</p>
    <ul class="card mt-4 divide-y divide-rule">
      <li v-for="item in items" :key="item.code" class="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-4">
        <div class="min-w-0 flex-1">
          <RouterLink :to="`/courses/${item.course_id}`" class="block truncate font-medium text-ink hover:text-accent">
            {{ item.course_title }}
          </RouterLink>
          <p class="font-mono text-xs text-muted">{{ date(item.issued_at) }} · {{ item.code }}</p>
        </div>
        <button
          type="button"
          class="btn btn-ghost btn-sm"
          :aria-label="`Download certificate PDF for ${item.course_title}`"
          @click="download(item)"
        >
          <Icon name="download" class="h-3.5 w-3.5" /> PDF
        </button>
        <button
          type="button"
          class="btn btn-ghost btn-sm"
          :aria-label="`Copy link to verify the certificate for ${item.course_title}`"
          @click="copyVerificationLink(item.url)"
        >
          <Icon name="copy" class="h-3.5 w-3.5" /> Link
        </button>
      </li>
    </ul>
  </section>
</template>
