import { defineStore } from "pinia";

let nextId = 1;

// Short confirmations that don't need a place on the page ("Saved", "Copied").
// Errors are NOT toasts: they stay inline, next to the thing that failed, where
// they can be read and acted on.
export const useToastStore = defineStore("toast", {
  state: () => ({ toasts: [] }),

  actions: {
    push(message, { kind = "success", duration = 4500 } = {}) {
      const id = nextId++;
      this.toasts.push({ id, message, kind, duration });
      return id;
    },
    success(message, options) {
      return this.push(message, { ...options, kind: "success" });
    },
    info(message, options) {
      return this.push(message, { ...options, kind: "info" });
    },
    dismiss(id) {
      this.toasts = this.toasts.filter((t) => t.id !== id);
    },
  },
});
