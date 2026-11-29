<script setup lang="ts">
// A channel's history, composer, and the author's own edit and delete (`10` P17). Bodies are escaped text until
// `04` stage 8's renderer lands (P32): Vue's text interpolation never parses markup.
import { computed, onMounted, onUnmounted, ref, watchEffect } from "vue";

import type { Schemas } from "../api/client";
import { at, now } from "../clock";
import { describe } from "../errors";
import { isLost, live } from "../live";
import { call } from "../api/typed";
import { useRouter } from "vue-router";
import { administers, loadServer } from "../stores/servers";
import { session } from "../session";
import {
  codePoints, deletable, edit, editable, EDIT_WINDOW_MS, hasOlder, isLoaded, loadNewest, loadOlder, MAX_CODE_POINTS,
  messagesOf, remove, send, type Message,
} from "../stores/messages";

const props = defineProps<{ channel: Schemas["ChannelView"] }>();

const draft = ref("");
const error = ref<string | null>(null);
const busy = ref(false);
const editing = ref<string | null>(null);
const editDraft = ref("");

const messages = computed(() => messagesOf(props.channel.id));
const me = computed(() => session.account?.id);
const router = useRouter();
const iAdminister = computed(() => administers(props.channel.server_id, me.value));

// Channel management (Q9c; UI-6): offered exactly when the channel's can-manage flag is set.
async function renameChannel(): Promise<void> {
  const name = window.prompt("New channel name", props.channel.name);
  if (!name || name === props.channel.name) return;
  if (await attempt(() => call("patch", "/api/v1/channels/{channel}", { params: { channel: props.channel.id },
    body: { name } }))) await loadServer(props.channel.server_id);
}

async function deleteChannel(): Promise<void> {
  if (!window.confirm(`Delete #${props.channel.name} and every message in it? This can't be undone.`)) return;
  const server = props.channel.server_id;
  if (await attempt(() => call("delete", "/api/v1/channels/{channel}", { params: { channel: props.channel.id } }))) {
    await loadServer(server);
    await router.replace({ name: "server", params: { server } });
  }
}

// Previous versions (MSG-2): server administrators, fetched only on the user's action, since each read is audited.
const versions = ref<{ id: string; items: Schemas["VersionView"][] } | null>(null);

async function showVersions(message: Message): Promise<void> {
  await attempt(async () => {
    const list = await call("get", "/api/v1/messages/{message}/versions", { params: { message: message.id } });
    versions.value = { id: message.id, items: list.versions };
  });
}

/** The author deletes their own; a server administrator deletes another member's server message (MSG-6). */
function canDelete(message: Message): boolean {
  return deletable(message, me.value) || (!message.deleted && iAdminister.value);
}
const length = computed(() => codePoints(draft.value));
const tooLong = computed(() => length.value > MAX_CODE_POINTS);

async function attempt(work: () => Promise<unknown>): Promise<boolean> {
  error.value = null;
  try {
    await work();
    return true;
  } catch (refusal) {
    error.value = describe(refusal); // the draft is kept for a resend (P8)
    return false;
  }
}

// History already in memory is kept when the channel is reopened; only a first visit loads the newest page.
const stream = { kind: "channel" as const, id: props.channel.id };
const lost = computed(() => isLost(stream));

onMounted(() => {
  live.subscribe(stream); // the open channel, with `after` when it has a position (P24)
  if (!isLoaded(props.channel.id)) void attempt(() => loadNewest(props.channel.id));
});
onUnmounted(() => live.unsubscribe(stream));

// P17: the Edit control is hidden from created_at + 24 hours. Re-render at the earliest open window's end.
watchEffect((onCleanup) => {
  const ends = messages.value
    .filter((message) => editable(message, me.value))
    .map((message) => Date.parse(message.created_at) + EDIT_WINDOW_MS)
    .filter((end) => end > now());
  if (ends.length) onCleanup(at(Math.min(...ends)));
});

async function submit(): Promise<void> {
  const body = draft.value;
  if (!body.trim() || tooLong.value || busy.value) return;
  busy.value = true;
  if (await attempt(() => send(props.channel.id, body))) draft.value = "";
  busy.value = false;
}

function startEdit(message: Message): void {
  editing.value = message.id;
  editDraft.value = message.body ?? "";
}

async function saveEdit(message: Message): Promise<void> {
  if (codePoints(editDraft.value) > MAX_CODE_POINTS) return;
  if (await attempt(() => edit(props.channel.id, message.id, editDraft.value))) editing.value = null;
}

async function deleteMessage(message: Message): Promise<void> {
  if (!window.confirm("Delete this message? This can't be undone.")) return;
  await attempt(() => remove(props.channel.id, message.id));
}

function onKey(event: KeyboardEvent): void {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    void submit();
  }
}

function time(iso: string): string {
  return new Date(iso).toLocaleString([], { dateStyle: "short", timeStyle: "short" });
}

function handle(message: Message): string | undefined {
  return message.author.username ? `@${message.author.username}` : undefined; // on hover (Q3c)
}
</script>

<template>
  <section class="channel" :aria-label="`Channel ${channel.name}`">
    <header class="channel-header">
      <h1><span aria-hidden="true">#</span> {{ channel.name }}</h1>
      <span v-if="channel.private" class="tag">private</span>
      <span v-if="channel.can_manage" class="channel-actions">
        <RouterLink v-if="channel.private"
                    :to="{ name: 'channel-access', params: { server: channel.server_id, channel: channel.id } }">
          Access
        </RouterLink>
        <button type="button" class="link" @click="renameChannel">Rename</button>
        <button type="button" class="link" @click="deleteChannel">Delete</button>
      </span>
    </header>

    <p v-if="lost" class="empty" role="status">This channel is no longer available.</p>
    <div v-else class="history" role="log" aria-live="polite">
      <button v-if="hasOlder(channel.id)" type="button" class="secondary older"
              @click="attempt(() => loadOlder(channel.id))">
        Load older messages
      </button>
      <p v-if="isLoaded(channel.id) && messages.length === 0" class="empty">No messages yet. Say hello.</p>
      <article v-for="message in messages" :key="message.id" class="message" :data-id="message.id">
        <header>
          <strong :title="handle(message)">{{ message.author.display_name }}</strong>
          <time class="muted" :datetime="message.created_at">{{ time(message.created_at) }}</time>
          <span v-if="message.edited_at && !message.deleted" class="muted">(edited)</span>
        </header>
        <p v-if="message.deleted" class="placeholder">Message deleted</p>
        <form v-else-if="editing === message.id" class="edit" @submit.prevent="saveEdit(message)">
          <textarea v-model="editDraft" aria-label="Edit message" rows="2" />
          <button type="submit">Save</button>
          <button type="button" class="secondary" @click="editing = null">Cancel</button>
        </form>
        <p v-else class="body">{{ message.body }}</p>
        <ol v-if="versions?.id === message.id" class="versions" aria-label="Previous versions">
          <li v-for="item in versions.items" :key="item.version">
            <span class="muted">Replaced {{ time(item.replaced_at) }}</span>
            <p class="body">{{ item.body }}</p>
          </li>
          <li v-if="!versions.items.length" class="muted">No earlier versions are kept.</li>
        </ol>
        <div v-if="!message.deleted && editing !== message.id" class="actions">
          <button v-if="editable(message, me)" type="button" class="link" @click="startEdit(message)">Edit</button>
          <button v-if="iAdminister && message.edited_at" type="button"
                  class="link" @click="showVersions(message)">Previous versions</button>
          <button v-if="canDelete(message)" type="button" class="link" @click="deleteMessage(message)">
            Delete
          </button>
        </div>
      </article>
    </div>

    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <form v-if="!lost" class="composer" @submit.prevent="submit">
      <textarea
        v-model="draft"
        :aria-label="`Message #${channel.name}`"
        :placeholder="`Message #${channel.name}`"
        rows="2"
        :aria-invalid="tooLong"
        @keydown="onKey"
      />
      <span v-if="length > MAX_CODE_POINTS - 200" class="counter" :class="{ error: tooLong }">
        {{ length }} / {{ MAX_CODE_POINTS }}
      </span>
      <button type="submit" :disabled="busy || tooLong || !draft.trim()">Send</button>
    </form>
  </section>
</template>
