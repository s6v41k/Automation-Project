<script setup>
import { RouterLink, RouterView } from "vue-router";
import { useAuthStore } from "./stores/auth";
import ConsentBanner from "./components/ConsentBanner.vue";
import ToastHost from "./components/ui/ToastHost.vue";
import UserMenu from "./components/UserMenu.vue";
import ThemeToggle from "./components/ui/ThemeToggle.vue";
import LanguageSwitcher from "./components/ui/LanguageSwitcher.vue";
import ChatWidget from "./components/help/ChatWidget.vue";
import BlueprintBackdrop from "./components/ui/BlueprintBackdrop.vue";
import { COMPANY, LEGAL_LINKS } from "./config/company";

const auth = useAuthStore();
</script>

<template>
  <div class="flex min-h-screen flex-col">
    <BlueprintBackdrop />
    <a
      href="#main"
      class="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-[70] focus:rounded-md focus:bg-accent focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-on-accent"
    >
      {{ $t('common.skip') }}
    </a>

    <header class="sticky top-0 z-40 border-b border-rule bg-paper/70 backdrop-blur-xl">
      <div class="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-4 sm:px-6">
        <RouterLink to="/" class="flex shrink-0 items-center gap-2.5" :aria-label="$t('nav.home')">
          <svg viewBox="0 0 32 32" class="h-7 w-7" aria-hidden="true">
            <rect width="32" height="32" rx="7" fill="#0e1f38" stroke="#3ddcff" stroke-opacity="0.7" />
            <path d="M11 8v15h6" fill="none" stroke="#3ddcff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" />
            <circle cx="22" cy="22" r="3" fill="#3ddcff" />
          </svg>
          <span class="font-display text-xl font-bold tracking-tight text-ink">
            Loop<span class="text-accent">Casts</span>
          </span>
        </RouterLink>

        <nav :aria-label="$t('nav.main')" class="flex items-center gap-3 whitespace-nowrap text-sm font-medium sm:gap-5">
          <RouterLink
            to="/"
            class="text-ink-soft transition-colors hover:text-ink"
            active-class="!text-accent"
            exact-active-class="!text-accent"
          >
            {{ $t('nav.courses') }}
          </RouterLink>
          <RouterLink
            to="/help"
            class="hidden text-ink-soft transition-colors hover:text-ink sm:inline"
            active-class="!text-accent"
          >
            {{ $t('nav.help') }}
          </RouterLink>
          <LanguageSwitcher />
          <ThemeToggle />
          <UserMenu v-if="auth.isAuthenticated" />
          <template v-else>
            <RouterLink to="/register" class="text-ink-soft transition-colors hover:text-ink">{{ $t('nav.signup') }}</RouterLink>
            <RouterLink to="/login" class="btn btn-primary !px-3 sm:!px-4">{{ $t('nav.login') }}</RouterLink>
          </template>
        </nav>
      </div>
    </header>

    <main id="main" tabindex="-1" class="flex-1 focus:outline-none">
      <RouterView v-slot="{ Component, route }">
        <Transition name="page" mode="out-in">
          <component :is="Component" :key="route.meta.pageKey || route.path" />
        </Transition>
      </RouterView>
    </main>

    <footer class="mt-16 border-t border-rule bg-paper-deep/60 py-10 text-sm text-muted">
      <div class="mx-auto max-w-6xl px-6">
        <nav :aria-label="$t('nav.legal')" class="flex flex-wrap justify-center gap-x-6 gap-y-2">
          <RouterLink
            v-for="link in LEGAL_LINKS"
            :key="link.to"
            :to="link.to"
            class="transition-colors hover:text-ink"
          >
            {{ $t(link.key) }}
          </RouterLink>
        </nav>
        <p class="mt-5 text-center font-mono text-xs">
          {{ COMPANY.name }} &middot; {{ COMPANY.location }} &middot;
          <a :href="`mailto:${COMPANY.supportEmail}`" class="transition-colors hover:text-ink">
            {{ COMPANY.supportEmail }}
          </a>
          &middot;
          <RouterLink to="/help" class="transition-colors hover:text-ink">{{ $t('nav.help') }}</RouterLink>
          &middot;
          <RouterLink to="/admin" class="transition-colors hover:text-ink">{{ $t('nav.staff') }}</RouterLink>
        </p>
      </div>
    </footer>

    <ChatWidget />
    <ConsentBanner />
    <ToastHost />
  </div>
</template>
