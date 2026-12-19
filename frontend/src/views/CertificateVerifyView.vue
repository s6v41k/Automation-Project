<script setup>
import { onMounted, ref } from "vue";
import { RouterLink } from "vue-router";
import { apiFetch, ApiError } from "../api/client";
import Icon from "../components/ui/Icon.vue";
import SuccessCheck from "../components/ui/SuccessCheck.vue";
import { t } from "../i18n";

// Public: what someone sees when they open a certificate's verification link or QR code.
const props = defineProps({ code: { type: String, required: true } });

const result = ref(null);
const loading = ref(true);
const notFound = ref(false);
const error = ref("");

onMounted(async () => {
  try {
    result.value = await apiFetch(`/certificates/${encodeURIComponent(props.code)}`);
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) notFound.value = true;
    else error.value = err instanceof ApiError ? err.message : t("cv.failed");
  } finally {
    loading.value = false;
  }
});

const date = (iso) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
</script>

<template>
  <div class="mx-auto max-w-xl px-6 py-16">
    <p class="eyebrow">{{ $t("cv.eyebrow") }}</p>
    <h1 class="font-display mt-2 text-3xl font-bold tracking-tight text-ink">{{ $t("cv.title") }}</h1>

    <div v-if="loading" class="mt-8" aria-busy="true">
      <p class="sr-only" role="status">{{ $t('cv.checking') }}</p>
      <div class="skeleton h-40 w-full" />
    </div>

    <div v-else-if="result" class="card ticks mt-8 p-6" role="status">
      <div class="flex items-center gap-3">
        <SuccessCheck size="h-10 w-10" />
        <p class="font-display text-lg font-bold text-success">{{ $t('cv.genuine') }}</p>
      </div>
      <dl class="mt-5 space-y-3 text-sm">
        <div>
          <dt class="font-mono text-[11px] uppercase tracking-[0.16em] text-muted">{{ $t('cv.awarded') }}</dt>
          <dd class="font-display mt-0.5 text-2xl font-bold text-ink">{{ result.name }}</dd>
        </div>
        <div>
          <dt class="font-mono text-[11px] uppercase tracking-[0.16em] text-muted">{{ $t('cv.for') }}</dt>
          <dd class="mt-0.5 text-lg text-ink">{{ result.course_title }}</dd>
        </div>
        <div>
          <dt class="font-mono text-[11px] uppercase tracking-[0.16em] text-muted">{{ $t('cv.issued') }}</dt>
          <dd class="mt-0.5 text-ink">{{ date(result.issued_at) }}</dd>
        </div>
        <div>
          <dt class="font-mono text-[11px] uppercase tracking-[0.16em] text-muted">{{ $t('cv.code') }}</dt>
          <dd class="mt-0.5 font-mono text-ink">{{ props.code.toUpperCase() }}</dd>
        </div>
      </dl>
    </div>

    <div v-else-if="notFound" class="notice notice-bad mt-8" role="alert">
      <p class="font-medium">{{ $t("cv.notFound") }}</p>
      <p class="mt-1 text-sm">{{ $t("cv.notFoundHint") }}</p>
    </div>
    <p v-else role="alert" class="notice notice-bad mt-8">{{ error }}</p>

    <RouterLink to="/" class="link mt-8 inline-flex items-center gap-1.5 text-sm no-underline">
      <Icon name="arrow-left" class="h-4 w-4" />
      {{ $t('cv.link') }}
    </RouterLink>
  </div>
</template>
