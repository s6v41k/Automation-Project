import { defineStore } from "pinia";
import { apiFetch } from "../api/client";

// Same sessionStorage reasoning as the auth token (see stores/auth.js): gone
// when the tab closes, so it isn't sitting around in storage indefinitely.
const STORAGE_KEY = "loopcasts_ops_key";

export const useOpsStore = defineStore("ops", {
  state: () => ({
    key: sessionStorage.getItem(STORAGE_KEY),
    expiring: [],
    lapsed: [],
    unmatched: [],
    candidatesByPayment: {},
    courses: [],
    lessonsByCourse: {},
    loading: false,
    error: null,
  }),

  getters: {
    hasKey: (state) => Boolean(state.key),
  },

  actions: {
    setKey(key) {
      this.key = key;
      sessionStorage.setItem(STORAGE_KEY, key);
    },

    clearKey() {
      this.key = null;
      sessionStorage.removeItem(STORAGE_KEY);
      this.expiring = [];
      this.lapsed = [];
      this.unmatched = [];
      this.candidatesByPayment = {};
      this.courses = [];
      this.lessonsByCourse = {};
    },

    async _get(path) {
      return apiFetch(path, { headers: { "x-internal-key": this.key } });
    },

    async _post(path, body) {
      return apiFetch(path, { method: "POST", body, headers: { "x-internal-key": this.key } });
    },

    async _send(method, path, body) {
      return apiFetch(path, { method, body, headers: { "x-internal-key": this.key } });
    },

    async fetchAll() {
      this.loading = true;
      this.error = null;
      try {
        const [expiring, lapsed, unmatched, courses] = await Promise.all([
          this._get("/internal/accounts/expiring?within_days=30"),
          this._get("/internal/accounts/lapsed"),
          this._get("/internal/payments/unmatched"),
          this._get("/internal/courses"),
        ]);
        this.expiring = expiring;
        this.lapsed = lapsed;
        this.unmatched = unmatched;
        this.courses = courses;
      } catch (err) {
        if (err.status === 403) {
          this.error = "That key was rejected. Check it and try again.";
          this.clearKey();
        } else {
          this.error = err.message ?? "Could not load ops data.";
        }
      } finally {
        this.loading = false;
      }
    },

    async deactivate(accountId) {
      await this._post(`/internal/accounts/${accountId}/deactivate`);
      this.lapsed = this.lapsed.filter((a) => a.id !== accountId);
    },

    async fetchCandidates(paymentId) {
      const candidates = await this._get(`/internal/payments/${paymentId}/candidates`);
      this.candidatesByPayment = { ...this.candidatesByPayment, [paymentId]: candidates };
    },

    async matchPayment(paymentId, invoiceId) {
      await this._post(`/internal/payments/${paymentId}/match`, { invoice_id: invoiceId, source: "manual" });
      this.unmatched = this.unmatched.filter((p) => p.id !== paymentId);
      const rest = { ...this.candidatesByPayment };
      delete rest[paymentId];
      this.candidatesByPayment = rest;
    },

    // --- catalogue ---------------------------------------------------------

    _replaceCourse(course) {
      const i = this.courses.findIndex((c) => c.id === course.id);
      if (i === -1) this.courses = [...this.courses, course];
      else this.courses = this.courses.map((c) => (c.id === course.id ? course : c));
    },

    // Lesson edits change the course's video count and length, so reload its row too.
    async _refreshCourse(courseId) {
      const courses = await this._get("/internal/courses");
      this.courses = courses;
      return courses.find((c) => c.id === courseId);
    },

    async createCourse(body) {
      const course = await this._send("POST", "/internal/courses", body);
      this._replaceCourse(course);
      return course;
    },

    async updateCourse(courseId, body) {
      const course = await this._send("PATCH", `/internal/courses/${courseId}`, body);
      this._replaceCourse(course);
      return course;
    },

    async fetchLessons(courseId) {
      const lessons = await this._get(`/internal/courses/${courseId}/lessons`);
      this.lessonsByCourse = { ...this.lessonsByCourse, [courseId]: lessons };
    },

    async addLesson(courseId, body) {
      await this._send("POST", `/internal/courses/${courseId}/lessons`, body);
      await Promise.all([this.fetchLessons(courseId), this._refreshCourse(courseId)]);
    },

    async updateLesson(courseId, lessonId, body) {
      await this._send("PATCH", `/internal/lessons/${lessonId}`, body);
      await Promise.all([this.fetchLessons(courseId), this._refreshCourse(courseId)]);
    },

    async moveLesson(courseId, lessonId, direction) {
      const lessons = await this._send("POST", `/internal/lessons/${lessonId}/move?direction=${direction}`);
      this.lessonsByCourse = { ...this.lessonsByCourse, [courseId]: lessons };
    },

    async deleteLesson(courseId, lessonId) {
      const lessons = await this._send("DELETE", `/internal/lessons/${lessonId}`);
      this.lessonsByCourse = { ...this.lessonsByCourse, [courseId]: lessons };
      await this._refreshCourse(courseId);
    },
  },
});
