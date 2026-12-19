import { nextTick, watch } from "vue";
import { createRouter, createWebHistory } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { i18n, t } from "../i18n";
import { rememberInvite } from "../utils/invite";

const router = createRouter({
  history: createWebHistory(),
  // Without this, following a link to a new page keeps the old scroll position.
  // A #hash on a page that's already showing scrolls to it smoothly; one on a
  // page that is still loading is handled by that page (see AccountView).
  scrollBehavior: (to, from, saved) =>
    saved ?? (to.hash && from.path === to.path ? { el: to.hash, top: 88, behavior: "smooth" } : { top: 0 }),
  routes: [
    {
      path: "/",
      name: "catalog",
      component: () => import("../views/CatalogView.vue"),
      meta: { title: "Courses" },
    },
    {
      path: "/courses/:id",
      name: "course-detail",
      component: () => import("../views/CourseDetailView.vue"),
      props: true,
      meta: { title: "Course" },
    },
    {
      path: "/courses/:id/learn/:lessonId?",
      name: "learn",
      component: () => import("../views/LearnView.vue"),
      props: true,
      // one page key for every lesson, so moving between lessons doesn't replay the page transition
      meta: { requiresAuth: true, title: "Lesson", pageKey: "learn" },
    },
    {
      path: "/certificates/:code",
      name: "certificate-verify",
      component: () => import("../views/CertificateVerifyView.vue"),
      props: true,
      meta: { title: "Certificate check" },
    },
    {
      path: "/help",
      name: "help",
      component: () => import("../views/HelpView.vue"),
      meta: { title: "Help" },
    },
    {
      path: "/login",
      name: "login",
      component: () => import("../views/LoginView.vue"),
      meta: { title: "Log in" },
    },
    {
      path: "/register",
      name: "register",
      component: () => import("../views/RegisterView.vue"),
      meta: { title: "Sign up" },
    },
    {
      path: "/verify-email",
      name: "verify-email",
      component: () => import("../views/VerifyEmailView.vue"),
      meta: { title: "Confirm your email" },
    },
    {
      path: "/forgot-password",
      name: "forgot-password",
      component: () => import("../views/ForgotPasswordView.vue"),
      meta: { title: "Forgot password" },
    },
    {
      path: "/reset-password",
      name: "reset-password",
      component: () => import("../views/ResetPasswordView.vue"),
      meta: { title: "Set a new password" },
    },
    {
      path: "/unsubscribe",
      name: "unsubscribe",
      component: () => import("../views/UnsubscribeView.vue"),
      meta: { title: "Unsubscribe" },
    },
    {
      path: "/team/join",
      name: "team-join",
      component: () => import("../views/TeamJoinView.vue"),
      meta: { title: "Join a team" },
    },
    {
      path: "/account",
      name: "account",
      component: () => import("../views/AccountView.vue"),
      meta: { requiresAuth: true, title: "My account" },
    },
    {
      path: "/admin",
      name: "admin",
      component: () => import("../views/AdminView.vue"),
      meta: { title: "Ops dashboard" },
    },
    {
      path: "/terms",
      name: "terms",
      component: () => import("../views/legal/TermsView.vue"),
      meta: { title: "Terms of Service" },
    },
    {
      path: "/privacy",
      name: "privacy",
      component: () => import("../views/legal/PrivacyView.vue"),
      meta: { title: "Privacy Policy" },
    },
    {
      path: "/cookies",
      name: "cookies",
      component: () => import("../views/legal/CookiesView.vue"),
      meta: { title: "Cookie Policy" },
    },
    {
      path: "/refunds",
      name: "refunds",
      component: () => import("../views/legal/RefundsView.vue"),
      meta: { title: "Refund Policy" },
    },
    {
      path: "/subprocessors",
      name: "subprocessors",
      component: () => import("../views/legal/SubprocessorsView.vue"),
      meta: { title: "Subprocessors" },
    },
    {
      path: "/dpa",
      name: "dpa",
      component: () => import("../views/legal/DpaView.vue"),
      meta: { title: "Data Processing Agreement" },
    },
    {
      path: "/:pathMatch(.*)*",
      name: "not-found",
      component: () => import("../views/NotFoundView.vue"),
      meta: { title: "Page not found" },
    },
  ],
});

router.beforeEach((to) => {
  rememberInvite(to.query.ref);
  const auth = useAuthStore();
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: "login", query: { redirect: to.fullPath } };
  }
});

// A page title per route: it's what a screen reader announces on navigation
// and what shows in tabs/history/bookmarks.
function titleFor(route) {
  const key = `title.${String(route.name)}`;
  const title = i18n.global.te(key) ? t(key) : route.meta.title;
  return title ? `${title} · LoopCasts` : "LoopCasts";
}
watch(i18n.global.locale, () => {
  document.title = titleFor(router.currentRoute.value);
});

router.afterEach((to, from) => {
  document.title = titleFor(to);
  // After a navigation, move keyboard / screen-reader focus to the new page's
  // content (not on first load, and not for same-page hash links).
  if (from.name && to.path !== from.path) {
    nextTick(() => document.getElementById("main")?.focus({ preventScroll: true }));
  }
});

export default router;
