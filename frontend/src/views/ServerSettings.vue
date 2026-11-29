<script setup lang="ts">
// Server administration (`10` P15, P21; Q5c, SRV-14): rename, delete with the typed name, and the outstanding
// invitations. Server administrators only; the server still authorizes every request.
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import type { Schemas } from "../api/client";
import { call } from "../api/typed";
import { describe, fieldErrors, formError } from "../errors";
import { loadServer, loadServers, servers } from "../stores/servers";

const props = defineProps<{ server: string }>();
const router = useRouter();

const name = ref(servers.details[props.server]?.name ?? "");
const nameStatus = ref<string | null>(null);
const nameFields = ref<Record<string, string>>({});

async function rename(): Promise<void> {
  nameStatus.value = null;
  nameFields.value = {};
  try {
    await call("patch", "/api/v1/servers/{server}", { params: { server: props.server }, body: { name: name.value } });
    await Promise.all([loadServers(), loadServer(props.server)]);
    nameStatus.value = "Saved.";
  } catch (refusal) {
    nameFields.value = fieldErrors(refusal, { ServerNameInvalid: "name" });
    nameStatus.value = formError(refusal, nameFields.value);
  }
}

// Deletion sends the typed name (Q5c); a mismatch is the server's refusal.
const confirmName = ref("");
const deleteError = ref<string | null>(null);

async function remove(): Promise<void> {
  deleteError.value = null;
  try {
    await call("delete", "/api/v1/servers/{server}", { params: { server: props.server },
      body: { confirm_name: confirmName.value } });
    delete servers.details[props.server];
    await loadServers();
    await router.replace({ name: "home" });
  } catch (refusal) {
    deleteError.value = describe(refusal);
  }
}

// Outstanding invitations (SRV-14): issuer, time, and expiry, never a code.
const invitations = ref<Schemas["OutstandingInvitation"][]>([]);
const invitationError = ref<string | null>(null);

async function loadInvitations(): Promise<void> {
  try {
    invitations.value = (await call("get", "/api/v1/servers/{server}/invitations",
      { params: { server: props.server } })).invitations;
    invitationError.value = null;
  } catch (refusal) {
    invitationError.value = describe(refusal);
  }
}

async function revoke(invitation: string): Promise<void> {
  try {
    await call("delete", "/api/v1/invitations/{invitation}", { params: { invitation } });
    await loadInvitations();
  } catch (refusal) {
    invitationError.value = describe(refusal);
  }
}

function when(iso: string): string {
  return new Date(iso).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
}

onMounted(loadInvitations);
</script>

<template>
  <section class="settings" aria-labelledby="server-settings-title">
    <h1 id="server-settings-title">Server settings</h1>

    <form class="panel" aria-labelledby="server-name-title" @submit.prevent="rename">
      <h2 id="server-name-title">Name</h2>
      <label>
        Server name
        <input v-model="name" name="server_name" required :aria-invalid="'name' in nameFields"
               :aria-describedby="nameFields.name ? 'server-name-error' : undefined" />
      </label>
      <p v-if="nameFields.name" id="server-name-error" class="error">{{ nameFields.name }}</p>
      <p v-if="nameStatus" role="status">{{ nameStatus }}</p>
      <button type="submit">Rename</button>
    </form>

    <section class="panel" aria-labelledby="invitations-title">
      <h2 id="invitations-title">Outstanding invitations</h2>
      <p v-if="!invitations.length" class="muted">None.</p>
      <ul class="sessions">
        <li v-for="item in invitations" :key="item.id">
          <div>
            <strong>{{ item.issuer_display_name }}</strong> <span class="muted">@{{ item.issuer_username }}</span>
            <div class="muted">Created {{ when(item.created_at) }} · expires {{ when(item.expires_at) }}</div>
          </div>
          <button type="button" class="secondary" @click="revoke(item.id)">Revoke</button>
        </li>
      </ul>
      <p v-if="invitationError" class="error" role="alert">{{ invitationError }}</p>
    </section>

    <form class="panel danger" aria-labelledby="delete-server-title" @submit.prevent="remove">
      <h2 id="delete-server-title">Delete server</h2>
      <p class="muted">Every channel and message in it is deleted. Type the server's name to confirm.</p>
      <label>
        Server name
        <input v-model="confirmName" name="confirm_name" autocomplete="off" required />
      </label>
      <p v-if="deleteError" class="error" role="alert">{{ deleteError }}</p>
      <button type="submit" class="danger">Delete this server</button>
    </form>
  </section>
</template>
