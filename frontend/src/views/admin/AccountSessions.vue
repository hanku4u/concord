<script setup lang="ts">
// An account's sessions (`10` P20; ADR 0020 A19a–c; AUTH-12): named by exact username (UI-7), listed with the same
// fields as one's own, and ended one or all after a confirmation step. Each ending is audited by the server.
import { ref } from "vue";

import type { Schemas } from "../../api/client";
import { call } from "../../api/typed";
import { describe, FORBIDDEN } from "../../errors";
import { session } from "../../session";

const username = ref("");
const account = ref<Schemas["Account"] | null>(null);
const sessions = ref<Schemas["SessionSummary"][]>([]);
const error = ref<string | null>(null);

async function find(): Promise<void> {
  error.value = null;
  account.value = null;
  if (!session.instanceAdministrator) { // UI-1 says no: spend no resolution (UI-7) on a request that would be refused
    error.value = FORBIDDEN;
    return;
  }
  try {
    const found = await call("get", "/api/v1/accounts/by-username/{username}",
      { params: { username: username.value.trim() } });
    sessions.value = (await call("get", "/api/v1/accounts/{account}/sessions",
      { params: { account: found.id } })).sessions;
    account.value = found;
  } catch (refusal) {
    error.value = describe(refusal);
  }
}

async function end(item?: Schemas["SessionSummary"]): Promise<void> {
  if (!account.value) return;
  const who = `@${account.value.username}`;
  if (!window.confirm(item ? `End this session of ${who}?` : `End every session of ${who}?`)) return;
  try {
    if (item) {
      await call("delete", "/api/v1/accounts/{account}/sessions/{session}",
        { params: { account: account.value.id, session: item.id } });
    } else {
      await call("delete", "/api/v1/accounts/{account}/sessions", { params: { account: account.value.id } });
    }
    sessions.value = (await call("get", "/api/v1/accounts/{account}/sessions",
      { params: { account: account.value.id } })).sessions;
  } catch (refusal) {
    error.value = describe(refusal);
  }
}

function when(iso: string): string {
  return new Date(iso).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
}
</script>

<template>
  <section class="settings" aria-labelledby="account-sessions-title">
    <h1 id="account-sessions-title">Account sessions</h1>
    <form class="panel copy-row" @submit.prevent="find">
      <input v-model="username" name="username" placeholder="Exact username" aria-label="Username" required />
      <button type="submit">Find</button>
    </form>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <section v-if="account" class="panel" aria-labelledby="found-title">
      <h2 id="found-title">{{ account.display_name }} <span class="muted">@{{ account.username }}</span></h2>
      <p v-if="!sessions.length" class="muted">No active sessions.</p>
      <ul class="sessions">
        <li v-for="item in sessions" :key="item.id">
          <div>
            <strong>{{ item.client }}</strong>
            <div class="muted">Signed in {{ when(item.created_at) }} · last used {{ when(item.last_used_at) }}</div>
          </div>
          <button type="button" class="secondary" @click="end(item)">End</button>
        </li>
      </ul>
      <button v-if="sessions.length" type="button" class="danger" @click="end()">End every session</button>
    </section>
  </section>
</template>
