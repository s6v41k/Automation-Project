import { defineStore } from "pinia";
import { apiDownload, apiFetch, apiUrl } from "../api/client";
import { useAuthStore } from "./auth";

// The back office is for signed-in staff: every call carries the person's own
// login token, so the server knows who did what (it keeps an audit log).
export const useOpsStore = defineStore("ops", {
  state: () => ({
    expiring: [],
    lapsed: [],
    unmatched: [],
    candidatesByPayment: {},
    courses: [],
    lessonsByCourse: {},
    // customers (search + page) and the audit log
    users: { items: [], total: 0 },
    promos: [],
    audit: { items: [], total: 0 },
    reviews: { items: [], total: 0, reported: 0 },
    // counts our own changes, so the audit log knows when to reload itself
    changes: 0,
    loading: false,
    error: null,
  }),

  actions: {
    async _get(path) {
      return this._send("GET", path);
    },

    async _post(path, body) {
      return this._send("POST", path, body);
    },

    async _send(method, path, body) {
      const result = await apiFetch(path, { method, body, token: useAuthStore().token });
      if (method !== "GET") this.changes++;
      return result;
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
        this.error = err.status === 403 ? "This account isn't staff." : (err.message ?? "Could not load ops data.");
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

    // --- customers ---------------------------------------------------------

    async fetchUsers(query = "", offset = 0, limit = 20) {
      const params = new URLSearchParams({ limit, offset });
      if (query.trim()) params.set("q", query.trim());
      this.users = await this._get(`/internal/users?${params}`);
    },

    _replaceUser(user) {
      this.users = { ...this.users, items: this.users.items.map((u) => (u.id === user.id ? user : u)) };
    },

    async extendPlan(userId, days) {
      const user = await this._post(`/internal/users/${userId}/extend`, { days });
      this._replaceUser(user);
      return user;
    },

    // a customer's invoices, and giving the money back for a paid one
    async fetchInvoices(userId) {
      return this._get(`/internal/users/${userId}/invoices`);
    },

    async refundInvoice(invoiceId, mode = "full") {
      return this._post(`/internal/invoices/${invoiceId}/refund`, { mode });
    },

    async setUserActive(userId, active) {
      await this._post(`/internal/accounts/${userId}/${active ? "reactivate" : "deactivate"}`);
      this._replaceUser({ ...this.users.items.find((u) => u.id === userId), active });
    },

    // Erases the account (invoices stay, detached). The server only lets a signed-in admin do this.
    async deleteUser(userId) {
      await this._send("DELETE", `/internal/users/${userId}`);
      this.expiring = this.expiring.filter((a) => a.id !== userId);
      this.lapsed = this.lapsed.filter((a) => a.id !== userId);
    },

    // --- promo codes -------------------------------------------------------

    async fetchPromos() {
      this.promos = await this._get("/internal/promos");
    },

    async createPromo(body) {
      const promo = await this._send("POST", "/internal/promos", body);
      this.promos = [promo, ...this.promos];
      return promo;
    },

    async setPromoActive(promoId, active) {
      const promo = await this._send("PATCH", `/internal/promos/${promoId}`, { active });
      this.promos = this.promos.map((p) => (p.id === promoId ? promo : p));
    },

    // --- course reminders ---------------------------------------------------

    // dryRun: who would be emailed, without sending anything
    async runContinueReminders(dryRun) {
      return this._send("POST", `/internal/reminders/continue?dry_run=${dryRun}`);
    },

    // --- accounting export --------------------------------------------------

    async downloadInvoicesCsv(month) {
      const file = await apiDownload(`/internal/exports/invoices.csv?month=${month}`, { token: useAuthStore().token });
      this.changes++; // the download is written to the audit log
      return file;
    },

    // --- reviews -----------------------------------------------------------

    async fetchReviews(offset = 0, reportedOnly = false, limit = 10) {
      const page = await this._get(`/internal/reviews?limit=${limit}&offset=${offset}&reported_only=${reportedOnly}`);
      this.reviews = offset === 0 ? page : { ...page, items: [...this.reviews.items, ...page.items] };
    },

    async removeReview(reviewId) {
      await this._send("DELETE", `/internal/reviews/${reviewId}`);
    },

    // keep the review, clear the reports about it
    async dismissReports(reviewId) {
      await this._send("POST", `/internal/reviews/${reviewId}/dismiss-reports`);
    },

    // --- audit log ---------------------------------------------------------

    async fetchAudit(offset = 0, limit = 15) {
      const page = await this._get(`/internal/audit?limit=${limit}&offset=${offset}`);
      this.audit = offset === 0 ? page : { total: page.total, items: [...this.audit.items, ...page.items] };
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

    // A video file, sent with XMLHttpRequest because fetch can't report upload progress.
    // `seconds` is the length the browser read from the file (or null).
    uploadLessonVideo(courseId, lessonId, file, seconds, onProgress) {
      const form = new FormData();
      form.append("file", file);
      if (seconds) form.append("duration_seconds", String(seconds));
      return new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", apiUrl(`/internal/lessons/${lessonId}/video`));
        xhr.setRequestHeader("Authorization", `Bearer ${useAuthStore().token}`);
        xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
        xhr.onerror = () => reject(new Error("The upload was interrupted. Check your connection and try again."));
        xhr.onload = async () => {
          if (xhr.status >= 200 && xhr.status < 300) {
            this.changes++;
            await Promise.all([this.fetchLessons(courseId), this._refreshCourse(courseId)]);
            resolve();
            return;
          }
          let message = `The upload failed (${xhr.status})`;
          try {
            const detail = JSON.parse(xhr.responseText).detail;
            if (typeof detail === "string") message = detail;
            else if (Array.isArray(detail)) message = detail.map((d) => d.msg).join(" ");
          } catch {
            /* not JSON: keep the generic message */
          }
          reject(new Error(message));
        };
        xhr.send(form);
      });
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
