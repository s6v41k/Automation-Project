<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { apiFetch, ApiError } from "../../api/client";
import { useChatStore } from "../../stores/chat";
import Icon from "../ui/Icon.vue";
import ContactForm from "./ContactForm.vue";

// The help assistant: a floating button and a small panel. It only knows the FAQ
// (answers come from an n8n workflow + Gemini, see routers/support.py) and hands
// anything else to a person through the contact form, pre-filled.
const STARTERS = ["How much do the plans cost?", "Do plans renew automatically?", "How do I pay?"];
const GREETING = "Hi! I'm an AI assistant. I can answer questions about plans, payment, refunds and your account.";

const chat = useChatStore();
const route = useRoute();

const messages = ref([]); // { role: 'user' | 'assistant', content, escalate? }
const input = ref("");
const sending = ref(false);
const error = ref("");
const contactFor = ref(null); // index of the assistant message that opened the form
const panel = ref(null);
const inputEl = ref(null);
const log = ref(null);
const opener = ref(null);

function scrollDown() {
  nextTick(() => {
    if (log.value) log.value.scrollTop = log.value.scrollHeight;
  });
}

async function send(text) {
  const question = (text ?? input.value).trim();
  if (!question || sending.value) return;
  error.value = "";
  input.value = "";
  const history = messages.value.slice(-8).map((m) => ({ role: m.role, content: m.content.slice(0, 1200) }));
  messages.value.push({ role: "user", content: question });
  sending.value = true;
  scrollDown();
  try {
    const reply = await apiFetch("/assistant/message", { method: "POST", body: { message: question, history } });
    messages.value.push({ role: "assistant", content: reply.answer, escalate: reply.escalate });
  } catch (err) {
    error.value =
      err instanceof ApiError && err.status === 429
        ? "You're sending messages quickly. Please wait a few minutes."
        : "Something went wrong. Please try again.";
  } finally {
    sending.value = false;
    scrollDown();
    nextTick(() => inputEl.value?.focus());
  }
}

function openContact(index) {
  contactFor.value = index;
  scrollDown();
}

function contactMessage(index) {
  const question = [...messages.value.slice(0, index)].reverse().find((m) => m.role === "user");
  return question ? `My question to the assistant:\n${question.content}\n\n` : "";
}

function close() {
  chat.close();
  nextTick(() => opener.value?.focus());
}

watch(
  () => chat.open,
  async (open) => {
    if (!open) return;
    await nextTick();
    inputEl.value?.focus();
    if (chat.seed) {
      const q = chat.seed;
      chat.seed = null;
      send(q);
    }
  },
);

// On the window, not the panel: after the contact form is sent its button
// disappears and focus falls back to <body>, where Escape would go unheard.
function onKeydown(e) {
  if (e.key === "Escape" && chat.open) close();
}
onMounted(() => window.addEventListener("keydown", onKeydown));
onBeforeUnmount(() => window.removeEventListener("keydown", onKeydown));
</script>

<template>
  <div v-if="route.name !== 'admin'" class="fixed bottom-4 right-4 z-30 flex flex-col items-end gap-3">
    <Transition name="chat-panel">
      <section
        v-if="chat.open"
        id="help-assistant"
        ref="panel"
        role="dialog"
        aria-label="Help assistant"
        class="card flex h-[min(34rem,calc(100vh-7rem))] w-[min(23rem,calc(100vw-2rem))] flex-col overflow-hidden bg-panel shadow-2xl shadow-black/60"
      >
        <header class="flex items-start justify-between gap-3 border-b border-rule px-4 py-3">
          <div>
            <p class="font-display font-bold text-ink">Help assistant</p>
            <p class="mt-0.5 text-xs leading-snug text-muted">
              AI: it can be wrong and only knows our FAQ. Your messages are processed by Google Gemini. Never share
              passwords or codes.
              <RouterLink to="/privacy" class="link">Privacy</RouterLink>
            </p>
          </div>
          <button type="button" class="btn btn-ghost btn-sm shrink-0" aria-label="Close assistant" @click="close">
            <Icon name="x" class="h-4 w-4" />
          </button>
        </header>

        <div ref="log" class="flex-1 space-y-3 overflow-y-auto px-4 py-4" role="log" aria-live="polite">
          <p class="max-w-[85%] rounded-lg rounded-tl-sm bg-panel-2 px-3 py-2 text-sm text-ink-soft">{{ GREETING }}</p>

          <div v-if="!messages.length" class="flex flex-wrap gap-2">
            <button
              v-for="q in STARTERS"
              :key="q"
              type="button"
              class="rounded-full border border-rule-strong px-3 py-1 text-xs text-ink-soft transition-colors hover:border-accent hover:text-accent"
              @click="send(q)"
            >
              {{ q }}
            </button>
          </div>

          <template v-for="(m, i) in messages" :key="i">
            <p
              v-if="m.role === 'user'"
              class="chat-in ml-auto max-w-[85%] whitespace-pre-wrap rounded-lg rounded-tr-sm bg-accent px-3 py-2 text-sm font-medium text-on-accent"
            >
              {{ m.content }}
            </p>
            <div v-else class="chat-in max-w-[90%]">
              <p class="whitespace-pre-wrap rounded-lg rounded-tl-sm bg-panel-2 px-3 py-2 text-sm text-ink">
                {{ m.content }}
              </p>
              <button
                v-if="m.escalate && contactFor !== i"
                type="button"
                class="btn btn-ghost btn-sm mt-2"
                @click="openContact(i)"
              >
                Message our team
              </button>
              <div v-if="contactFor === i" class="mt-3 rounded-lg border border-rule-strong bg-paper-deep p-3">
                <ContactForm
                  source="assistant"
                  id-prefix="chat-contact"
                  initial-subject="Question from the help assistant"
                  :initial-message="contactMessage(i)"
                />
              </div>
            </div>
          </template>

          <p v-if="sending" class="flex w-14 items-center justify-center gap-1 rounded-lg bg-panel-2 px-3 py-3" role="status">
            <span class="sr-only">The assistant is typing</span>
            <span class="typing-dot" /><span class="typing-dot" style="--d: 0.15s" /><span class="typing-dot" style="--d: 0.3s" />
          </p>
          <p v-if="error" role="alert" class="msg-error text-sm">{{ error }}</p>
        </div>

        <form class="flex items-center gap-2 border-t border-rule p-3" @submit.prevent="send()">
          <label for="chat-input" class="sr-only">Your question</label>
          <input
            id="chat-input"
            ref="inputEl"
            v-model="input"
            type="text"
            maxlength="500"
            autocomplete="off"
            placeholder="Ask a question…"
            class="input"
          />
          <button type="submit" class="btn btn-primary shrink-0 !px-3" :disabled="sending || !input.trim()" aria-label="Send">
            <Icon name="send" class="h-4 w-4" />
          </button>
        </form>
      </section>
    </Transition>

    <button
      ref="opener"
      type="button"
      class="grid h-14 w-14 place-items-center rounded-full bg-accent text-on-accent shadow-lg shadow-accent/25 transition-transform duration-200 hover:scale-105 active:scale-95"
      :aria-expanded="chat.open"
      aria-controls="help-assistant"
      :aria-label="chat.open ? 'Close help assistant' : 'Open help assistant'"
      @click="chat.open ? close() : chat.openChat()"
    >
      <Transition name="swap" mode="out-in">
        <Icon v-if="chat.open" key="x" name="x" class="h-6 w-6" />
        <Icon v-else key="chat" name="chat" class="h-6 w-6" />
      </Transition>
    </button>
  </div>
</template>

<style scoped>
.chat-panel-enter-active,
.chat-panel-leave-active {
  transition: opacity 0.22s ease, transform 0.28s cubic-bezier(0.2, 0.8, 0.2, 1);
  transform-origin: bottom right;
}
.chat-panel-enter-from,
.chat-panel-leave-to {
  opacity: 0;
  transform: scale(0.92) translateY(10px);
}

.chat-in {
  animation: chat-in 0.25s ease both;
}
@keyframes chat-in {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
}

.typing-dot {
  height: 6px;
  width: 6px;
  border-radius: 9999px;
  background: var(--color-muted);
  animation: typing 1s ease-in-out infinite;
  animation-delay: var(--d, 0s);
}
@keyframes typing {
  0%,
  60%,
  100% {
    opacity: 0.35;
    transform: translateY(0);
  }
  30% {
    opacity: 1;
    transform: translateY(-3px);
  }
}
</style>
