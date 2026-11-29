<script setup lang="ts">
// A channel's or a conversation's history and composer (`10` P17, P19): paging, the "Message deleted" placeholder,
// the author's own edit (hidden at created_at + 24 hours) and delete, a server administrator's deletion and previous
// versions on server messages, and sending. Bodies render through the host renderer (P32; MessageBody).
import { computed, onMounted, ref, watchEffect } from "vue";

import type { Schemas } from "../api/client";
import { ApiError } from "../api/client";
import { call } from "../api/typed";
import { at, now } from "../clock";
import { describe } from "../errors";
import { session } from "../session";
import MessageBody from "./MessageBody.vue";
import {
  codePoints, deletable, edit, editable, EDIT_WINDOW_MS, hasOlder, isLoaded, loadNewest, loadOlder, MAX_CODE_POINTS,
  messagesOf, remove, send, type Message,
} from "../stores/messages";

const props = withDefaults(defineProps<{
  container: string;
  label: string; // the composer's name for the container, e.g. "#general" or "@bob"
  administers?: boolean; // a server administrator of a server message's server (MSG-2, MSG-6); never for a DM
  readOnly?: boolean; // the other participant deleted their account (ADR 0021 Q15d)
  gate?: () => boolean; // false holds the send (the DM notice, R6e); the parent shows why
}>(), { administers: false, readOnly: false, gate: () => true });

const emit = defineEmits<{ refused: [identifier: string | null] }>();

const draft = ref("");
const error = ref<string | null>(null);
const busy = ref(false);
const editing = ref<string | null>(null);
const editDraft = ref("");

const messages = computed(() => messagesOf(props.container));
const me = computed(() => session.account?.id);
const length = computed(() => codePoints(draft.value));
const tooLong = computed(() => length.value > MAX_CODE_POINTS);

async function attempt(work: () => Promise<unknown>): Promise<boolean> {
  error.value = null;
  try {
    await work();
    return true;
  } catch (refusal) {
    error.value = describe(refusal); // the draft is kept for a resend (P8)
    emit("refused", refusal instanceof ApiError ? refusal.domainError : null);
    return false;
  }
}

onMounted(() => {
  if (!isLoaded(props.container)) void attempt(() => loadNewest(props.container));
});

// P17: the Edit control is hidden from created_at + 24 hours. Re-render at the earliest open window's end.
watchEffect((onCleanup) => {
  const ends = messages.value
    .filter((message) => editable(message, me.value))
    .map((message) => Date.parse(message.created_at) + EDIT_WINDOW_MS)
    .filter((end) => end > now());
  if (ends.length) onCleanup(at(Math.min(...ends)));
});

/** Send the draft; a gate that says no keeps the draft and sends nothing. */
async function submit(): Promise<void> {
  const body = draft.value;
  if (!body.trim() || tooLong.value || busy.value || props.readOnly || !props.gate()) return;
  busy.value = true;
  if (await attempt(() => send(props.container, body))) draft.value = "";
  busy.value = false;
}

defineExpose({ submit });

function startEdit(message: Message): void {
  editing.value = message.id;
  editDraft.value = message.body ?? "";
}

async function saveEdit(message: Message): Promise<void> {
  if (codePoints(editDraft.value) > MAX_CODE_POINTS) return;
  if (await attempt(() => edit(props.container, message.id, editDraft.value))) editing.value = null;
}

/** The author deletes their own; a server administrator deletes another member's server message (MSG-6). */
function canDelete(message: Message): boolean {
  return deletable(message, me.value) || (!message.deleted && props.administers);
}

async function deleteMessage(message: Message): Promise<void> {
  if (!window.confirm("Delete this message? This can't be undone.")) return;
  await attempt(() => remove(props.container, message.id));
}

// Previous versions (MSG-2): server administrators, fetched only on the user's action, since each read is audited.
const versions = ref<{ id: string; items: Schemas["VersionView"][] } | null>(null);

async function showVersions(message: Message): Promise<void> {
  await attempt(async () => {
    const list = await call("get", "/api/v1/messages/{message}/versions", { params: { message: message.id } });
    versions.value = { id: message.id, items: list.versions };
  });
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
  return message.author.username ? `@${message.author.username}` : undefined; // on hover and focus (Q3c; P34)
}
</script>

<template>
  <div class="history" role="log" aria-live="polite">
    <button v-if="hasOlder(container)" type="button" class="secondary older"
            @click="attempt(() => loadOlder(container))">
      Load older messages
    </button>
    <p v-if="isLoaded(container) && messages.length === 0" class="empty">No messages yet. Say hello.</p>
    <article v-for="message in messages" :key="message.id" class="message" :data-id="message.id">
      <header>
        <!-- The @username shows on hover and on keyboard focus (Q3c; P34), and is always read by a screen reader. -->
        <strong class="author" :tabindex="handle(message) ? 0 : undefined">{{ message.author.display_name }}{{
          handle(message) ? " " : "" }}<span v-if="handle(message)" class="handle muted">{{
            handle(message) }}</span></strong>
        <time class="muted" :datetime="message.created_at">{{ time(message.created_at) }}</time>
        <span v-if="message.edited_at && !message.deleted" class="muted">(edited)</span>
      </header>
      <p v-if="message.deleted" class="placeholder">Message deleted</p>
      <form v-else-if="editing === message.id" class="edit" @submit.prevent="saveEdit(message)">
        <textarea v-model="editDraft" aria-label="Edit message" rows="2" />
        <button type="submit">Save</button>
        <button type="button" class="secondary" @click="editing = null">Cancel</button>
      </form>
      <MessageBody v-else :source="message.body ?? ''" />
      <ol v-if="versions?.id === message.id" class="versions" aria-label="Previous versions">
        <li v-for="item in versions.items" :key="item.version">
          <span class="muted">Replaced {{ time(item.replaced_at) }}</span>
          <MessageBody :source="item.body" />
        </li>
        <li v-if="!versions.items.length" class="muted">No earlier versions are kept.</li>
      </ol>
      <div v-if="!message.deleted && editing !== message.id" class="actions">
        <button v-if="editable(message, me) && !readOnly" type="button" class="link" @click="startEdit(message)">
          Edit
        </button>
        <button v-if="administers && message.edited_at" type="button" class="link" @click="showVersions(message)">
          Previous versions
        </button>
        <button v-if="canDelete(message)" type="button" class="link" @click="deleteMessage(message)">Delete</button>
      </div>
    </article>
  </div>

  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="readOnly" class="empty read-only" role="status">
    The other account was deleted, so this conversation is read-only. You can still delete your own messages.
  </p>
  <form v-else class="composer" @submit.prevent="submit">
    <textarea
      v-model="draft"
      :aria-label="`Message ${label}`"
      :placeholder="`Message ${label}`"
      rows="2"
      :aria-invalid="tooLong"
      :aria-describedby="length > MAX_CODE_POINTS - 200 ? `counter-${container}` : undefined"
      @keydown="onKey"
    />
    <span v-if="length > MAX_CODE_POINTS - 200" :id="`counter-${container}`" class="counter"
          :class="{ error: tooLong }">
      {{ length }} / {{ MAX_CODE_POINTS }}
    </span>
    <button type="submit" :disabled="busy || tooLong || !draft.trim()">Send</button>
  </form>
</template>
