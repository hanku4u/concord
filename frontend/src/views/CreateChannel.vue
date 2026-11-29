<script setup lang="ts">
// Create a channel (`10` P15; SRV-3): any member creates either kind; privacy is fixed at creation (R4i).
import { ref } from "vue";
import { useRouter } from "vue-router";

import { call } from "../api/typed";
import { fieldErrors, formError } from "../errors";
import { loadServer } from "../stores/servers";

const props = defineProps<{ server: string }>();
const router = useRouter();
const name = ref("");
const isPrivate = ref(false);
const fields = ref<Record<string, string>>({});
const error = ref<string | null>(null);
const busy = ref(false);

async function submit(): Promise<void> {
  busy.value = true;
  fields.value = {};
  error.value = null;
  try {
    const created = await call("post", "/api/v1/servers/{server}/channels", {
      params: { server: props.server }, body: { name: name.value, private: isPrivate.value },
    });
    await loadServer(props.server);
    await router.replace({ name: "channel", params: { server: props.server, channel: created.id } });
  } catch (refusal) {
    fields.value = fieldErrors(refusal, { ChannelNameTaken: "name" });
    error.value = formError(refusal, fields.value);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <form class="panel" aria-labelledby="new-channel-title" @submit.prevent="submit">
    <h1 id="new-channel-title">Create a channel</h1>
    <label>
      Channel name
      <input v-model="name" name="name" required :aria-invalid="'name' in fields"
             :aria-describedby="fields.name ? 'channel-name-error' : undefined" />
    </label>
    <p v-if="fields.name" id="channel-name-error" class="error">{{ fields.name }}</p>
    <label class="check">
      <input v-model="isPrivate" type="checkbox" name="private" />
      Private: only people you add can see it. This can't be changed later.
    </label>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <button type="submit" :disabled="busy">Create</button>
  </form>
</template>
