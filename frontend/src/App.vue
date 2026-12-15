<script setup>
import { RouterLink, RouterView } from "vue-router";
import { useAuthStore } from "./stores/auth";
import ConsentBanner from "./components/ConsentBanner.vue";
import { COMPANY, LEGAL_LINKS } from "./config/company";

const auth = useAuthStore();
</script>

<template>
  <div class="min-h-screen flex flex-col">
    <a
      href="#main"
      class="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-30 focus:rounded-lg focus:bg-white focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-violet-700 focus:shadow"
    >
      Skip to main content
    </a>

    <header class="border-b border-slate-200 bg-white/80 backdrop-blur sticky top-0 z-10">
      <div class="mx-auto max-w-6xl px-6 h-16 flex items-center justify-between">
        <RouterLink to="/" class="text-xl font-extrabold tracking-tight text-slate-900">
          Loop<span class="text-violet-600">Casts</span>
        </RouterLink>
        <nav aria-label="Main" class="flex items-center gap-6 text-sm font-medium">
          <RouterLink to="/" class="text-slate-600 hover:text-slate-900 transition-colors">
            Courses
          </RouterLink>
          <RouterLink
            v-if="auth.isAuthenticated"
            to="/account"
            class="text-slate-600 hover:text-slate-900 transition-colors"
          >
            My account
          </RouterLink>
          <template v-else>
            <RouterLink to="/register" class="text-slate-600 hover:text-slate-900 transition-colors">
              Sign up
            </RouterLink>
            <RouterLink
              to="/login"
              class="rounded-full bg-violet-600 px-4 py-2 text-white hover:bg-violet-700 transition-colors"
            >
              Log in
            </RouterLink>
          </template>
        </nav>
      </div>
    </header>

    <main id="main" tabindex="-1" class="flex-1 focus:outline-none">
      <RouterView />
    </main>

    <footer class="border-t border-slate-200 py-8 text-sm text-slate-500">
      <div class="mx-auto max-w-6xl px-6">
        <nav aria-label="Legal" class="flex flex-wrap justify-center gap-x-5 gap-y-2">
          <RouterLink
            v-for="link in LEGAL_LINKS"
            :key="link.to"
            :to="link.to"
            class="hover:text-slate-900 hover:underline"
          >
            {{ link.label }}
          </RouterLink>
        </nav>
        <p class="mt-4 text-center">
          {{ COMPANY.name }} &middot; {{ COMPANY.location }} &middot;
          <a :href="`mailto:${COMPANY.supportEmail}`" class="hover:text-slate-900 hover:underline">
            {{ COMPANY.supportEmail }}
          </a>
          &middot;
          <RouterLink to="/admin" class="hover:text-slate-900 hover:underline">Staff</RouterLink>
        </p>
      </div>
    </footer>

    <ConsentBanner />
  </div>
</template>
