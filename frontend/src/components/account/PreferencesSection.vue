<script setup>
import { ref } from "vue";
import { useAuthStore } from "../../stores/auth";
import { ApiError } from "../../api/client";

const auth = useAuthStore();
const saving = ref(false);
const saved = ref(false);
const error = ref(null);

async function toggle(event) {
  const enabled = event.target.checked;
  error.value = null;
  saved.value = false;
  saving.value = true;
  try {
    await auth.setReminderEmails(enabled);
    saved.value = true;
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
  <section aria-labelledby="prefs-heading" class="mt-10">
    <h2 id="prefs-heading" class="text-lg font-semibold text-slate-900">Email preferences</h2>

    <div class="mt-4 rounded-2xl border border-slate-200 bg-white p-6">
      <div class="flex items-start gap-3">
        <input
          id="pref-reminders"
          type="checkbox"
          :checked="auth.user.email_reminders"
          :disabled="saving"
          class="mt-0.5 h-4 w-4 shrink-0 rounded border-slate-500 accent-violet-600"
          @change="toggle"
        />
        <label for="pref-reminders" class="text-sm text-slate-700">
          <span class="font-medium text-slate-900">Renewal reminders</span><br />
          An email a few days before your plan ends. Emails you need — login codes, invoices and security
          notices — are always sent.
        </label>
      </div>
      <p v-if="saved" role="status" class="mt-3 text-sm text-emerald-700">Saved.</p>
      <p v-if="error" role="alert" class="mt-3 text-sm text-red-700">{{ error }}</p>
    </div>
  </section>
</template>
