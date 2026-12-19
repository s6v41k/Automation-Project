<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import { RouterLink, useRouter } from "vue-router";
import { apiFetch, apiUrl, ApiError } from "../api/client";
import { useAuthStore } from "../stores/auth";
import { useToastStore } from "../stores/toast";
import { confettiBurst } from "../utils/confetti";
import { formatClock } from "../utils/format";
import CertificatePanel from "../components/CertificatePanel.vue";
import Icon from "../components/ui/Icon.vue";
import { t } from "../i18n";

const props = defineProps({
  id: { type: [String, Number], required: true },
  lessonId: { type: [String, Number], default: null },
});

const SAVE_EVERY_MS = 10_000;
const AUTO_COMPLETE_AT = 0.9; // watched this much of the video = lesson done

const auth = useAuthStore();
const toast = useToastStore();
const router = useRouter();

const outline = ref([]);
const progress = ref({}); // lessonId -> { completed, position_seconds }
const lesson = ref(null);
const courseTitle = ref("");
const loading = ref(true);
const error = ref(null);
const noAccess = ref(false);
const resumedAt = ref(null);
const videoEl = ref(null);
const completeBtn = ref(null);

let lastSaveAt = 0;
let lastSent = { id: null, position: -1 };
let loadToken = 0;

const token = () => auth.token;
const currentId = computed(() => (lesson.value ? lesson.value.id : null));
const isDone = (lessonId) => Boolean(progress.value[lessonId]?.completed);
const doneCount = computed(() => outline.value.filter((l) => isDone(l.id)).length);
const percent = computed(() => (outline.value.length ? Math.round((doneCount.value / outline.value.length) * 100) : 0));
const index = computed(() => outline.value.findIndex((l) => l.id === currentId.value));
const nextLesson = computed(() => (index.value >= 0 ? outline.value[index.value + 1] : null));
const courseDone = computed(() => outline.value.length > 0 && doneCount.value === outline.value.length);
const prevLesson = computed(() => (index.value > 0 ? outline.value[index.value - 1] : null));

const lessonRoute = (l) => ({ name: "learn", params: { id: props.id, lessonId: l.id } });

// ── saving where the customer is ────────────────────────────────────────────

function put(lessonId, body) {
  return apiFetch(`/lessons/${lessonId}/progress`, { method: "PUT", token: token(), body }).catch(() => {});
}

// Saves the position of whatever lesson is on screen. Called while playing
// (throttled), on pause/end, and before leaving the lesson.
function flush(extra = {}) {
  if (!lesson.value) return;
  const entry = (progress.value[lesson.value.id] ||= { completed: false, position_seconds: 0 });
  lastSaveAt = Date.now();
  // a lesson without a video has no playhead: keep the position we already had
  const position = videoEl.value ? Math.floor(videoEl.value.currentTime || 0) : entry.position_seconds;
  entry.position_seconds = position;
  // pause + ended + the throttle can all fire for the same spot: send it once
  const same = lastSent.id === lesson.value.id && lastSent.position === position;
  if (same && !Object.keys(extra).length) return;
  lastSent = { id: lesson.value.id, position };
  put(lesson.value.id, { position_seconds: position, ...extra });
}

async function setCompleted(done, { auto = false } = {}) {
  if (!lesson.value || isDone(lesson.value.id) === done) return;
  const entry = (progress.value[lesson.value.id] ||= { completed: false, position_seconds: 0 });
  entry.completed = done;
  flush({ completed: done });
  if (!done) return;
  if (outline.value.length && doneCount.value === outline.value.length) {
    toast.success(t("learn.done"));
    await nextTick();
    confettiBurst(completeBtn.value || { x: window.innerWidth / 2, y: window.innerHeight / 3 });
  } else if (!auto) {
    toast.success(t("learn.lessonDone"));
  }
}

function onTimeUpdate() {
  const video = videoEl.value;
  if (!video || !video.duration) return;
  if (Date.now() - lastSaveAt > SAVE_EVERY_MS) flush();
  if (video.currentTime / video.duration >= AUTO_COMPLETE_AT) setCompleted(true, { auto: true });
}

function onLoadedMetadata() {
  const video = videoEl.value;
  const at = lesson.value?.position_seconds || 0;
  // Pick up where they stopped, unless they had basically finished it.
  if (video && at > 5 && at < video.duration - 5) {
    video.currentTime = at;
    resumedAt.value = at;
  }
}

function onEnded() {
  flush();
  setCompleted(true, { auto: true });
}

// ── loading ─────────────────────────────────────────────────────────────────

async function load() {
  const mine = ++loadToken;
  error.value = null;
  noAccess.value = false;
  resumedAt.value = null;
  try {
    if (!outline.value.length || outline.value[0].courseId !== String(props.id)) {
      const [list, done, course] = await Promise.all([
        apiFetch(`/courses/${props.id}/lessons`),
        apiFetch(`/me/courses/${props.id}/progress`, { token: token() }),
        apiFetch(`/courses/${props.id}`),
      ]);
      if (mine !== loadToken) return;
      outline.value = list.map((l) => ({ ...l, courseId: String(props.id) }));
      progress.value = Object.fromEntries(
        done.map((p) => [p.lesson_id, { completed: p.completed, position_seconds: p.position_seconds }]),
      );
      courseTitle.value = course.title;
    }
    if (!outline.value.length) {
      error.value = t("learn.noLessons");
      return;
    }
    if (!props.lessonId) {
      // first lesson they haven't finished, or the first one
      const target = outline.value.find((l) => !isDone(l.id)) || outline.value[0];
      router.replace(lessonRoute(target));
      return;
    }
    const detail = await apiFetch(`/courses/${props.id}/lessons/${props.lessonId}`, { token: token() });
    if (mine !== loadToken) return;
    lesson.value = detail;
    document.title = `${detail.title} · LoopCasts`;
    lastSaveAt = Date.now();
  } catch (err) {
    if (err instanceof ApiError && err.status === 403) noAccess.value = true;
    else error.value = err instanceof ApiError ? err.message : t("learn.loadFailed");
  } finally {
    if (mine === loadToken) loading.value = false;
  }
}

watch(
  () => [props.id, props.lessonId],
  () => {
    flush(); // the lesson we're leaving
    lesson.value = null;
    loading.value = true;
    load();
  },
  { immediate: true },
);

onBeforeUnmount(() => {
  loadToken++;
  flush();
});
</script>

<template>
  <div class="mx-auto max-w-6xl px-6 py-10">
    <RouterLink :to="`/courses/${props.id}`" class="link inline-flex items-center gap-1.5 text-sm no-underline">
      <Icon name="arrow-left" class="h-4 w-4" />
      {{ courseTitle || $t("learn.backToCourse") }}
    </RouterLink>

    <p v-if="noAccess" class="card ticks mt-8 max-w-xl p-6 text-ink-soft" role="alert">
      <span class="font-display block text-xl font-bold text-ink">{{ $t('learn.needPlan') }}</span>
      <span class="mt-2 block text-sm">
        {{ $t("learn.needPlanText") }}
      </span>
      <RouterLink to="/account#plans" class="btn btn-primary mt-4">
        {{ $t('catalog.choosePlan') }}
        <Icon name="arrow-right" class="h-4 w-4" />
      </RouterLink>
    </p>
    <p v-else-if="error" role="alert" class="notice notice-bad mt-8">{{ error }}</p>

    <div v-else class="mt-6 grid gap-8 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <!-- player and lesson text -->
      <section :aria-label="$t('learn.lesson')">
        <template v-if="loading || !lesson">
          <p class="sr-only" role="status">{{ $t('course.loading') }}</p>
          <div class="skeleton aspect-video w-full" />
          <div class="skeleton mt-6 h-8 w-2/3" />
          <div class="skeleton mt-4 h-16 w-full" />
        </template>

        <template v-else>
          <div class="card ticks overflow-hidden bg-paper-deep p-0">
            <video
              v-if="lesson.video_url"
              ref="videoEl"
              :key="lesson.id"
              :src="apiUrl(lesson.video_url)"
              class="aspect-video w-full bg-black"
              controls
              preload="metadata"
              playsinline
              @loadedmetadata="onLoadedMetadata"
              @timeupdate="onTimeUpdate"
              @pause="flush()"
              @ended="onEnded"
            />
            <div v-else class="flex aspect-video flex-col items-center justify-center gap-3 p-6 text-center">
              <Icon name="play" class="h-10 w-10 text-muted" />
              <p class="font-display text-lg font-bold text-ink">{{ $t('learn.noVideo') }}</p>
              <p class="max-w-sm text-sm text-muted">
                {{ $t("learn.noVideoText") }}
              </p>
            </div>
          </div>

          <p v-if="resumedAt" class="mt-3 font-mono text-xs text-muted" role="status">
            {{ $t('learn.resumed', { time: formatClock(resumedAt) }) }}
          </p>

          <p class="eyebrow mt-6">{{ $t("learn.lessonOf", { n: lesson.position, total: outline.length }) }}</p>
          <h1 class="font-display mt-1 text-3xl font-bold leading-tight tracking-tight text-ink">
            {{ lesson.title }}
          </h1>
          <p v-if="lesson.summary" class="mt-3 max-w-2xl text-ink-soft">{{ lesson.summary }}</p>

          <div class="mt-6 flex flex-wrap items-center gap-3">
            <button
              ref="completeBtn"
              type="button"
              class="btn"
              :class="isDone(lesson.id) ? 'btn-ghost !border-success !text-success' : 'btn-primary'"
              :aria-pressed="isDone(lesson.id)"
              @click="setCompleted(!isDone(lesson.id))"
            >
              <Icon v-if="isDone(lesson.id)" name="check" class="h-4 w-4" />
              {{ isDone(lesson.id) ? $t("learn.completed") : $t("learn.markDone") }}
            </button>
            <RouterLink v-if="prevLesson" :to="lessonRoute(prevLesson)" class="btn btn-ghost">
              <Icon name="arrow-left" class="h-4 w-4" /> {{ $t("learn.prev") }}
            </RouterLink>
            <RouterLink v-if="nextLesson" :to="lessonRoute(nextLesson)" class="btn btn-ghost">
              {{ $t("learn.next") }} <Icon name="arrow-right" class="h-4 w-4" />
            </RouterLink>
            <RouterLink v-else :to="`/courses/${props.id}`" class="btn btn-ghost">{{ $t('learn.backToCourse') }}</RouterLink>
          </div>

          <CertificatePanel v-if="courseDone" :course-id="Number(props.id)" class="mt-8" />
        </template>
      </section>

      <!-- course outline with progress -->
      <aside :aria-label="$t('learn.outline')" class="lg:sticky lg:top-24 lg:self-start">
        <div class="card ticks p-5">
          <div class="flex items-baseline justify-between">
            <h2 class="font-display text-lg font-bold text-ink">{{ $t("course.lessons") }}</h2>
            <p class="font-mono text-xs text-muted">{{ doneCount }} / {{ outline.length }} · {{ percent }}%</p>
          </div>
          <div
            class="mt-3 h-1.5 overflow-hidden rounded-full bg-rule"
            role="progressbar"
            :aria-label="$t('learn.progress')"
            :aria-valuenow="percent"
            aria-valuemin="0"
            aria-valuemax="100"
          >
            <div class="h-full rounded-full bg-accent transition-[width] duration-500" :style="{ width: percent + '%' }" />
          </div>

          <ol class="-mx-2 mt-4 max-h-[60vh] space-y-0.5 overflow-y-auto pr-1">
            <li v-for="l in outline" :key="l.id">
              <RouterLink
                :to="lessonRoute(l)"
                class="flex items-start gap-3 rounded-md px-2 py-2 text-sm transition-colors hover:bg-panel-2"
                :class="l.id === currentId ? 'bg-panel-2 text-ink' : 'text-ink-soft'"
                :aria-current="l.id === currentId ? 'step' : undefined"
              >
                <span
                  class="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full border font-mono text-[10px]"
                  :class="isDone(l.id) ? 'border-success bg-success text-on-accent' : 'border-rule-strong text-muted'"
                >
                  <Icon v-if="isDone(l.id)" name="check" class="h-3 w-3" />
                  <template v-else>{{ l.position }}</template>
                  <span v-if="isDone(l.id)" class="sr-only">{{ $t('learn.completed') }}</span>
                </span>
                <span class="min-w-0 flex-1 leading-snug">{{ l.title }}</span>
                <span class="shrink-0 font-mono text-xs text-muted">{{ formatClock(l.duration_seconds) }}</span>
              </RouterLink>
            </li>
          </ol>
        </div>
      </aside>
    </div>
  </div>
</template>
