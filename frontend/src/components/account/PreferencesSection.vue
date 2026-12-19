<script setup>
import { ref } from "vue";
import { useAuthStore } from "../../stores/auth";
import { useToastStore } from "../../stores/toast";
import { ApiError } from "../../api/client";
import AppCheckbox from "../ui/AppCheckbox.vue";

const auth = useAuthStore();
const toasts = useToastStore();
const saving = ref(false);
const error = ref(null);

async function toggle(event, field, label) {
  const enabled = event.target.checked;
  error.value = null;
  saving.value = true;
  try {
    await auth.setPreferences({ [field]: enabled });
    toasts.success(`${label} ${enabled ? "are on" : "are off"}.`);
  } catch (err) {
    // Put the box back: what's shown must match what's actually saved.
    event.target.checked = !enabled;
    error.value = err instanceof ApiError ? err.message : "Could not save that. Please try again.";
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <section id="preferences" aria-labelledby="prefs-heading" class="mt-14 scroll-mt-24">
    <p class="eyebrow">// 03 Email</p>
    <h2 id="prefs-heading" class="font-display mt-2 text-2xl font-bold tracking-tight text-ink">Email preferences</h2>

    <div class="card mt-5 p-6">
      <AppCheckbox
        id="pref-reminders"
        :model-value="auth.user.email_reminders"
        :disabled="saving"
        @change="toggle($event, 'email_reminders', 'Reminder emails')"
      >
        <span class="font-medium text-ink">Reminder emails</span><br />
        An email a few days before your plan ends, and a nudge if you stop partway through a course (at most one
        every three weeks). Emails you need — login codes, invoices and security notices —
        are always sent.
      </AppCheckbox>
      <AppCheckbox
        id="pref-new-courses"
        class="mt-5"
        :model-value="auth.user.email_new_courses"
        :disabled="saving"
        @change="toggle($event, 'email_new_courses', 'New-course emails')"
      >
        <span class="font-medium text-ink">New-course emails</span><br />
        One email when we publish a new course. Off unless you switch it on, and every one carries a one-click
        unsubscribe link.
      </AppCheckbox>
      <p v-if="error" role="alert" class="msg-error mt-3">{{ error }}</p>
    </div>
  </section>
</template>
