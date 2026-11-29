<script setup lang="ts">
// Server creation, offered to instance administrators (UI-1; ADM-7). The first channel is suggested as `general`
// (Q9b); names follow Q5a and Q9a, checked by the server.
import { ref } from "vue";
import { useRouter } from "vue-router";

import { fieldErrors, formError } from "../errors";
import { createServer } from "../stores/servers";

const router = useRouter();
const name = ref("");
const first = ref("general");
const error = ref<string | null>(null);
const fields = ref<Record<string, string>>({});
const busy = ref(false);

async function submit(): Promise<void> {
  busy.value = true;
  error.value = null;
  fields.value = {};
  try {
    const created = await createServer(name.value, first.value);
    await router.replace({ name: "server", params: { server: created.id } });
  } catch (refusal) {
    fields.value = fieldErrors(refusal);
    error.value = formError(refusal, fields.value);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <form class="card" aria-labelledby="create-server-title" @submit.prevent="submit">
    <h1 id="create-server-title">Create a server</h1>
    <label>
      Server name
      <input v-model="name" name="name" required :aria-invalid="'name' in fields"
             :aria-describedby="fields.name ? 'new-server-name-error' : undefined" />
    </label>
    <p v-if="fields.name" id="new-server-name-error" class="error">{{ fields.name }}</p>
    <label>
      First channel
      <input v-model="first" name="first_channel" required :aria-invalid="'first_channel' in fields"
             :aria-describedby="fields.first_channel ? 'first-channel-error' : undefined" />
    </label>
    <p v-if="fields.first_channel" id="first-channel-error" class="error">{{ fields.first_channel }}</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <button type="submit" :disabled="busy">Create</button>
  </form>
</template>
