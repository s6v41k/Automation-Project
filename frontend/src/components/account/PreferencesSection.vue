<script setup>
import { ref } from "vue";
import { useAuthStore } from "../../stores/auth";
import { useToastStore } from "../../stores/toast";
import { ApiError } from "../../api/client";
import AppCheckbox from "../ui/AppCheckbox.vue";
import { t } from "../../i18n";

const auth = useAuthStore();
const toasts = useToastStore();
const saving = ref(false);
const error = ref(null);

async function toggle(event, field) {
  const enabled = event.target.checked;
  error.value = null;
  saving.value = true;
  try {
    await auth.setPreferences({ [field]: enabled });
    toasts.success(t(`prefs.${{ email_reminders: "rem", email_new_courses: "new", email_course_nudges: "nudge" }[field]}${enabled ? "On" : "Off"}`));
  } catch (err) {
    // Put the box back: what's shown must match what's actually saved.
    event.target.checked = !enabled;
    error.value = err instanceof ApiError ? err.message : t("prefs.failed");
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <section id="preferences" aria-labelledby="prefs-heading" class="mt-14 scroll-mt-24">
    <p class="eyebrow">{{ $t("prefs.eyebrow") }}</p>
    <h2 id="prefs-heading" class="font-display mt-2 text-2xl font-bold tracking-tight text-ink">{{ $t("prefs.title") }}</h2>

    <div class="card mt-5 p-6">
      <AppCheckbox
        id="pref-reminders"
        :model-value="auth.user.email_reminders"
        :disabled="saving"
        @change="toggle($event, 'email_reminders')"
      >
        <span class="font-medium text-ink">{{ $t("prefs.remTitle") }}</span><br />
        {{ $t("prefs.remText") }}
      </AppCheckbox>
      <AppCheckbox
        id="pref-nudges"
        class="mt-5"
        :model-value="auth.user.email_course_nudges"
        :disabled="saving"
        @change="toggle($event, 'email_course_nudges')"
      >
        <span class="font-medium text-ink">{{ $t("prefs.nudgeTitle") }}</span><br />
        {{ $t("prefs.nudgeText") }}
      </AppCheckbox>
      <AppCheckbox
        id="pref-new-courses"
        class="mt-5"
        :model-value="auth.user.email_new_courses"
        :disabled="saving"
        @change="toggle($event, 'email_new_courses')"
      >
        <span class="font-medium text-ink">{{ $t("prefs.newTitle") }}</span><br />
        {{ $t("prefs.newText") }}
      </AppCheckbox>
      <p v-if="error" role="alert" class="msg-error mt-3">{{ error }}</p>
    </div>
  </section>
</template>
