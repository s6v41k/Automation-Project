<script setup>
import { nextTick, onMounted, ref } from "vue";
import { apiFetch, ApiError } from "../api/client";
import { useAuthStore } from "../stores/auth";
import { useToastStore } from "../stores/toast";
import { useShake } from "../composables/motion";
import { copyVerificationLink, downloadCertificate } from "../composables/certificates";
import { confettiBurst } from "../utils/confetti";
import Icon from "./ui/Icon.vue";
import SuccessCheck from "./ui/SuccessCheck.vue";
import SwapText from "./ui/SwapText.vue";

// Shown once every lesson of a course is done: claim the certificate (type the name
// to print on it), then download it or share its verification link.
const props = defineProps({ courseId: { type: Number, required: true } });

const auth = useAuthStore();
const toasts = useToastStore();
const certificate = ref(null);
const loading = ref(true);
const name = ref("");
const submitting = ref(false);
const downloading = ref(false);
const error = ref("");
const badge = ref(null);
const { el: formEl, shake } = useShake();

onMounted(async () => {
  try {
    const mine = await apiFetch("/me/certificates", { token: auth.token });
    certificate.value = mine.find((c) => c.course_id === props.courseId) || null;
  } catch {
    // no certificate shown: the form below still works
  } finally {
    loading.value = false;
  }
});

async function claim() {
  error.value = "";
  submitting.value = true;
  try {
    certificate.value = await apiFetch(`/courses/${props.courseId}/certificate`, {
      method: "POST",
      token: auth.token,
      body: { name: name.value },
    });
    toasts.success("Certificate issued.");
    await nextTick();
    if (badge.value) confettiBurst(badge.value);
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not issue the certificate. Please try again.";
    shake();
  } finally {
    submitting.value = false;
  }
}

async function download() {
  error.value = "";
  downloading.value = true;
  try {
    await downloadCertificate(certificate.value.code);
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "Could not download the certificate.";
  } finally {
    downloading.value = false;
  }
}
</script>

<template>
  <section v-if="!loading" class="card ticks p-6" aria-labelledby="cert-heading">
    <p class="eyebrow">// Certificate</p>

    <div v-if="certificate" class="mt-3 flex items-start gap-4">
      <div ref="badge" class="shrink-0"><SuccessCheck size="h-12 w-12" /></div>
      <div class="min-w-0">
        <h2 id="cert-heading" class="font-display text-xl font-bold text-ink">Your certificate</h2>
        <p class="mt-1 text-sm text-ink-soft">
          Issued to <span class="font-medium text-ink">{{ certificate.name }}</span>
          <span class="font-mono text-xs text-muted"> · {{ certificate.code }}</span>
        </p>
        <div class="mt-4 flex flex-wrap gap-3">
          <button type="button" class="btn btn-primary" :disabled="downloading" @click="download">
            <Icon name="download" class="h-4 w-4" />
            Download PDF
          </button>
          <button type="button" class="btn btn-ghost" @click="copyVerificationLink(certificate.url)">
            <Icon name="copy" class="h-4 w-4" />
            Copy verification link
          </button>
        </div>
        <p v-if="error" role="alert" class="msg-error mt-3">{{ error }}</p>
      </div>
    </div>

    <form v-else ref="formEl" class="mt-3" @submit.prevent="claim">
      <h2 id="cert-heading" class="font-display text-xl font-bold text-ink">You finished the course</h2>
      <p class="mt-1 text-sm text-ink-soft">Claim your certificate of completion.</p>
      <label for="cert-name" class="label mt-4 block">Name on the certificate</label>
      <input
        id="cert-name"
        v-model="name"
        type="text"
        required
        minlength="2"
        maxlength="80"
        autocomplete="name"
        class="input mt-1 max-w-md"
      />
      <p class="hint max-w-md">
        It's printed on the certificate, and shown to anyone you give the verification link or code to.
      </p>
      <p v-if="error" role="alert" class="msg-error mt-3">{{ error }}</p>
      <button type="submit" :disabled="submitting" class="btn btn-primary mt-4">
        <SwapText :text="submitting ? 'Issuing…' : 'Get my certificate'" />
      </button>
    </form>
  </section>
</template>
