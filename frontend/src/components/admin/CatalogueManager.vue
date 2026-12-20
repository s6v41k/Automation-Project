<script setup>
import { ref } from "vue";
import { useOpsStore } from "../../stores/ops";
import { useToastStore } from "../../stores/toast";
import { formatDuration, formatPrice } from "../../utils/format";
import LessonEditor from "./LessonEditor.vue";
import SwapText from "../ui/SwapText.vue";

// Courses and their lessons: the content side of the ops dashboard.
const ops = useOpsStore();
const toasts = useToastStore();

const expandedId = ref(null);
const busy = ref(false);
const error = ref("");

const showNew = ref(false);
const form = ref({ title: "", level: "beginner", price: "" });

const STATUS_BADGE = { live: "badge-ok", draft: "badge-muted", retired: "badge-warn" };

async function run(action, success) {
  error.value = "";
  busy.value = true;
  try {
    await action();
    if (success) toasts.success(success);
  } catch (err) {
    error.value = err.message ?? "That didn't work.";
  } finally {
    busy.value = false;
  }
}

async function toggleLessons(course) {
  if (expandedId.value === course.id) {
    expandedId.value = null;
    return;
  }
  expandedId.value = course.id;
  if (!ops.lessonsByCourse[course.id]) await run(() => ops.fetchLessons(course.id));
}

const setStatus = (course, status, message) =>
  run(() => ops.updateCourse(course.id, { status }), message ?? `“${course.title}” is now ${status}.`);

async function createCourse() {
  await run(async () => {
    const course = await ops.createCourse({
      title: form.value.title,
      level: form.value.level,
      price: Number(form.value.price),
    });
    form.value = { title: "", level: "beginner", price: "" };
    showNew.value = false;
    expandedId.value = course.id;
    await ops.fetchLessons(course.id);
  }, "Course created as a draft. Add lessons, then publish it.");
}

// Awaited by the lesson form so it can show a rejection next to its fields.
const lessonAction = (fn) => async (...args) => {
  busy.value = true;
  try {
    await fn(...args);
  } finally {
    busy.value = false;
  }
};
</script>

<template>
  <section aria-labelledby="catalogue-heading">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <p class="eyebrow">// 04 Catalogue</p>
        <h2 id="catalogue-heading" class="font-display mt-2 text-2xl font-bold text-ink">
          Courses and lessons
          <span class="ml-1 font-mono text-sm font-normal text-muted">({{ ops.courses.length }})</span>
        </h2>
      </div>
      <button type="button" class="btn btn-ghost btn-sm" :aria-expanded="showNew" @click="showNew = !showNew">
        {{ showNew ? "Cancel" : "New course" }}
      </button>
    </div>

    <p v-if="error" role="alert" class="notice notice-bad mt-4">{{ error }}</p>

    <form v-if="showNew" class="card mt-4 grid gap-3 p-4 sm:grid-cols-[1fr_9rem_7rem_auto] sm:items-end" @submit.prevent="createCourse">
      <div>
        <label for="nc-title" class="label">Title</label>
        <input id="nc-title" v-model="form.title" class="input mt-1" required minlength="2" maxlength="255" />
      </div>
      <div>
        <label for="nc-level" class="label">Level</label>
        <select id="nc-level" v-model="form.level" class="input mt-1">
          <option value="beginner">Beginner</option>
          <option value="intermediate">Intermediate</option>
          <option value="advanced">Advanced</option>
        </select>
      </div>
      <div>
        <label for="nc-price" class="label">Price (€)</label>
        <input id="nc-price" v-model="form.price" class="input mt-1 font-mono" type="number" min="0" max="9999.99" step="0.01" required />
      </div>
      <button type="submit" class="btn btn-primary" :disabled="busy"><SwapText :text="busy ? 'Creating…' : 'Create draft'" /></button>
    </form>

    <div tabindex="0" class="table-wrap mt-4">
      <table>
        <thead>
          <tr>
            <th scope="col">Course</th>
            <th scope="col">Status</th>
            <th scope="col">Price</th>
            <th scope="col">Lessons</th>
            <th scope="col">Views <span class="font-normal normal-case text-muted">(7 days · all)</span></th>
            <th scope="col"><span class="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody>
          <template v-for="c in ops.courses" :key="c.id">
            <tr>
              <td>
                <span class="text-ink">{{ c.title }}</span>
                <span class="block font-mono text-xs capitalize text-muted">{{ c.level }}</span>
              </td>
              <td><span class="badge" :class="STATUS_BADGE[c.status]">{{ c.status }}</span></td>
              <td class="whitespace-nowrap font-mono">{{ formatPrice(c.price) }}</td>
              <td class="whitespace-nowrap font-mono text-xs">
                {{ c.lesson_count }} · {{ formatDuration(c.total_duration) }}
              </td>
              <td class="whitespace-nowrap font-mono text-xs">{{ c.views_7d }} · {{ c.views_total }}</td>
              <td class="whitespace-nowrap text-right">
                <button type="button" class="btn btn-ghost btn-sm" :aria-expanded="expandedId === c.id" @click="toggleLessons(c)">
                  {{ expandedId === c.id ? "Hide lessons" : "Lessons" }}
                </button>
                <button
                  v-if="c.status !== 'live'"
                  type="button"
                  class="btn btn-primary btn-sm ml-2"
                  :disabled="busy || c.lesson_count === 0"
                  :aria-label="`Publish ${c.title}`"
                  :aria-describedby="c.lesson_count === 0 ? `nolesson-${c.id}` : undefined"
                  @click="setStatus(c, 'live', `“${c.title}” is published.`)"
                >
                  Publish
                </button>
                <span v-if="c.status !== 'live' && c.lesson_count === 0" :id="`nolesson-${c.id}`" class="mt-1 block font-mono text-xs text-muted">
                  Add a lesson first
                </span>
                <button
                  v-else
                  type="button"
                  class="btn btn-danger btn-sm ml-2"
                  :disabled="busy"
                  :aria-label="`Retire ${c.title}`"
                  @click="setStatus(c, 'retired', `“${c.title}” is retired and hidden from customers.`)"
                >
                  Retire
                </button>
              </td>
            </tr>
            <tr v-if="expandedId === c.id">
              <td colspan="6" class="!bg-paper-deep/50">
                <div v-if="!ops.lessonsByCourse[c.id]" class="skeleton h-10 w-full" />
                <div v-else class="space-y-3">
                  <p v-if="ops.lessonsByCourse[c.id].length === 0" class="text-muted">No lessons yet.</p>
                  <LessonEditor
                    v-for="(lesson, i) in ops.lessonsByCourse[c.id]"
                    :key="`${lesson.id}-${lesson.title}-${lesson.duration_seconds}-${lesson.video_url}-${lesson.summary}`"
                    :lesson="lesson"
                    :first="i === 0"
                    :last="i === ops.lessonsByCourse[c.id].length - 1"
                    :busy="busy"
                    :save="lessonAction((body) => ops.updateLesson(c.id, lesson.id, body))"
                    :upload="(file, seconds, onProgress) => ops.uploadLessonVideo(c.id, lesson.id, file, seconds, onProgress)"
                    @move="(dir) => run(() => ops.moveLesson(c.id, lesson.id, dir))"
                    @remove="run(() => ops.deleteLesson(c.id, lesson.id), 'Lesson deleted.')"
                  />
                  <LessonEditor :busy="busy" :save="lessonAction((body) => ops.addLesson(c.id, body))" />
                  <p class="hint">
                    Deleting a lesson also deletes everyone's progress on it. Customers on a live course see changes immediately.
                  </p>
                </div>
              </td>
            </tr>
          </template>
          <tr v-if="ops.courses.length === 0">
            <td class="py-6 text-center text-muted" colspan="6">No courses yet.</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
