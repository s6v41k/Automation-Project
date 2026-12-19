import { defineStore } from "pinia";
import { apiFetch } from "../api/client";
import { useAuthStore } from "./auth";

// A team licence: the buyer's seats, invitations, and (for a colleague) whose team it is.
export const useTeamStore = defineStore("team", {
  state: () => ({
    team: null, // { role: "owner" | "member" | "none", seats, seats_used, members, invites, ... }
  }),

  actions: {
    _call(method, path, body) {
      return apiFetch(path, { method, body, token: useAuthStore().token });
    },

    async fetchTeam() {
      this.team = await this._call("GET", "/team");
    },

    async invite(email) {
      this.team = await this._call("POST", "/team/invites", { email });
    },

    async cancelInvite(id) {
      this.team = await this._call("DELETE", `/team/invites/${id}`);
    },

    async removeMember(id) {
      this.team = await this._call("DELETE", `/team/members/${id}`);
    },

    async leave() {
      await this._call("POST", "/team/leave");
      await this.fetchTeam();
    },

    // For the join page: who invited, and for which address. Needs no login.
    preview(token) {
      return apiFetch(`/team/invites/${encodeURIComponent(token)}`);
    },

    async join(token) {
      this.team = await this._call("POST", "/team/join", { token });
    },
  },
});
