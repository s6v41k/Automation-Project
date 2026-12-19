import { defineStore } from "pinia";
import { apiFetch } from "../api/client";
import { useAuthStore } from "./auth";

// Courses the signed-in customer saved for later. Toggling is optimistic: the heart
// changes at once and goes back (with the reason) if the server says no.
export const useFavoritesStore = defineStore("favorites", {
  state: () => ({
    ids: [],
    loadedFor: null, // the token the list belongs to, so another login reloads it
  }),

  getters: {
    has: (state) => (courseId) => state.ids.includes(courseId),
  },

  actions: {
    async load() {
      const auth = useAuthStore();
      if (!auth.token) {
        this.ids = [];
        this.loadedFor = null;
        return;
      }
      if (this.loadedFor === auth.token) return;
      const token = auth.token;
      this.ids = await apiFetch("/me/favorites", { token }).catch(() => []);
      this.loadedFor = token;
    },

    async toggle(courseId) {
      const auth = useAuthStore();
      const saving = !this.has(courseId);
      const before = this.ids;
      this.ids = saving ? [courseId, ...before] : before.filter((id) => id !== courseId);
      try {
        await apiFetch(`/courses/${courseId}/favorite`, { method: saving ? "PUT" : "DELETE", token: auth.token });
      } catch (err) {
        this.ids = before;
        throw err;
      }
      return saving;
    },
  },
});
