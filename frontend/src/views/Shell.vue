<script setup lang="ts">
// The signed-in shell (`10` P3, P15; UI-3): the server rail, the channel list, the main pane, and the member list.
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { describe } from "../errors";
import { isLost, live } from "../live";
import { session, signOut } from "../session";
import { call } from "../api/typed";
import { conversations, loadConversations, startConversation } from "../stores/conversations";
import { administers, loadServer, loadServers, servers } from "../stores/servers";
import ChannelPane from "./ChannelPane.vue";
import ChannelAccess from "./ChannelAccess.vue";
import ConversationPane from "./ConversationPane.vue";
import CreateChannel from "./CreateChannel.vue";
import CreateServer from "./CreateServer.vue";
import InvitePanel from "./InvitePanel.vue";
import ServerSettings from "./ServerSettings.vue";
import Settings from "./Settings.vue";
import AccountSessions from "./admin/AccountSessions.vue";
import AdminHome from "./admin/AdminHome.vue";
import AuditRecords from "./admin/AuditRecords.vue";
import Recovery from "./admin/Recovery.vue";
import ViewDirectMessage from "./admin/ViewDirectMessage.vue";

const route = useRoute();
const router = useRouter();
const error = ref<string | null>(null);

const serverId = computed(() => (route.params.server as string | undefined) ?? null);
const inDms = computed(() => route.name === "dms" || route.name === "dm");
const conversationId = computed(() => (route.params.conversation as string | undefined) ?? null);
const newPeer = ref("");

watch(inDms, (open) => {
  if (open && !conversations.loaded) void show(loadConversations);
}, { immediate: true });

/** Start or open a conversation by username (Q2a, Q12b); `NotFound` and `rate_limited` are shown. */
async function startDm(): Promise<void> {
  const username = newPeer.value.trim();
  if (!username) return;
  const view = await show(() => startConversation(username));
  if (view) {
    newPeer.value = "";
    await router.push({ name: "dm", params: { conversation: view.id } });
  }
}

function lastActive(iso: string): string {
  return new Date(iso).toLocaleString([], { dateStyle: "short", timeStyle: "short" });
}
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

// P24: follow the control stream of every listed server; a server that leaves the list is let go, and the view
// leaves it too.
const followed = new Set<string>();
watch(
  () => servers.list.map((s) => s.id),
  (ids) => {
    for (const id of ids) if (!followed.has(id)) live.subscribe({ kind: "server", id });
    for (const id of followed) if (!ids.includes(id)) live.unsubscribe({ kind: "server", id });
    followed.clear();
    ids.forEach((id) => followed.add(id));
    if (servers.loaded && serverId.value && !ids.includes(serverId.value)) void router.replace({ name: "home" });
  },
);

watch(
  serverId,
  async (id) => {
    if (!id) return;
    await show(() => loadServer(id));
    // A server opens on its first channel, in the order returned (Q9a).
    const first = servers.channels[id]?.[0];
    if (route.name === "server" && first && serverId.value === id) { // a bare server route only
      await router.replace({ name: "channel", params: { server: id, channel: first.id } });
    }
  },
  { immediate: true },
);

const iAdminister = computed(() => !!serverId.value && administers(serverId.value, session.account?.id));

/** A roster action after a confirmation step (R2a, R2b, ADM-12); refusals are shown (ADM-9, R6f). */
async function rosterAction(question: string, work: () => Promise<unknown>): Promise<void> {
  if (!window.confirm(question)) return;
  await show(work);
  if (serverId.value) await show(() => loadServer(serverId.value!));
}

function appoint(account: string, name: string): Promise<void> {
  const server = serverId.value!;
  return rosterAction(`Make ${name} an administrator of this server?`, () =>
    call("post", "/api/v1/servers/{server}/administrators", { params: { server }, body: { account } }));
}

function demote(account: string, name: string): Promise<void> {
  const server = serverId.value!;
  const self = account === session.account?.id; // self-demotion is allowed (R6g)
  return rosterAction(self ? "Step down as an administrator of this server?" : `Remove ${name} as an administrator?`,
    () => call("delete", "/api/v1/servers/{server}/administrators/{account}", { params: { server, account } }));
}

function removeMember(account: string, name: string): Promise<void> {
  const server = serverId.value!;
  return rosterAction(`Remove ${name} from this server?`, () =>
    call("delete", "/api/v1/servers/{server}/members/{account}", { params: { server, account } }));
}

/** Leave the server (ADM-9: `ServerRequiresAdministrator` when the last administrator would go). */
async function leaveServer(): Promise<void> {
  const id = serverId.value;
  if (!id || !window.confirm(`Leave ${detail.value?.name ?? "this server"}?`)) return;
  const left = await show(() => call("delete", "/api/v1/servers/{server}/membership", { params: { server: id } }));
  if (left === undefined && error.value) return;
  delete servers.details[id];
  await show(loadServers);
  await router.replace({ name: "home" });
}

async function leave(): Promise<void> {
  await signOut();
  await router.replace({ name: "sign-in" });
}
</script>

<template>
  <div class="shell">
    <nav class="rail" aria-label="Servers and direct messages">
      <RouterLink class="rail-item dm-entry" :class="{ active: inDms }" :to="{ name: 'dms' }"
                  title="Direct messages" aria-label="Direct messages">DM</RouterLink>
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

    <aside class="list" :aria-label="inDms ? 'Conversations' : 'Channels'">
      <template v-if="inDms">
        <h2 class="list-title">Direct messages</h2>
        <form class="copy-row new-dm" @submit.prevent="startDm">
          <input v-model="newPeer" name="peer" placeholder="Username" aria-label="Start a conversation with" />
          <button type="submit" class="secondary">Start</button>
        </form>
        <ul class="channels conversations">
          <li v-for="item in conversations.list" :key="item.id">
            <RouterLink :to="{ name: 'dm', params: { conversation: item.id } }"
                        :class="{ active: item.id === conversationId }">
              {{ item.peer.display_name }}
              <span v-if="item.peer.username" class="muted">@{{ item.peer.username }}</span>
              <span class="muted when">{{ lastActive(item.last_activity_at) }}</span>
            </RouterLink>
          </li>
        </ul>
        <p v-if="conversations.loaded && !conversations.list.length" class="empty">No conversations yet.</p>
      </template>
      <template v-else-if="detail">
        <h2 class="list-title">{{ detail.name }}</h2>
        <nav class="server-actions" aria-label="Server actions">
          <RouterLink :to="{ name: 'invite', params: { server: detail.id } }">Invite people</RouterLink>
          <RouterLink :to="{ name: 'new-channel', params: { server: detail.id } }">Create channel</RouterLink>
          <RouterLink v-if="iAdminister" :to="{ name: 'server-settings', params: { server: detail.id } }">
            Server settings
          </RouterLink>
          <button type="button" class="link" @click="leaveServer">Leave server</button>
        </nav>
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
      <ConversationPane v-else-if="route.name === 'dm' && conversationId" :key="conversationId"
                        :conversation="conversationId" />
      <p v-else-if="route.name === 'dms'" class="empty">Pick a conversation, or start one by username.</p>
      <Settings v-else-if="route.name === 'settings'" />
      <AdminHome v-else-if="route.name === 'admin'" />
      <Recovery v-else-if="route.name === 'admin-recovery'" />
      <AccountSessions v-else-if="route.name === 'admin-sessions'" />
      <AuditRecords v-else-if="route.name === 'admin-audit'" />
      <ViewDirectMessage v-else-if="route.name === 'admin-dm'" />
      <InvitePanel v-else-if="route.name === 'invite' && detail" :key="detail.id" :server="detail.id"
                   :name="detail.name" />
      <CreateChannel v-else-if="route.name === 'new-channel' && detail" :server="detail.id" />
      <ServerSettings v-else-if="route.name === 'server-settings' && detail && iAdminister" :key="detail.id"
                      :server="detail.id" />
      <ChannelAccess v-else-if="route.name === 'channel-access' && channel?.private && channel.can_manage"
                     :key="channel.id" :channel="channel" />
      <ChannelPane v-else-if="channel" :key="channel.id" :channel="channel" />
      <!-- P29: a channel lost while open may also have left the list; the notice stays either way. -->
      <p v-else-if="channelId && isLost({ kind: 'channel', id: channelId })" class="empty" role="status">
        This channel is no longer available.
      </p>
      <p v-else class="empty">Signed in as {{ session.account?.display_name }}. Pick a server.</p>
    </main>

    <aside v-if="detail && !inDms" class="members" aria-label="Members">
      <h2 class="list-title">Members</h2>
      <ul>
        <li v-for="member in detail.roster" :key="member.account_id">
          <span>{{ member.display_name }}</span>
          <span class="muted">@{{ member.username }}</span>
          <span v-if="member.position === 'administrator'" class="tag">Administrator</span>
          <!-- A member instance administrator is a server administrator without the position (ADM-3, ADM-6). -->
          <span v-else-if="member.server_administrator" class="tag">admin</span>
          <span v-if="iAdminister" class="member-actions">
            <button v-if="member.position !== 'administrator'" type="button" class="link"
                    @click="appoint(member.account_id, member.display_name)">Make admin</button>
            <button v-else type="button" class="link" @click="demote(member.account_id, member.display_name)">
              {{ member.account_id === session.account?.id ? "Step down" : "Remove admin" }}
            </button>
            <button v-if="member.account_id !== session.account?.id" type="button" class="link"
                    @click="removeMember(member.account_id, member.display_name)">Remove</button>
          </span>
        </li>
      </ul>
    </aside>

    <header class="account">
      <span title="Your account">{{ session.account?.display_name }}
        <span class="muted">@{{ session.account?.username }}</span></span>
      <span class="account-actions">
        <RouterLink :to="{ name: 'settings' }" class="settings-link" title="Account settings">Settings</RouterLink>
        <RouterLink v-if="session.instanceAdministrator" :to="{ name: 'admin' }" class="settings-link"
                    title="Instance administration">Admin</RouterLink>
        <button type="button" class="secondary" @click="leave">Sign out</button>
      </span>
    </header>
  </div>
</template>
