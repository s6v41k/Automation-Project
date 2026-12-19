<script setup>
import { computed, ref } from "vue";
import { formatClock, parseClock } from "../../utils/format";
import { useToastStore } from "../../stores/toast";
import Icon from "../ui/Icon.vue";
import SwapText from "../ui/SwapText.vue";

// One lesson row. With no `lesson` it is the "add a lesson" form. `save` is async;
// a rejection is shown here, next to the fields that caused it.
const props = defineProps({
  save: { type: Function, required: true },
  upload: { type: Function, default: null }, // (file, seconds, onProgress) => Promise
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
const toasts = useToastStore();

// Uploading a video file straight from the browser (existing lessons only).
const picker = ref(null);
const uploading = ref(false);
const progress = ref(0); // 0..1 while sending
const MAX_MB = 1024;

// The browser can read a file's length without sending it anywhere.
function readLength(file) {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(file);
    const probe = document.createElement("video");
    const done = (seconds) => {
      URL.revokeObjectURL(url);
      resolve(seconds);
    };
    probe.preload = "metadata";
    probe.onloadedmetadata = () => done(Number.isFinite(probe.duration) ? Math.max(1, Math.round(probe.duration)) : null);
    probe.onerror = () => done(null);
    probe.src = url;
  });
}

async function chosen(event) {
  const file = event.target.files?.[0];
  event.target.value = ""; // so choosing the same file again still fires
  if (!file) return;
  error.value = "";
  if (file.size > MAX_MB * 1024 * 1024) {
    error.value = `That file is over ${MAX_MB} MB.`;
    return;
  }
  uploading.value = true;
  progress.value = 0;
  try {
    const seconds = await readLength(file);
    await props.upload(file, seconds, (fraction) => (progress.value = fraction));
    toasts.success(seconds ? `Video uploaded (${formatClock(seconds)}).` : "Video uploaded.");
  } catch (err) {
    error.value = err.message ?? "The upload failed.";
  } finally {
    uploading.value = false;
  }
}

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
    <div v-if="upload && !isNew" class="mt-2 sm:ml-8">
      <input :id="`lf-${lesson.id}`" ref="picker" type="file" accept="video/mp4,video/webm,.mp4,.webm" class="sr-only" tabindex="-1" @change="chosen" />
      <div class="flex flex-wrap items-center gap-3">
        <button type="button" class="btn btn-ghost btn-sm" :disabled="busy || uploading" @click="picker.click()">
          <SwapText :text="uploading ? `Uploading ${Math.round(progress * 100)}%` : lesson.video_url ? 'Replace video file' : 'Upload video file'" />
        </button>
        <span class="font-mono text-[11px] text-muted">MP4 or WebM, up to {{ MAX_MB }} MB. The length is filled in for you.</span>
      </div>
      <div v-if="uploading" class="mt-2 h-1.5 overflow-hidden rounded-full bg-paper-deep" role="progressbar" :aria-valuenow="Math.round(progress * 100)" aria-valuemin="0" aria-valuemax="100" aria-label="Upload progress">
        <div class="h-full rounded-full bg-accent transition-[width] duration-200 ease-out" :style="{ width: `${progress * 100}%` }" />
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
