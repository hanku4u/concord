<script setup lang="ts">
// Issue an invitation (`10` P15; SRV-10, Q7d): any member. The link and the bare code are shown once, each with a copy
// control; neither is stored, logged, or put in a URL of this page (SRV-13).
import { onUnmounted, ref } from "vue";

import { call } from "../api/typed";
import { describe } from "../errors";

const props = defineProps<{ server: string; name: string }>();
const issued = ref<{ link: string; code: string; expiresAt: string } | null>(null);
const error = ref<string | null>(null);
const copied = ref<string | null>(null);
const busy = ref(false);

async function issue(): Promise<void> {
  busy.value = true;
  error.value = null;
  copied.value = null;
  try {
    const result = await call("post", "/api/v1/servers/{server}/invitations", { params: { server: props.server } });
    issued.value = { link: result.link, code: result.code, expiresAt: result.expires_at };
  } catch (refusal) {
    error.value = describe(refusal);
  } finally {
    busy.value = false;
  }
}

async function copy(what: "link" | "code"): Promise<void> {
  if (!issued.value) return;
  try {
    await navigator.clipboard.writeText(issued.value[what]);
    copied.value = what;
  } catch {
    error.value = "Couldn't copy. Select the text and copy it instead.";
  }
}

onUnmounted(() => {
  issued.value = null; // shown once: gone when the panel closes
});
</script>

<template>
  <section class="panel invite" aria-labelledby="invite-title">
    <h1 id="invite-title">Invite people to {{ name }}</h1>
    <p class="muted">An invitation works once and expires after 24 hours.</p>
    <button v-if="!issued" type="button" :disabled="busy" @click="issue">Create an invitation</button>
    <template v-else>
      <label>
        Link
        <span class="copy-row">
          <input :value="issued.link" readonly aria-label="Invitation link" />
          <button type="button" class="secondary" @click="copy('link')">
            {{ copied === "link" ? "Copied" : "Copy" }}
          </button>
        </span>
      </label>
      <label>
        Code
        <span class="copy-row">
          <input :value="issued.code" readonly aria-label="Invitation code" />
          <button type="button" class="secondary" @click="copy('code')">
            {{ copied === "code" ? "Copied" : "Copy" }}
          </button>
        </span>
      </label>
      <p class="muted">This is the only time the link and code are shown.</p>
    </template>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
  </section>
</template>
