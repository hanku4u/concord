<script setup lang="ts">
// Viewing a DM as an instance administrator (`10` P20; ADR 0020 R6b; DM-2): the two accounts are named by exact
// username (UI-7) and read only on an explicit request, because every attempt is audited; previous versions too
// (MSG-2). There is no listing or search of conversations.
import { ref } from "vue";

import type { Schemas } from "../../api/client";
import { call } from "../../api/typed";
import { ApiError } from "../../api/client";
import { describe, FORBIDDEN } from "../../errors";
import { session } from "../../session";
import MessageBody from "../MessageBody.vue";

const first = ref("");
const second = ref("");
const view = ref<Schemas["AdminConversationView"] | null>(null);
const versions = ref<{ id: string; items: Schemas["VersionView"][] } | null>(null);
const error = ref<string | null>(null);

async function open(): Promise<void> {
  error.value = null;
  view.value = null;
  versions.value = null;
  if (!session.instanceAdministrator) { // UI-1 says no: spend no resolution (UI-7) on a request that would be refused
    error.value = FORBIDDEN;
    return;
  }
  try {
    const resolve = async (username: string) => {
      try {
        return await call("get", "/api/v1/accounts/by-username/{username}", { params: { username: username.trim() } });
      } catch (refusal) {
        if (refusal instanceof ApiError && refusal.domainError === "NotFound") {
          throw new Error(`There's no account named @${username.trim()}.`);
        }
        throw refusal;
      }
    };
    const a = await resolve(first.value);
    const b = await resolve(second.value);
    view.value = await call("get", "/api/v1/admin/direct-messages", { query: { accounts: `${a.id},${b.id}` } });
  } catch (refusal) {
    error.value = refusal instanceof ApiError ? describe(refusal) : (refusal as Error).message;
  }
}

async function showVersions(message: string): Promise<void> {
  try {
    const list = await call("get", "/api/v1/messages/{message}/versions", { params: { message } });
    versions.value = { id: message, items: list.versions };
  } catch (refusal) {
    error.value = describe(refusal);
  }
}

function when(iso: string): string {
  return new Date(iso).toLocaleString([], { dateStyle: "short", timeStyle: "short" });
}
</script>

<template>
  <section class="settings" aria-labelledby="admin-dm-title">
    <h1 id="admin-dm-title">View a direct message</h1>
    <p class="muted">
      Every view is recorded, including one that finds no conversation. The newest page of messages is shown.
    </p>
    <form class="panel" @submit.prevent="open">
      <label>First username <input v-model="first" name="first" required /></label>
      <label>Second username <input v-model="second" name="second" required /></label>
      <button type="submit">View</button>
    </form>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <section v-if="view" class="panel" aria-label="Conversation">
      <h2>{{ view.participants.map((p) => p.display_name).join(" and ") }}</h2>
      <p v-if="!view.messages.length" class="muted">No messages.</p>
      <article v-for="message in [...view.messages].reverse()" :key="message.id" class="message"
               :data-id="message.id">
        <header>
          <strong>{{ message.author.display_name }}</strong>
          <time class="muted" :datetime="message.created_at">{{ when(message.created_at) }}</time>
          <span v-if="message.edited_at && !message.deleted" class="muted">(edited)</span>
        </header>
        <p v-if="message.deleted" class="placeholder">Message deleted</p>
        <MessageBody v-else :source="message.body ?? ''" />
        <button v-if="message.edited_at && !message.deleted" type="button" class="link"
                @click="showVersions(message.id)">Previous versions</button>
        <ol v-if="versions?.id === message.id" class="versions" aria-label="Previous versions">
          <li v-for="item in versions.items" :key="item.version">
            <span class="muted">Replaced {{ when(item.replaced_at) }}</span>
            <MessageBody :source="item.body" />
          </li>
          <li v-if="!versions.items.length" class="muted">No earlier versions are kept.</li>
        </ol>
      </article>
    </section>
  </section>
</template>
