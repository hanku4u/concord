<script setup lang="ts">
// The signed-in shell (`10` P3, P15; UI-3): the server rail, the channel list, the main pane, and the member list.
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { describe } from "../errors";
import { session, signOut } from "../session";
import { loadServer, loadServers, servers } from "../stores/servers";
import ChannelPane from "./ChannelPane.vue";
import CreateServer from "./CreateServer.vue";

const route = useRoute();
const router = useRouter();
const error = ref<string | null>(null);

const serverId = computed(() => (route.params.server as string | undefined) ?? null);
const channelId = computed(() => (route.params.channel as string | undefined) ?? null);
const detail = computed(() => (serverId.value ? servers.details[serverId.value] : undefined));
const channels = computed(() => (serverId.value ? servers.channels[serverId.value] ?? [] : []));
const channel = computed(() => channels.value.find((c) => c.id === channelId.value));

function initials(name: string): string {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => Array.from(w)[0]?.toUpperCase()).join("");
}

async function show<T>(work: () => Promise<T>): Promise<T | undefined> {
  try {
    error.value = null;
    return await work();
  } catch (refusal) {
    error.value = describe(refusal);
    return undefined;
  }
}

void show(loadServers);

watch(
  serverId,
  async (id) => {
    if (!id) return;
    await show(() => loadServer(id));
    // A server opens on its first channel, in the order returned (Q9a).
    const first = servers.channels[id]?.[0];
    if (!channelId.value && first && serverId.value === id) {
      await router.replace({ name: "channel", params: { server: id, channel: first.id } });
    }
  },
  { immediate: true },
);

async function leave(): Promise<void> {
  await signOut();
  await router.replace({ name: "sign-in" });
}
</script>

<template>
  <div class="shell">
    <nav class="rail" aria-label="Servers">
      <RouterLink
        v-for="server in servers.list"
        :key="server.id"
        class="rail-item"
        :class="{ active: server.id === serverId }"
        :to="{ name: 'server', params: { server: server.id } }"
        :title="server.name"
        :aria-label="server.name"
      >
        {{ initials(server.name) }}
      </RouterLink>
      <RouterLink
        v-if="session.instanceAdministrator"
        class="rail-item add"
        :to="{ name: 'new-server' }"
        title="Create a server"
        aria-label="Create a server"
      >+</RouterLink>
    </nav>

    <aside class="list" aria-label="Channels">
      <template v-if="detail">
        <h2 class="list-title">{{ detail.name }}</h2>
        <ul class="channels">
          <li v-for="item in channels" :key="item.id">
            <RouterLink
              :to="{ name: 'channel', params: { server: detail.id, channel: item.id } }"
              :class="{ active: item.id === channelId }"
            >
              <span aria-hidden="true">#</span> {{ item.name }}
              <span v-if="item.private" class="tag">private</span>
            </RouterLink>
          </li>
        </ul>
      </template>
      <p v-else-if="servers.loaded && servers.list.length === 0" class="empty">
        {{ session.instanceAdministrator ? "No servers yet. Create one with +." : "You aren't in any server yet." }}
      </p>
    </aside>

    <main class="pane">
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <CreateServer v-if="route.name === 'new-server'" />
      <ChannelPane v-else-if="channel" :key="channel.id" :channel="channel" />
      <p v-else class="empty">Signed in as {{ session.account?.display_name }}. Pick a server.</p>
    </main>

    <aside v-if="detail" class="members" aria-label="Members">
      <h2 class="list-title">Members</h2>
      <ul>
        <li v-for="member in detail.roster" :key="member.account_id">
          <span>{{ member.display_name }}</span>
          <span class="muted">@{{ member.username }}</span>
          <span v-if="member.position === 'administrator'" class="tag">Administrator</span>
          <!-- A member instance administrator is a server administrator without the position (ADM-3, ADM-6). -->
          <span v-else-if="member.server_administrator" class="tag">admin</span>
        </li>
      </ul>
    </aside>

    <header class="account">
      <span title="Your account">{{ session.account?.display_name }}
        <span class="muted">@{{ session.account?.username }}</span></span>
      <button type="button" class="secondary" @click="leave">Sign out</button>
    </header>
  </div>
</template>
