<script setup>
import { computed, ref } from "vue";
import { apiFetch, ApiError } from "../../api/client";
import { useAuthStore } from "../../stores/auth";
import { useShake } from "../../composables/motion";
import SwapText from "../ui/SwapText.vue";
import SuccessCheck from "../ui/SuccessCheck.vue";

// A message to the team. Used on the Help page and, pre-filled, when the
// assistant hands a question over (source="assistant").
const props = defineProps({
  source: { type: String, default: "form" },
  initialSubject: { type: String, default: "" },
  initialMessage: { type: String, default: "" },
  idPrefix: { type: String, default: "contact" },
});

const auth = useAuthStore();
const email = ref(auth.user?.email || "");
const subject = ref(props.initialSubject);
const message = ref(props.initialMessage);
const submitting = ref(false);
const error = ref("");
const ticketId = ref(null);
const { el: formEl, shake } = useShake();

const remaining = computed(() => 4000 - message.value.length);

async function onSubmit() {
  error.value = "";
  submitting.value = true;
  try {
    const ticket = await apiFetch("/support/tickets", {
      method: "POST",
      token: auth.token || undefined,
      body: { email: email.value, subject: subject.value, message: message.value, source: props.source },
    });
    ticketId.value = ticket.id;
  } catch (err) {
    error.value =
      err instanceof ApiError && err.status === 429
        ? "You've sent a few messages already. Please try again in a while."
        : err instanceof ApiError
          ? err.message
          : "Could not send your message. Please try again.";
    shake();
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <div v-if="ticketId" role="status" class="flex items-start gap-4">
    <SuccessCheck size="h-12 w-12 shrink-0" />
    <div>
      <p class="font-display text-lg font-bold text-ink">Message sent</p>
      <p class="mt-1 text-sm text-ink-soft">
        Your ticket number is <span class="font-mono text-ink">#{{ ticketId }}</span>. We emailed a confirmation to
        <span class="font-medium text-ink">{{ email }}</span> and will reply there.
      </p>
    </div>
  </div>

  <form v-else ref="formEl" class="space-y-4" @submit.prevent="onSubmit">
    <div>
      <label :for="`${idPrefix}-email`" class="label">Your email</label>
      <input
        :id="`${idPrefix}-email`"
        v-model="email"
        type="email"
        required
        autocomplete="email"
        class="input mt-1"
      />
      <p class="hint">We reply to this address.</p>
    </div>
    <div>
      <label :for="`${idPrefix}-subject`" class="label">Subject</label>
      <input
        :id="`${idPrefix}-subject`"
        v-model="subject"
        type="text"
        required
        minlength="3"
        maxlength="150"
        class="input mt-1"
      />
    </div>
    <div>
      <label :for="`${idPrefix}-message`" class="label">Message</label>
      <textarea
        :id="`${idPrefix}-message`"
        v-model="message"
        required
        minlength="10"
        maxlength="4000"
        rows="5"
        class="input mt-1 resize-y"
      />
      <p class="hint">
        Please don't include your password or a login code.
        <span v-if="remaining < 500" class="font-mono">{{ remaining }} left</span>
      </p>
    </div>
    <p v-if="error" role="alert" class="msg-error">{{ error }}</p>
    <button type="submit" :disabled="submitting" class="btn btn-primary">
      <SwapText :text="submitting ? 'Sending…' : 'Send message'" />
    </button>
  </form>
</template>
