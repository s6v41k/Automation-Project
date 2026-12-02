<script setup>
import { RouterLink, RouterView } from "vue-router";
import { useAuthStore } from "./stores/auth";

const auth = useAuthStore();
</script>

<template>
  <div class="min-h-screen flex flex-col">
    <header class="border-b border-slate-200 bg-white/80 backdrop-blur sticky top-0 z-10">
      <div class="mx-auto max-w-6xl px-6 h-16 flex items-center justify-between">
        <RouterLink to="/" class="text-xl font-extrabold tracking-tight text-slate-900">
          Loop<span class="text-violet-600">Casts</span>
        </RouterLink>
        <nav class="flex items-center gap-6 text-sm font-medium">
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
          <RouterLink to="/admin" class="text-slate-400 hover:text-slate-900 transition-colors">
            Ops
          </RouterLink>
        </nav>
      </div>
    </header>

    <main class="flex-1">
      <RouterView />
    </main>

    <footer class="border-t border-slate-200 py-8 text-center text-sm text-slate-400">
      LoopCasts BV &middot; Ghent
    </footer>
  </div>
</template>
