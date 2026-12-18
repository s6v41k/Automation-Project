import { defineStore } from "pinia";

// Lets any page open the help assistant (the widget itself lives in App.vue),
// optionally with a question already typed in.
export const useChatStore = defineStore("chat", {
  state: () => ({ open: false, seed: null }),
  actions: {
    openChat(question = null) {
      this.seed = question;
      this.open = true;
    },
    close() {
      this.open = false;
    },
  },
});
