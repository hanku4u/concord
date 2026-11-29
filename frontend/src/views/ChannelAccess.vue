<script setup lang="ts">
// Private-channel access (`10` P16; SRV-5 to SRV-7; ADR 0020 R4b–j). Opened only for a private channel whose
// can-manage flag is set (UI-6), so the access list (UI-2) is never requested otherwise. Grants pick from the roster;
// creator access is a server administrator's control, never while the creator counts as one (SRV-7). The list is
// re-read after each change and on `channel_access.*` events (P26).
import { computed, onMounted, ref, watch } from "vue";

import type { Schemas } from "../api/client";
import { call } from "../api/typed";
import { describe } from "../errors";
import { session } from "../session";
import { accessRevision, administers, servers } from "../stores/servers";

const props = defineProps<{ channel: Schemas["ChannelView"] }>();
const list = ref<Schemas["AccessList"] | null>(null);
const error = ref<string | null>(null);
const adding = ref("");

const roster = computed(() => servers.details[props.channel.server_id]?.roster ?? []);
const iAdminister = computed(() => administers(props.channel.server_id, session.account?.id));
const creatorIsAdministrator = computed(() => !!list.value?.creator && roster.value.some(
  (m) => m.account_id === list.value!.creator!.account_id && m.server_administrator));
const candidates = computed(() => roster.value.filter((m) => list.value
  && m.account_id !== list.value.creator?.account_id
  && !list.value.grantees.some((g) => g.account_id === m.account_id)));

async function load(): Promise<void> {
  try {
    list.value = await call("get", "/api/v1/channels/{channel}/access", { params: { channel: props.channel.id } });
    error.value = null;
  } catch (refusal) {
    error.value = describe(refusal); // an R6h refusal is shown
  }
}

async function change(work: () => Promise<unknown>): Promise<void> {
  try {
    await work();
  } catch (refusal) {
    error.value = describe(refusal);
  }
  await load();
}

const params = (account: string) => ({ params: { channel: props.channel.id, account } });
const grant = () => change(() => call("post", "/api/v1/channels/{channel}/access/{account}", params(adding.value)));
const removeGrant = (account: string) =>
  change(() => call("delete", "/api/v1/channels/{channel}/access/{account}", params(account)));
const setCreatorAccess = (revoked: boolean) => change(() => revoked
  ? call("delete", "/api/v1/channels/{channel}/creator-access", { params: { channel: props.channel.id } })
  : call("post", "/api/v1/channels/{channel}/creator-access", { params: { channel: props.channel.id } }));

onMounted(load);
watch(() => accessRevision.count, load);
</script>

<template>
  <section class="panel" aria-labelledby="access-title">
    <h1 id="access-title">Who can see #{{ channel.name }}</h1>
    <template v-if="list">
      <p v-if="list.creator">
        Created by <strong>{{ list.creator.display_name }}</strong>
        <span class="muted">@{{ list.creator.username }}</span>
        <span v-if="list.creator_access_revoked" class="tag">access revoked</span>
      </p>
      <p v-else class="muted">The creator has left the server.</p>
      <div v-if="iAdminister && list.creator && !creatorIsAdministrator" class="creator-access">
        <button v-if="!list.creator_access_revoked" type="button" class="secondary" @click="setCreatorAccess(true)">
          Revoke the creator's access
        </button>
        <button v-else type="button" class="secondary" @click="setCreatorAccess(false)">
          Restore the creator's access
        </button>
      </div>
      <h2>Members with access</h2>
      <p v-if="!list.grantees.length" class="muted">Nobody has been added yet.</p>
      <ul class="sessions">
        <li v-for="member in list.grantees" :key="member.account_id">
          <span>{{ member.display_name }} <span class="muted">@{{ member.username }}</span></span>
          <button type="button" class="secondary" @click="removeGrant(member.account_id)">Remove</button>
        </li>
      </ul>
      <form v-if="candidates.length" class="copy-row" @submit.prevent="grant">
        <select v-model="adding" name="add_member" aria-label="Member to add" required>
          <option value="" disabled>Choose a member…</option>
          <option v-for="member in candidates" :key="member.account_id" :value="member.account_id">
            {{ member.display_name }} (@{{ member.username }})
          </option>
        </select>
        <button type="submit" :disabled="!adding">Add</button>
      </form>
    </template>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
  </section>
</template>
