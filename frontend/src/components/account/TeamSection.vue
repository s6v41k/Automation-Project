<script setup>
import { computed, onMounted, ref } from "vue";
import { RouterLink } from "vue-router";
import { useAuthStore } from "../../stores/auth";
import { useTeamStore } from "../../stores/team";
import { useToastStore } from "../../stores/toast";
import { ApiError } from "../../api/client";
import { useShake } from "../../composables/motion";
import SwapText from "../ui/SwapText.vue";
import { t } from "../../i18n";

// A team licence: the buyer sees seats and invitations, a colleague sees whose team they're on.
// Nothing is shown to anyone with an ordinary plan.
const auth = useAuthStore();
const teamStore = useTeamStore();
const toasts = useToastStore();

const email = ref("");
const busy = ref(false);
const error = ref("");
const confirming = ref(null); // "leave" or a member id, after the first click
const { el: formEl, shake } = useShake();

const team = computed(() => teamStore.team);
const visible = computed(() => team.value && team.value.role !== "none");
const seats = computed(() => Array.from({ length: team.value?.seats ?? 0 }, (_, i) => i < (team.value?.seats_used ?? 0)));
const full = computed(() => team.value && team.value.seats_used >= team.value.seats);

onMounted(() => teamStore.fetchTeam().catch(() => {}));

async function run(action, success) {
  error.value = "";
  busy.value = true;
  try {
    await action();
    if (success) toasts.success(success);
    return true;
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t("team.failed");
    shake();
    return false;
  } finally {
    busy.value = false;
    confirming.value = null;
  }
}

async function invite() {
  const address = email.value.trim();
  if (!address) return;
  if (await run(() => teamStore.invite(address), t("team.sent", { email: address }))) email.value = "";
}

// Removing someone takes two clicks, so a slip doesn't cut a colleague off.
function removeMember(member) {
  if (confirming.value !== member.id) {
    confirming.value = member.id;
    return;
  }
  run(() => teamStore.removeMember(member.id), t("team.removed", { email: member.email }));
}

function leave() {
  if (confirming.value !== "leave") {
    confirming.value = "leave";
    return;
  }
  run(async () => {
    await teamStore.leave();
    await auth.fetchMe();
  }, t("team.left"));
}
</script>

<template>
  <section v-if="visible" id="team" aria-labelledby="team-heading" class="mt-14 scroll-mt-24">
    <p class="eyebrow">{{ $t("team.eyebrow") }}</p>
    <h2 id="team-heading" class="font-display mt-2 text-2xl font-bold tracking-tight text-ink">{{ $t("team.title") }}</h2>

    <!-- a colleague -->
    <div v-if="team.role === 'member'" class="card ticks mt-5 p-6">
      <p class="text-sm text-ink-soft">
        {{ $t("team.memberA") }} <strong class="text-ink">{{ team.owner_email }}</strong>. {{ $t("team.memberAccess") }}
        <template v-if="team.valid_until">{{ $t("team.until") }} <span class="font-mono text-ink">{{ team.valid_until }}</span></template>{{ $t("team.memberB") }}
      </p>
      <p v-if="error" role="alert" class="msg-error mt-3">{{ error }}</p>
      <button type="button" class="btn btn-sm mt-4" :class="confirming === 'leave' ? 'btn-danger' : 'btn-ghost'" :disabled="busy" @click="leave">
        {{ confirming === "leave" ? $t("team.leaveAgain") : $t("team.leave") }}
      </button>
    </div>

    <!-- the buyer -->
    <div v-else class="card ticks mt-5 p-6">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <p class="text-sm text-ink-soft">
          <strong class="font-mono text-ink">{{ team.seats_used }} / {{ team.seats }}</strong> {{ $t("team.seatsText") }}{{ team.valid_until ? $t("team.untilParen", { date: team.valid_until }) : "" }}.
        </p>
        <!-- one square per seat: yours, the colleagues', and invitations still waiting -->
        <ul class="flex gap-1.5" :aria-label="$t('team.seatsUsed', { used: team.seats_used, total: team.seats })">
          <li
            v-for="(used, i) in seats"
            :key="i"
            class="h-3.5 w-3.5 rounded-[3px] border transition-colors duration-500"
            :class="used ? 'border-accent bg-accent shadow-[0_0_10px_rgb(var(--glow)/0.55)]' : 'border-rule-strong'"
            :style="{ transitionDelay: `${i * 70}ms` }"
          />
        </ul>
      </div>

      <form ref="formEl" class="mt-5 flex max-w-lg flex-wrap items-end gap-3" @submit.prevent="invite">
        <div class="min-w-[14rem] flex-1">
          <label for="team-email" class="label">{{ $t('team.inviteLabel') }}</label>
          <input
            id="team-email"
            v-model="email"
            type="email"
            class="input mt-1"
            placeholder="name@company.com"
            autocomplete="off"
            :disabled="full || !auth.user?.active"
          />
        </div>
        <button type="submit" class="btn btn-primary" :disabled="busy || full || !email.trim() || !auth.user?.active">
          <SwapText :text="busy ? $t('team.sending') : $t('team.send')" />
        </button>
      </form>
      <p v-if="full" class="hint mt-2">{{ $t('team.full') }}</p>
      <p v-else-if="!auth.user?.active" class="hint mt-2">
        {{ $t("team.inactiveA") }}
        <RouterLink to="/account#plans" class="link">{{ $t("team.plansLink") }}</RouterLink>.
      </p>
      <p v-if="error" role="alert" class="msg-error mt-3">{{ error }}</p>

      <ul v-if="team.members.length || team.invites.length" class="mt-6 divide-y divide-rule border-t border-rule">
        <li v-for="m in team.members" :key="`m${m.id}`" class="flex flex-wrap items-center gap-3 py-3">
          <span class="min-w-0 flex-1 truncate text-sm text-ink">{{ m.email }}</span>
          <span class="badge badge-ok">{{ $t("team.joined") }}</span>
          <button
            type="button"
            class="btn btn-sm"
            :class="confirming === m.id ? 'btn-danger' : 'btn-ghost'"
            :disabled="busy"
            :aria-label="$t('team.removeLabel', { email: m.email })"
            @click="removeMember(m)"
          >
            {{ confirming === m.id ? $t("team.removeAgain") : $t("team.remove") }}
          </button>
        </li>
        <li v-for="i in team.invites" :key="`i${i.id}`" class="flex flex-wrap items-center gap-3 py-3">
          <span class="min-w-0 flex-1 truncate text-sm text-ink-soft">{{ i.email }}</span>
          <span class="badge badge-warn">{{ $t("team.invited") }}</span>
          <button
            type="button"
            class="btn btn-ghost btn-sm"
            :disabled="busy"
            :aria-label="$t('team.cancelInviteLabel', { email: i.email })"
            @click="run(() => teamStore.cancelInvite(i.id), $t('team.inviteCancelled'))"
          >
            {{ $t('team.cancel') }}
          </button>
        </li>
      </ul>
    </div>
  </section>
</template>
