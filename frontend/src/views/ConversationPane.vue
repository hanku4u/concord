<script setup lang="ts">
// A direct-message conversation (`10` P19; DM-1, DM-2). The R6e notice is in the header, permanently. Until the
// account has acknowledged it, a first send shows the notice instead: the message goes only after acknowledgement,
// and cancelling keeps the draft. A read-only conversation (ADR 0021 Q15d) disables the composer. No tag suggestions
// appear in a DM composer (AGT-3).
import { computed, onMounted, onUnmounted, ref } from "vue";

import type { Schemas } from "../api/client";
import { call } from "../api/typed";
import { useDialog } from "../dialog";
import { describe } from "../errors";
import { live } from "../live";
import { refreshSession, session } from "../session";
import { readConversation } from "../stores/conversations";
import { registerContainer } from "../stores/messages";
import MessageList from "./MessageList.vue";

const NOTICE = "Instance administrators can read direct messages. Each access is recorded."; // ADR 0020 R6e

const props = defineProps<{ conversation: string }>();
const view = ref<Schemas["ConversationView"] | null>(null);
const error = ref<string | null>(null);
const asking = ref(false);
const list = ref<InstanceType<typeof MessageList> | null>(null);
const dialog = ref<HTMLElement | null>(null);
useDialog(dialog, asking, () => { asking.value = false; }); // P34: focus in, trapped, returned to the composer

const peer = computed(() => view.value?.peer);
const label = computed(() => (peer.value?.username ? `@${peer.value.username}` : peer.value?.display_name ?? ""));

/** Held while the notice is unacknowledged (R6e): the parent shows it and sends after acknowledgement. */
function gate(): boolean {
  if (session.dmNoticeAcknowledged) return true;
  asking.value = true;
  return false;
}

async function acknowledge(): Promise<void> {
  error.value = null;
  try {
    await call("post", "/api/v1/account/notice-acknowledgements");
    await refreshSession();
    asking.value = false;
    await list.value?.submit(); // the held message now goes
  } catch (refusal) {
    error.value = describe(refusal);
  }
}

function refused(identifier: string | null): void {
  if (identifier === "DirectMessageNoticeNotAcknowledged") asking.value = true; // re-show the notice
}

// Subscribe synchronously while the pane is open (P24), so a pane closed before its first read resolves never leaves
// a subscription behind; the container is registered first, so live fetches use the conversation paths.
const stream = { kind: "conversation" as const, id: props.conversation };
registerContainer(props.conversation, "conversation");
onMounted(async () => {
  live.subscribe(stream);
  try {
    view.value = await readConversation(props.conversation);
  } catch (refusal) {
    error.value = describe(refusal);
  }
});
onUnmounted(() => live.unsubscribe(stream));
</script>

<template>
  <section class="channel conversation" :aria-label="`Direct messages with ${label}`">
    <header class="channel-header conversation-header">
      <h1 v-if="peer">{{ peer.display_name }} <span v-if="peer.username" class="muted">@{{ peer.username }}</span></h1>
      <p class="notice dm-notice">{{ NOTICE }}</p>
    </header>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <div v-if="asking" ref="dialog" class="panel dm-gate" role="dialog" aria-modal="true"
         aria-labelledby="dm-gate-title" aria-describedby="dm-gate-notice">
      <h2 id="dm-gate-title">Before your first direct message</h2>
      <p id="dm-gate-notice">{{ NOTICE }}</p>
      <span class="copy-row">
        <button type="button" @click="acknowledge">I understand, send it</button>
        <button type="button" class="secondary" @click="asking = false">Cancel</button>
      </span>
    </div>
    <MessageList v-if="view" ref="list" :container="view.id" :label="label" :read-only="view.read_only"
                 :gate="gate" @refused="refused" />
  </section>
</template>
