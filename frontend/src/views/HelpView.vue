<script setup>
import { computed, onMounted, ref } from "vue";
import { RouterLink } from "vue-router";
import { apiFetch } from "../api/client";
import { useChatStore } from "../stores/chat";
import ContactForm from "../components/help/ContactForm.vue";
import Icon from "../components/ui/Icon.vue";
import { COMPANY } from "../config/company";

const chat = useChatStore();
const entries = ref([]);
const loading = ref(true);
const failed = ref(false);
const query = ref("");

onMounted(async () => {
  try {
    entries.value = await apiFetch("/faq");
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
});

const groups = computed(() => {
  const q = query.value.trim().toLowerCase();
  const shown = q
    ? entries.value.filter((e) => `${e.question} ${e.answer}`.toLowerCase().includes(q))
    : entries.value;
  const byTopic = new Map();
  for (const e of shown) {
    if (!byTopic.has(e.topic)) byTopic.set(e.topic, []);
    byTopic.get(e.topic).push(e);
  }
  return [...byTopic].map(([topic, items]) => ({ topic, items }));
});
</script>

<template>
  <div class="mx-auto max-w-3xl px-6 py-14">
    <p class="eyebrow rise">// Help</p>
    <h1 class="font-display rise mt-2 text-4xl font-bold tracking-tight text-ink" style="--i: 1">How can we help?</h1>
    <p class="rise mt-3 max-w-xl text-ink-soft" style="--i: 2">
      Answers to the usual questions are below. For anything else, ask the assistant or write to us.
    </p>

    <div class="rise mt-6 flex flex-wrap items-center gap-3" style="--i: 3">
      <div class="relative min-w-[14rem] flex-1">
        <label for="faq-search" class="sr-only">Search the help articles</label>
        <Icon name="search" class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
        <input id="faq-search" v-model="query" type="search" placeholder="Search help…" class="input !pl-9" />
      </div>
      <button type="button" class="btn btn-ghost" @click="chat.openChat()">
        <Icon name="chat" class="h-4 w-4" /> Ask the assistant
      </button>
    </div>

    <div v-if="loading" class="mt-8 space-y-3" aria-busy="true">
      <p class="sr-only" role="status">Loading…</p>
      <div v-for="n in 5" :key="n" class="skeleton h-14 w-full" />
    </div>
    <p v-else-if="failed" role="alert" class="notice notice-bad mt-8">We couldn't load the help articles.</p>

    <template v-else>
      <p v-if="!groups.length" class="mt-8 text-ink-soft" role="status">
        Nothing matches "{{ query }}".
        <button type="button" class="link" @click="chat.openChat(query)">Ask the assistant instead</button>
      </p>

      <section v-for="g in groups" :key="g.topic" class="mt-8" :aria-label="g.topic">
        <h2 class="eyebrow mb-3">// {{ g.topic }}</h2>
        <div class="card divide-y divide-rule">
          <details v-for="e in g.items" :key="e.id" class="faq group">
            <summary
              class="flex cursor-pointer list-none items-center justify-between gap-4 px-5 py-4 text-sm font-medium text-ink transition-colors hover:text-accent"
            >
              {{ e.question }}
              <Icon name="chevron" class="h-4 w-4 shrink-0 text-muted transition-transform duration-200 group-open:rotate-180" />
            </summary>
            <div class="px-5 pb-5 text-sm leading-relaxed text-ink-soft">
              <p>{{ e.answer }}</p>
              <RouterLink v-if="e.link" :to="e.link" class="link mt-2 inline-block">More details</RouterLink>
            </div>
          </details>
        </div>
      </section>
    </template>

    <section id="contact" class="card ticks mt-12 p-6" aria-labelledby="contact-heading">
      <p class="eyebrow">// Contact</p>
      <h2 id="contact-heading" class="font-display mt-1 text-2xl font-bold text-ink">Still need a person?</h2>
      <p class="mb-5 mt-2 text-sm text-ink-soft">
        Write to us and we'll reply by email. You can also reach us at
        <a :href="`mailto:${COMPANY.supportEmail}`" class="link">{{ COMPANY.supportEmail }}</a>.
      </p>
      <ContactForm />
    </section>
  </div>
</template>

<style scoped>
.faq summary::-webkit-details-marker {
  display: none;
}
</style>
