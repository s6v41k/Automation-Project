<script setup>
import { RouterLink } from "vue-router";
import Icon from "./ui/Icon.vue";
import { formatDuration } from "../utils/format";
import StarRating from "./ui/StarRating.vue";
import FavoriteButton from "./FavoriteButton.vue";

defineProps({
  course: { type: Object, required: true },
});
</script>

<template>
  <!-- A card standing on a stack of drafting sheets: hover fans the sheets out,
       the card lifts and leans towards the pointer (v-tilt). -->
  <div class="stack group h-full">
    <span class="sheet sheet-1" aria-hidden="true" />
    <span class="sheet sheet-2" aria-hidden="true" />

    <!-- a sibling of the link (not inside it): a button can't live inside an <a> -->
    <FavoriteButton :course-id="course.id" :title="course.title" class="absolute right-3 top-3 z-10" />

    <RouterLink
      v-tilt
      :to="{ name: 'course-detail', params: { id: course.id } }"
      class="card ticks flex h-full flex-col p-6 hover:border-accent/60"
    >
      <div class="flex items-center justify-between gap-3 pr-9">
        <span class="badge badge-accent">{{ $t(`level.${course.level}`, course.level) }}</span>
        <span v-if="course.rating_count" class="inline-flex items-center gap-1.5 font-mono text-xs text-ink-soft">
          <StarRating :model-value="course.rating_average" />
          {{ course.rating_average }}
          <span class="text-muted">({{ course.rating_count }})</span>
        </span>
      </div>

      <h3 class="font-display mt-4 text-lg font-semibold leading-snug text-ink">
        {{ course.title }}
      </h3>

      <!-- No per-course price: courses can't be bought one by one, only through a
           plan, so a price here would be one nobody can actually pay. -->
      <div class="mt-auto flex items-end justify-between gap-3 pt-6 font-mono text-xs text-muted">
        <span>{{ $t("catalog.videos", { n: course.num_videos ?? "—" }) }} · {{ formatDuration(course.total_duration) }}</span>
        <span class="inline-flex items-center gap-1 whitespace-nowrap text-sm font-medium text-accent">
          <span class="relative">
            {{ $t('catalog.open') }}
            <span
              class="absolute -bottom-0.5 left-0 h-px w-full origin-left scale-x-0 bg-accent transition-transform duration-300 group-hover:scale-x-100"
            />
          </span>
          <Icon name="arrow-right" class="h-4 w-4 transition-transform duration-300 group-hover:translate-x-1" />
        </span>
      </div>
    </RouterLink>
  </div>
</template>
