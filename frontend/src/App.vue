<script setup lang="ts">
// The host application (`10` P1). Bootstrap reads the session before any view shows (P4), and every later change
// of phase (a session end from any source, P9) moves the view with it.
import { watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { notices } from "./notices";
import "./realtime"; // the per-stream event handlers (P26)
import { session } from "./session";

const router = useRouter();
const route = useRoute();
watch(
  () => session.phase,
  (phase) => {
    if (phase === "signed-out" && route.name !== "sign-in" && route.name !== "register" && route.name !== "join") {
      void router.replace({ name: "sign-in" });
    }
    if (phase === "restricted" && route.name !== "restricted") void router.replace({ name: "restricted" });
    // A full session leaves only the signed-out and restricted pages; any other route stays where it is.
    if (phase === "ready" && (route.name === "sign-in" || route.name === "register" || route.name === "restricted")) {
      void router.replace({ name: "home" });
    }
  },
);
</script>

<template>
  <div v-if="notices.unavailable" class="banner" role="alert">Concord is temporarily unavailable.</div>
  <p v-if="session.phase === 'loading'" class="centered" role="status">Loading…</p>
  <RouterView v-else />
</template>
