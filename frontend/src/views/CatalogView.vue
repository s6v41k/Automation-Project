<script setup>
import { computed, onMounted, ref } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { apiFetch, ApiError } from "../api/client";
import { useAuthStore } from "../stores/auth";
import CourseCard from "../components/CourseCard.vue";
import CourseCardSkeleton from "../components/CourseCardSkeleton.vue";
import ProcessFlow from "../components/home/ProcessFlow.vue";
import RevealText from "../components/ui/RevealText.vue";
import PopNumber from "../components/ui/PopNumber.vue";
import Icon from "../components/ui/Icon.vue";
import { useFavoritesStore } from "../stores/favorites";
import { t } from "../i18n";

const route = useRoute();
const auth = useAuthStore();
const favorites = useFavoritesStore();
const savedOnly = ref(false);

const courses = ref([]);
const loading = ref(true);
const error = ref(null);

const query = ref("");
const level = ref("all");
const sort = ref("default");
const dissolving = ref(false);

onMounted(async () => {
  favorites.load();
  try {
    courses.value = await apiFetch("/courses");
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t("catalog.loadError");
  } finally {
    loading.value = false;
  }
});

const levels = computed(() => ["all", ...new Set(courses.value.map((c) => c.level))]);

const SORTS = ["default", "rating", "views", "shortest", "longest", "title"];

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase();
  const list = courses.value.filter(
    (c) =>
      (level.value === "all" || c.level === level.value) &&
      (!q || c.title.toLowerCase().includes(q)) &&
      (!savedOnly.value || favorites.has(c.id))
  );
  const minutes = (c) => c.total_duration ?? 0;
  const by = {
    // courses nobody has rated yet go last; ties go to the one with more ratings
    rating: (a, b) => (b.rating_average ?? -1) - (a.rating_average ?? -1) || b.rating_count - a.rating_count,
    views: (a, b) => b.view_count - a.view_count,
    shortest: (a, b) => minutes(a) - minutes(b),
    longest: (a, b) => minutes(b) - minutes(a),
    title: (a, b) => a.title.localeCompare(b.title),
  }[sort.value];
  return by ? [...list].sort(by) : list;
});

// Real totals from the catalogue, shown as counting numbers in the hero.
const stats = computed(() => ({
  courses: courses.value.length,
  videos: courses.value.reduce((sum, c) => sum + (c.num_videos ?? 0), 0),
  hours: Math.round(courses.value.reduce((sum, c) => sum + (c.total_duration ?? 0), 0) / 60),
}));

// Clearing the search: the text dissolves first, then the field empties.
function clearQuery() {
  if (!query.value) return;
  dissolving.value = true;
  setTimeout(() => {
    query.value = "";
    dissolving.value = false;
  }, 260);
}

function resetFilters() {
  query.value = "";
  level.value = "all";
  sort.value = "default";
  savedOnly.value = false;
}
</script>

<template>
  <div>
    <!-- hero -->
    <section class="mx-auto grid max-w-6xl items-center gap-12 px-6 pb-10 pt-16 lg:grid-cols-[1.15fr_1fr] lg:pt-24">
      <div>
        <p class="eyebrow rise">{{ $t("catalog.eyebrow") }}</p>
        <RevealText
          :text="$t('catalog.headline')"
          :shimmer="[$t('catalog.headlineAccent')]"
          class="font-display mt-4 text-5xl font-bold leading-[1.05] tracking-tight text-ink sm:text-6xl"
        />
        <p class="rise mt-6 max-w-xl text-lg text-ink-soft" style="--i: 6">
          {{ $t('catalog.lead') }}
        </p>

        <div class="rise mt-8 flex flex-wrap items-center gap-3" style="--i: 7">
          <a href="#courses" class="btn btn-primary">
            {{ $t('catalog.browse') }}
            <Icon name="arrow-right" class="h-4 w-4" />
          </a>
          <RouterLink v-if="auth.isAuthenticated" to="/account#plans" class="btn btn-ghost">{{ $t('catalog.choosePlan') }}</RouterLink>
          <RouterLink v-else to="/register" class="btn btn-ghost">{{ $t('catalog.createAccount') }}</RouterLink>
        </div>

        <dl v-if="!loading && !error" class="rise mt-12 grid max-w-md grid-cols-3 gap-6 border-t border-rule pt-6" style="--i: 8">
          <div>
            <dt class="font-mono text-[11px] uppercase tracking-[0.16em] text-muted">{{ $t('catalog.statCourses') }}</dt>
            <dd class="font-display mt-1 text-3xl font-bold text-ink"><PopNumber :value="stats.courses" /></dd>
          </div>
          <div>
            <dt class="font-mono text-[11px] uppercase tracking-[0.16em] text-muted">{{ $t('catalog.statVideos') }}</dt>
            <dd class="font-display mt-1 text-3xl font-bold text-ink"><PopNumber :value="stats.videos" /></dd>
          </div>
          <div>
            <dt class="font-mono text-[11px] uppercase tracking-[0.16em] text-muted">{{ $t('catalog.statHours') }}</dt>
            <dd class="font-display mt-1 text-3xl font-bold text-ink"><PopNumber :value="stats.hours" /></dd>
          </div>
        </dl>
      </div>

      <ProcessFlow />
    </section>

    <!-- catalogue -->
    <section id="courses" class="mx-auto max-w-6xl scroll-mt-24 px-6 pb-8 pt-10">
      <p
        v-if="route.query.deleted"
        role="status"
        class="notice notice-ok mb-8"
      >
        {{ $t('catalog.deleted') }}
      </p>

      <div class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p class="eyebrow">{{ $t("catalog.sectionEyebrow") }}</p>
          <h2 class="font-display mt-2 text-3xl font-bold tracking-tight text-ink">{{ $t("catalog.allCourses") }}</h2>
        </div>
        <p v-if="!loading && !error" class="font-mono text-xs text-muted" role="status">
          {{ $t('catalog.count', { shown: filtered.length, total: courses.length }) }}
        </p>
      </div>

      <!-- search + level filter -->
      <div v-if="!loading && !error" class="mt-6 flex flex-wrap items-center gap-3">
        <div class="relative w-full sm:w-80">
          <label for="course-search" class="sr-only">{{ $t('catalog.search') }}</label>
          <Icon name="search" class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <input
            id="course-search"
            v-model="query"
            type="search"
            :placeholder="$t('catalog.search')"
            autocomplete="off"
            :class="['input pl-9 pr-9 [&::-webkit-search-cancel-button]:hidden', dissolving && 'dissolve']"
          />
          <button
            v-if="query"
            type="button"
            :aria-label="$t('catalog.clearSearch')"
            class="absolute right-1.5 top-1/2 flex h-7 w-7 -translate-y-1/2 items-center justify-center rounded text-muted transition-colors hover:text-ink"
            @click="clearQuery"
          >
            <Icon name="x" class="h-4 w-4" />
          </button>
        </div>

        <div class="flex flex-wrap gap-2" role="group" :aria-label="$t('catalog.filterLevel')">
          <button
            v-for="l in levels"
            :key="l"
            type="button"
            :aria-pressed="level === l"
            :class="[
              'rounded-full border px-3.5 py-1.5 font-mono text-xs font-medium uppercase tracking-wider transition',
              level === l
                ? 'border-accent bg-accent/15 text-accent'
                : 'border-rule-strong text-ink-soft hover:border-accent/70 hover:text-ink',
            ]"
            @click="level = l"
          >
            {{ l === "all" ? $t("catalog.allLevels") : $t(`level.${l}`, l) }}
          </button>
          <button
            v-if="auth.isAuthenticated"
            type="button"
            :aria-pressed="savedOnly"
            :class="[
              'inline-flex items-center gap-1.5 rounded-full border px-3.5 py-1.5 font-mono text-xs font-medium uppercase tracking-wider transition',
              savedOnly ? 'border-danger bg-danger/10 text-danger' : 'border-rule-strong text-ink-soft hover:border-danger/70 hover:text-ink',
            ]"
            @click="savedOnly = !savedOnly"
          >
            {{ $t('catalog.saved', { n: favorites.ids.length }) }}
          </button>
        </div>

        <div class="sm:ml-auto">
          <label for="course-sort" class="sr-only">{{ $t('catalog.sortLabel') }}</label>
          <select id="course-sort" v-model="sort" class="input py-1.5 text-sm">
            <option v-for="s in SORTS" :key="s" :value="s">{{ $t(`catalog.sort.${s}`) }}</option>
          </select>
        </div>
      </div>

      <div v-if="loading" class="mt-8 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3" aria-busy="true">
        <p class="sr-only" role="status">{{ $t('catalog.loading') }}</p>
        <CourseCardSkeleton v-for="n in 6" :key="n" />
      </div>
      <p v-else-if="error" role="alert" class="notice notice-bad mt-8">{{ error }}</p>
      <div v-else-if="filtered.length === 0" class="card mt-8 p-10 text-center">
        <p class="font-display text-lg font-semibold text-ink">{{ $t('catalog.noMatch') }}</p>
        <p class="mt-1 text-sm text-ink-soft">
          {{ savedOnly && !favorites.ids.length ? $t("catalog.noSaved") : $t("catalog.tryOther") }}
        </p>
        <button type="button" class="btn btn-ghost mt-5" @click="resetFilters">{{ $t('catalog.reset') }}</button>
      </div>
      <ul v-else class="mt-8 grid grid-cols-1 gap-x-7 gap-y-8 pb-4 sm:grid-cols-2 lg:grid-cols-3">
        <li v-for="(course, i) in filtered" :key="`${course.id}`" class="rise" :style="{ '--i': Math.min(i, 12) }">
          <CourseCard :course="course" />
        </li>
      </ul>
    </section>
  </div>
</template>
