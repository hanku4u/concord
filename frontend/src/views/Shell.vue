<script setup lang="ts">
// The signed-in shell (`10` P3, UI-3): the server rail, the list region, the main pane, and the account menu. Stage 2
// fills the server rail, list, and main pane.
import { useRouter } from "vue-router";

import { session, signOut } from "../session";

const router = useRouter();

async function leave(): Promise<void> {
  await signOut();
  await router.replace({ name: "sign-in" });
}
</script>

<template>
  <div class="shell">
    <nav class="rail" aria-label="Servers"></nav>
    <aside class="list" aria-label="Channels"></aside>
    <main class="pane">
      <p class="empty">Signed in as {{ session.account?.display_name }}.</p>
    </main>
    <header class="account">
      <span>{{ session.account?.username }}</span>
      <button type="button" class="secondary" @click="leave">Sign out</button>
    </header>
  </div>
</template>
