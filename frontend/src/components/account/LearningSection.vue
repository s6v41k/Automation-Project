<script setup>
import { onMounted, ref } from "vue";
import { RouterLink } from "vue-router";
import { apiFetch } from "../../api/client";
import { useAuthStore } from "../../stores/auth";
import Icon from "../ui/Icon.vue";

// Courses the customer has started, each linking to the lesson to carry on with.
// Shows nothing until there is something to continue: no empty-state clutter.
const auth = useAuthStore();
const items = ref([]);

onMounted(async () => {
  items.value = await apiFetch("/me/learning", { token: auth.token }).catch(() => []);
});

const percent = (item) => Math.round((item.completed / item.total) * 100);
</script>

<template>
  <section v-if="items.length" class="mt-10" aria-labelledby="learning-heading">
    <p class="eyebrow">{{ $t("learning.eyebrow") }}</p>
    <h2 id="learning-heading" class="font-display mt-1 text-2xl font-bold text-ink">{{ $t("learning.title") }}</h2>

    <ul class="mt-4 space-y-3">
      <li v-for="item in items" :key="item.course_id">
        <RouterLink
          :to="{ name: 'learn', params: { id: item.course_id, lessonId: item.continue_lesson_id } }"
          class="card group flex items-center gap-4 p-4 transition-colors hover:border-accent"
        >
          <span class="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-accent text-on-accent">
            <Icon name="play" class="h-4 w-4" />
          </span>
          <span class="min-w-0 flex-1">
            <span class="block truncate font-medium text-ink">{{ item.title }}</span>
            <span class="mt-2 flex items-center gap-3">
              <span
                class="h-1.5 flex-1 overflow-hidden rounded-full bg-rule"
                role="progressbar"
                :aria-label="$t('learning.progress', { title: item.title })"
                :aria-valuenow="percent(item)"
                aria-valuemin="0"
                aria-valuemax="100"
              >
                <span class="block h-full rounded-full bg-accent" :style="{ width: percent(item) + '%' }" />
              </span>
              <span class="font-mono text-xs text-muted">{{ item.completed }} / {{ item.total }}</span>
            </span>
          </span>
          <Icon name="arrow-right" class="h-4 w-4 text-muted transition-transform group-hover:translate-x-1" />
        </RouterLink>
      </li>
    </ul>
  </section>
</template>
