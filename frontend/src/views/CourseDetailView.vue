<script setup>
import { ref, onMounted } from "vue";
import { RouterLink } from "vue-router";
import { apiFetch, ApiError } from "../api/client";
import { formatClock, formatDuration } from "../utils/format";
import { useAuthStore } from "../stores/auth";
import PopNumber from "../components/ui/PopNumber.vue";
import StarRating from "../components/ui/StarRating.vue";
import CourseReviews from "../components/CourseReviews.vue";
import FavoriteButton from "../components/FavoriteButton.vue";
import CourseCard from "../components/CourseCard.vue";
import Icon from "../components/ui/Icon.vue";
import { t } from "../i18n";

const props = defineProps({
  id: { type: [String, Number], required: true },
});

const auth = useAuthStore();
const course = ref(null);
const lessons = ref([]);
const related = ref([]);
const started = ref(false); // has saved progress here: "Continue" instead of "Start"
const loading = ref(true);
const error = ref(null);

// a review was posted, edited or removed: refresh the numbers under the title
async function refreshRating() {
  const fresh = await apiFetch(`/courses/${props.id}`).catch(() => null);
  if (fresh) course.value = { ...course.value, rating_average: fresh.rating_average, rating_count: fresh.rating_count };
}

// One counted view per visit (per browser tab session), however often the page is reopened.
function countView() {
  const key = `loopcasts_viewed_${props.id}`;
  if (sessionStorage.getItem(key)) return false;
  sessionStorage.setItem(key, "1");
  apiFetch(`/courses/${props.id}/view`, { method: "POST" }).catch(() => {});
  return true;
}

onMounted(async () => {
  try {
    const [c, list] = await Promise.all([apiFetch(`/courses/${props.id}`), apiFetch(`/courses/${props.id}/lessons`)]);
    course.value = c;
    apiFetch(`/courses/${props.id}/related`).then((list) => (related.value = list)).catch(() => {});
    // the number we just fetched doesn't include this visit yet
    if (countView()) course.value.view_count += 1;
    lessons.value = list;
    if (auth.isAuthenticated && !auth.user) {
      await auth.fetchMe().catch(() => {});
    }
    if (auth.isAuthenticated) {
      const mine = await apiFetch(`/me/courses/${props.id}/progress`, { token: auth.token }).catch(() => []);
      started.value = mine.length > 0;
    }
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t("course.loadError");
  } finally {
    loading.value = false;
  }
});
</script>

<template>
  <div class="mx-auto max-w-3xl px-6 py-14">
    <RouterLink to="/" class="link inline-flex items-center gap-1.5 text-sm no-underline">
      <Icon name="arrow-left" class="h-4 w-4" />
      {{ $t('course.back') }}
    </RouterLink>

    <div v-if="loading" class="mt-8" aria-busy="true">
      <p class="sr-only" role="status">{{ $t('course.loading') }}</p>
      <div class="skeleton h-5 w-24 rounded-full" />
      <div class="skeleton mt-5 h-10 w-3/4" />
      <div class="skeleton mt-8 h-32 w-full" />
    </div>
    <p v-else-if="error" role="alert" class="notice notice-bad mt-8">{{ error }}</p>

    <div v-else-if="course" class="mt-8">
      <div class="rise flex items-center justify-between gap-3">
        <span class="badge badge-accent">{{ $t(`level.${course.level}`, course.level) }}</span>
        <FavoriteButton :course-id="course.id" :title="course.title" label />
      </div>

      <h1 class="font-display rise mt-4 text-4xl font-bold leading-tight tracking-tight text-ink" style="--i: 1">
        {{ course.title }}
      </h1>
      <a v-if="course.rating_count" href="#reviews" class="rise mt-3 inline-flex items-center gap-2 font-mono text-xs text-ink-soft no-underline hover:text-ink" style="--i: 1">
        <StarRating :model-value="course.rating_average" />
        {{ course.rating_average }} · {{ $t(course.rating_count === 1 ? "course.review" : "course.reviews", { n: course.rating_count }) }}
      </a>

      <!-- a spec sheet -->
      <dl class="card ticks rise mt-9 grid grid-cols-2 divide-x divide-rule sm:grid-cols-4" style="--i: 2">
        <div class="p-5">
          <dt class="font-mono text-[11px] uppercase tracking-[0.16em] text-muted">{{ $t('course.specVideos') }}</dt>
          <dd class="font-display mt-1 text-3xl font-bold text-ink">
            <PopNumber v-if="course.num_videos != null" :value="course.num_videos" />
            <template v-else>—</template>
          </dd>
        </div>
        <div class="p-5">
          <dt class="font-mono text-[11px] uppercase tracking-[0.16em] text-muted">{{ $t('course.specDuration') }}</dt>
          <dd class="font-display mt-1 text-3xl font-bold text-ink">{{ formatDuration(course.total_duration) }}</dd>
        </div>
        <div class="p-5">
          <dt class="font-mono text-[11px] uppercase tracking-[0.16em] text-muted">{{ $t('course.specViews') }}</dt>
          <dd class="font-display mt-1 text-3xl font-bold text-ink"><PopNumber :value="course.view_count" /></dd>
        </div>
        <div class="p-5">
          <dt class="font-mono text-[11px] uppercase tracking-[0.16em] text-muted">{{ $t('course.specAccess') }}</dt>
          <dd class="font-display mt-1 text-3xl font-bold text-ink">{{ $t('course.everyPlan') }}</dd>
        </div>
      </dl>

      <div class="card rise mt-6 p-6" style="--i: 3">
        <template v-if="!auth.isAuthenticated">
          <p class="text-sm text-ink-soft">
            {{ $t('course.includedAll') }}
          </p>
          <RouterLink :to="{ name: 'login', query: { redirect: `/courses/${props.id}` } }" class="btn btn-primary mt-4">
            {{ $t('course.loginAccess') }}
            <Icon name="arrow-right" class="h-4 w-4" />
          </RouterLink>
        </template>
        <template v-else-if="auth.user?.active">
          <p class="flex items-center gap-2 text-sm font-medium text-success">
            <Icon name="check" class="h-5 w-5" /> {{ $t('course.includedYours', { plan: $t(`plan.${auth.user.product}`, auth.user.product) }) }}
          </p>
          <RouterLink
            v-if="lessons.length"
            :to="{ name: 'learn', params: { id: props.id } }"
            class="btn btn-primary mt-4"
          >
            <Icon name="play" class="h-4 w-4" />
            {{ started ? $t("course.continue") : $t("course.start") }}
          </RouterLink>
        </template>
        <template v-else>
          <p class="text-sm text-ink-soft">
            {{ $t('course.needPlan') }}
          </p>
          <RouterLink to="/account#plans" class="btn btn-primary mt-4">
            {{ $t('catalog.choosePlan') }}
            <Icon name="arrow-right" class="h-4 w-4" />
          </RouterLink>
        </template>
      </div>

      <section v-if="lessons.length" class="rise mt-10" style="--i: 4" aria-labelledby="lessons-heading">
        <p class="eyebrow">{{ $t("course.contents") }}</p>
        <h2 id="lessons-heading" class="font-display mt-1 text-2xl font-bold text-ink">{{ $t("course.lessons") }}</h2>
        <ol class="card mt-4 divide-y divide-rule">
          <li v-for="l in lessons" :key="l.id" class="flex items-center gap-4 px-5 py-3 text-sm">
            <span class="w-6 font-mono text-xs text-muted">{{ String(l.position).padStart(2, "0") }}</span>
            <span class="flex-1 text-ink">{{ l.title }}</span>
            <span class="font-mono text-xs text-muted">{{ formatClock(l.duration_seconds) }}</span>
            <Icon v-if="!auth.user?.active" name="lock" class="h-4 w-4 text-muted" />
            <span v-if="!auth.user?.active" class="sr-only">{{ $t('course.planRequired') }}</span>
          </li>
        </ol>
      </section>

      <div id="reviews" class="rise mt-10 scroll-mt-24" style="--i: 5">
        <CourseReviews :course-id="props.id" @changed="refreshRating" />
      </div>

      <section v-if="related.length" class="mt-14" aria-labelledby="related-heading">
        <p class="eyebrow">{{ $t("course.nextUp") }}</p>
        <h2 id="related-heading" class="font-display mt-1 text-2xl font-bold text-ink">{{ $t("course.related") }}</h2>
        <ul class="mt-5 grid grid-cols-1 gap-x-6 gap-y-7 sm:grid-cols-2">
          <li v-for="(c, i) in related" :key="c.id" class="rise" :style="{ '--i': i }">
            <CourseCard :course="c" />
          </li>
        </ul>
      </section>
    </div>
  </div>
</template>
