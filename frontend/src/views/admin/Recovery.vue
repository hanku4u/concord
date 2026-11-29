<script setup lang="ts">
// Servers needing recovery (`10` P20; ADM-11, ADM-14, ADM-15): names and members only, no content. The administrator
// picks a member to make Administrator, or joins themselves (ADM-15a).
import { onMounted, ref } from "vue";

import type { Schemas } from "../../api/client";
import { call } from "../../api/typed";
import { describe } from "../../errors";
import { session } from "../../session";
import { loadServers } from "../../stores/servers";

const servers = ref<Schemas["ServersNeedingRecovery"]["servers"]>([]);
const members = ref<Record<string, Schemas["RecoveryMember"][]>>({});
const error = ref<string | null>(null);
const done = ref<string | null>(null);

async function load(): Promise<void> {
  try {
    servers.value = (await call("get", "/api/v1/admin/servers-needing-recovery")).servers;
    error.value = null;
  } catch (refusal) {
    error.value = describe(refusal); // a direct visit without the authority shows the refusal
  }
}

async function showMembers(server: string): Promise<void> {
  try {
    members.value[server] = (await call("get", "/api/v1/servers/{server}/recovery/members",
      { params: { server } })).members;
  } catch (refusal) {
    error.value = describe(refusal);
  }
}

async function recover(server: string, account: string, name: string | null): Promise<void> {
  const question = name ? `Make ${name} the Administrator of this server?` : "Join this server as its Administrator?";
  if (!window.confirm(question)) return;
  try {
    await call("post", "/api/v1/servers/{server}/recovery", { params: { server }, body: { account } });
    done.value = name ? `${name} is now the server's Administrator.` : "You are now the server's Administrator.";
    await Promise.all([load(), loadServers()]);
  } catch (refusal) {
    error.value = describe(refusal);
  }
}

onMounted(load);
</script>

<template>
  <section class="settings" aria-labelledby="recovery-title">
    <h1 id="recovery-title">Servers needing recovery</h1>
    <p class="muted">Servers whose administrators have all left. Only names and members are shown, never messages.</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="done" role="status">{{ done }}</p>
    <p v-if="!error && !servers.length" class="muted">No server needs recovery.</p>
    <section v-for="server in servers" :key="server.id" class="panel" :data-server="server.id">
      <h2>{{ server.name }}</h2>
      <button v-if="!members[server.id]" type="button" class="secondary" @click="showMembers(server.id)">
        Show members
      </button>
      <ul v-else class="sessions">
        <li v-for="member in members[server.id]" :key="member.account_id">
          <span>{{ member.display_name }} <span class="muted">@{{ member.username }}</span></span>
          <button type="button" class="secondary" @click="recover(server.id, member.account_id, member.display_name)">
            Make Administrator
          </button>
        </li>
      </ul>
      <button type="button" class="secondary"
              @click="recover(server.id, session.account!.id, null)">Join as Administrator myself</button>
    </section>
  </section>
</template>
