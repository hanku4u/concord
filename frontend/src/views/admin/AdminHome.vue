<script setup lang="ts">
// Instance administration (`10` P20; ADR 0020 R6b). Offered only when UI-1's flag is set; each page still shows the
// backend's refusal on a direct visit.
import { session } from "../../session";
</script>

<template>
  <section class="settings" aria-labelledby="admin-title">
    <h1 id="admin-title">Instance administration</h1>
    <p v-if="!session.instanceAdministrator" class="muted">
      These pages are for instance administrators. Opening one shows the server's refusal.
    </p>
    <nav class="panel admin-links" aria-label="Administration pages">
      <RouterLink :to="{ name: 'admin-recovery' }">Servers needing recovery</RouterLink>
      <RouterLink :to="{ name: 'admin-sessions' }">Account sessions</RouterLink>
      <RouterLink :to="{ name: 'admin-audit' }">Audit records</RouterLink>
      <RouterLink :to="{ name: 'admin-dm' }">View a direct message</RouterLink>
    </nav>
    <p class="muted">Agent run records arrive with the agents feature.</p>
  </section>
</template>
