<script setup lang="ts">
// Invitation acceptance at `/join#<code>` (`10` P13; ADR 0020 Q7d). `invite.ts` took the code from the fragment before
// the router existed; this page receives it once and keeps it in memory only. It never enters a path, query, history
// entry, storage, log, or console message (SRV-13; `01` T64). A signed-out visitor signs in or registers here,
// without a reload, and the invitation is then accepted with the code in the request body.
import { onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";

import { call } from "../api/typed";
import { ApiError } from "../api/client";
import { describe } from "../errors";
import { takeInvitation } from "../invite";
import { session } from "../session";
import { loadServers } from "../stores/servers";
import Register from "./Register.vue";
import SignIn from "./SignIn.vue";

const router = useRouter();
const code = ref<string | null>(takeInvitation());
const joined = ref(false);
const error = ref<string | null>(null);
const mode = ref<"sign-in" | "register">("sign-in");
const busy = ref(false);

async function accept(): Promise<void> {
  if (!code.value || busy.value || session.phase !== "ready") return;
  busy.value = true;
  error.value = null;
  try {
    const accepted = await call("post", "/api/v1/invitation-acceptances", { body: { code: code.value } });
    code.value = null; // used: forget it
    joined.value = true;
    await loadServers();
    await router.replace({ name: "server", params: { server: accepted.server_id } });
  } catch (refusal) {
    error.value = describe(refusal); // by identifier (P13); the code itself is never shown
    // A refused code is dead, except after a rate limit, when the visitor may retry the same link.
    if (!(refusal instanceof ApiError && refusal.category === "rate_limited")) code.value = null;
  } finally {
    busy.value = false;
  }
}

onMounted(() => void accept());

// After an in-page sign-in or registration, accept straight away.
watch(() => session.phase, (phase) => {
  if (phase === "ready") void accept();
});
</script>

<template>
  <main class="centered">
    <section class="card join" aria-labelledby="join-title">
      <h1 id="join-title">Join a server</h1>
      <p v-if="joined" role="status">Joining…</p>
      <template v-else-if="!code && !error">
        <p>This invitation link is missing its code. Ask for a new link.</p>
      </template>
      <template v-else-if="session.phase === 'ready'">
        <p v-if="busy" role="status">Joining…</p>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
        <RouterLink v-if="error" :to="{ name: 'home' }">Go to your servers</RouterLink>
      </template>
      <template v-else>
        <p>Sign in or create an account to accept this invitation.</p>
        <SignIn v-if="mode === 'sign-in'" embedded />
        <Register v-else embedded />
        <button type="button" class="link" @click="mode = mode === 'sign-in' ? 'register' : 'sign-in'">
          {{ mode === "sign-in" ? "Create an account instead" : "Sign in instead" }}
        </button>
      </template>
    </section>
  </main>
</template>
