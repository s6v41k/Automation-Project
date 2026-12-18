<script setup>
import { computed, ref } from "vue";
import { formatClock, parseClock } from "../../utils/format";
import Icon from "../ui/Icon.vue";

// One lesson row. With no `lesson` it is the "add a lesson" form. `save` is async;
// a rejection is shown here, next to the fields that caused it.
const props = defineProps({
  save: { type: Function, required: true },
  lesson: { type: Object, default: null },
  first: { type: Boolean, default: false },
  last: { type: Boolean, default: false },
  busy: { type: Boolean, default: false },
});
const emit = defineEmits(["move", "remove"]);

const title = ref(props.lesson?.title ?? "");
const length = ref(props.lesson ? formatClock(props.lesson.duration_seconds) : "");
const videoUrl = ref(props.lesson?.video_url ?? "");
const summary = ref(props.lesson?.summary ?? "");
const error = ref("");
const confirming = ref(false);

const isNew = computed(() => !props.lesson);
const dirty = computed(
  () =>
    isNew.value ||
    title.value !== props.lesson.title ||
    length.value !== formatClock(props.lesson.duration_seconds) ||
    (videoUrl.value || "") !== (props.lesson.video_url ?? "") ||
    (summary.value || "") !== (props.lesson.summary ?? ""),
);

async function submit() {
  error.value = "";
  const seconds = parseClock(length.value);
  if (seconds === null) {
    error.value = "Length looks like 6:28 (minutes:seconds).";
    return;
  }
  try {
    await props.save({
      title: title.value,
      duration_seconds: seconds,
      video_url: videoUrl.value,
      summary: summary.value,
    });
    if (isNew.value) {
      title.value = length.value = videoUrl.value = summary.value = "";
    }
  } catch (err) {
    error.value = err.message ?? "That didn't work.";
  }
}

function remove() {
  if (!confirming.value) {
    confirming.value = true;
    setTimeout(() => (confirming.value = false), 4000);
    return;
  }
  emit("remove");
}
</script>

<template>
  <form class="rounded-md border border-rule bg-panel px-3 py-3" @submit.prevent="submit">
    <div class="grid gap-3 sm:grid-cols-[2rem_1fr_6rem]">
      <p class="font-mono text-xs text-muted sm:pt-2.5">{{ isNew ? "+" : lesson.position }}</p>
      <div>
        <label class="sr-only" :for="`lt-${lesson?.id ?? 'new'}`">Lesson title</label>
        <input
          :id="`lt-${lesson?.id ?? 'new'}`"
          v-model="title"
          class="input"
          maxlength="255"
          required
          :placeholder="isNew ? 'New lesson title' : ''"
        />
      </div>
      <div>
        <label class="sr-only" :for="`ll-${lesson?.id ?? 'new'}`">Length (minutes:seconds)</label>
        <input
          :id="`ll-${lesson?.id ?? 'new'}`"
          v-model="length"
          class="input font-mono"
          inputmode="numeric"
          required
          placeholder="m:ss"
        />
      </div>
    </div>
    <div class="mt-2 grid gap-3 sm:ml-8">
      <div>
        <label class="sr-only" :for="`lv-${lesson?.id ?? 'new'}`">Video URL</label>
        <input
          :id="`lv-${lesson?.id ?? 'new'}`"
          v-model="videoUrl"
          class="input font-mono"
          maxlength="500"
          placeholder="Video URL: https://… or /path (empty = not uploaded yet)"
        />
      </div>
      <div>
        <label class="sr-only" :for="`ls-${lesson?.id ?? 'new'}`">Summary</label>
        <input
          :id="`ls-${lesson?.id ?? 'new'}`"
          v-model="summary"
          class="input"
          maxlength="2000"
          placeholder="One-line summary (optional)"
        />
      </div>
    </div>
    <p v-if="error" role="alert" class="msg-error mt-2 sm:ml-8">{{ error }}</p>
    <div class="mt-3 flex flex-wrap items-center gap-2 sm:ml-8">
      <button type="submit" class="btn btn-primary btn-sm" :disabled="busy || !dirty">
        {{ isNew ? "Add lesson" : "Save" }}
      </button>
      <template v-if="!isNew">
        <button
          type="button"
          class="btn btn-ghost btn-sm"
          :disabled="busy || first"
          :aria-label="`Move lesson ${lesson.position} up`"
          @click="emit('move', 'up')"
        >
          <Icon name="arrow-left" class="h-3.5 w-3.5 rotate-90" />
        </button>
        <button
          type="button"
          class="btn btn-ghost btn-sm"
          :disabled="busy || last"
          :aria-label="`Move lesson ${lesson.position} down`"
          @click="emit('move', 'down')"
        >
          <Icon name="arrow-left" class="h-3.5 w-3.5 -rotate-90" />
        </button>
        <button type="button" class="btn btn-danger btn-sm ml-auto" :disabled="busy" @click="remove">
          {{ confirming ? "Click again to delete" : "Delete" }}
        </button>
      </template>
    </div>
  </form>
</template>
