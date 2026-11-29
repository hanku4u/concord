<script setup lang="ts">
// A channel's header and its history and composer (`10` P15, P17). Management follows the channel's can-manage flag
// (Q9c; UI-6); a server administrator deletes other members' messages and reads previous versions (MSG-2, MSG-6).
import { computed, onMounted, onUnmounted, ref } from "vue";
import { useRouter } from "vue-router";

import type { Schemas } from "../api/client";
import { call } from "../api/typed";
import { describe } from "../errors";
import { isLost, live } from "../live";
import { session } from "../session";
import { administers, loadServer } from "../stores/servers";
import MessageList from "./MessageList.vue";

const props = defineProps<{ channel: Schemas["ChannelView"] }>();
const router = useRouter();
const error = ref<string | null>(null);
const iAdminister = computed(() => administers(props.channel.server_id, session.account?.id));

async function attempt(work: () => Promise<unknown>): Promise<boolean> {
  error.value = null;
  try {
    await work();
    return true;
  } catch (refusal) {
    error.value = describe(refusal);
    return false;
  }
}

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

// The open channel's stream, with `after` when it has a position (P24); lost access shows a notice (P29).
const stream = { kind: "channel" as const, id: props.channel.id };
const lost = computed(() => isLost(stream));
onMounted(() => live.subscribe(stream));
onUnmounted(() => live.unsubscribe(stream));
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
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="lost" class="empty" role="status">This channel is no longer available.</p>
    <MessageList v-else :container="channel.id" :label="`#${channel.name}`" :administers="iAdminister" />
  </section>
</template>
