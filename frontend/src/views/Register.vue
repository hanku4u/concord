<script setup lang="ts">
// Registration (`10` P12; `02` P1–P6). Refused before setup (AUTH-13): until the setup-state read lands, the page
// shows `SetupRequired` from `register`. Refusals are shown by identifier beside their fields; a success signs in
// (ADR 0020 A4). The A9b text is shown verbatim (`02` P39).
import { ref } from "vue";
import { useRouter } from "vue-router";

import { ApiError } from "../api/client";
import { fieldErrors, formError } from "../errors";
import { register } from "../session";
import RecoveryNotice from "./RecoveryNotice.vue";

const props = defineProps<{ embedded?: boolean }>(); // inside another page (`/join`): stay on it
const router = useRouter();
const username = ref("");
const displayName = ref("");
const password = ref("");
const error = ref<string | null>(null);
const fields = ref<Record<string, string>>({});
const unavailable = ref(false);
const busy = ref(false);

async function submit(): Promise<void> {
  busy.value = true;
  error.value = null;
  fields.value = {};
  try {
    await register(username.value, password.value, displayName.value);
    password.value = "";
    if (!props.embedded) await router.replace({ name: "home" });
  } catch (refusal) {
    if (refusal instanceof ApiError && refusal.domainError === "SetupRequired") {
      unavailable.value = true;
      return;
    }
    fields.value = fieldErrors(refusal, { UsernameAlreadyTaken: "username" });
    error.value = formError(refusal, fields.value);
  } finally {
    busy.value = false;
  }
}

const describedBy = (field: string, id: string) => (fields.value[field] ? id : undefined);
</script>

<template>
  <component :is="embedded ? 'div' : 'main'" :class="embedded ? 'embedded' : 'centered'">
    <section v-if="unavailable" class="card" aria-labelledby="register-title">
      <h1 id="register-title">Registration isn't open yet</h1>
      <p>This deployment hasn't been set up yet. Ask its operator.</p>
      <RouterLink :to="{ name: 'sign-in' }">Back to sign in</RouterLink>
    </section>
    <form v-else class="card" aria-labelledby="register-title" @submit.prevent="submit">
      <h1 id="register-title">Create your Concord account</h1>
      <label>
        Username
        <input v-model="username" name="username" autocomplete="username" required
               :aria-invalid="'username' in fields"
               :aria-describedby="describedBy('username', 'username-error')" />
      </label>
      <p v-if="fields.username" id="username-error" class="error">{{ fields.username }}</p>
      <label>
        Display name (optional)
        <input v-model="displayName" name="display_name" autocomplete="nickname"
               :aria-invalid="'display_name' in fields"
               :aria-describedby="describedBy('display_name', 'display-name-error')" />
      </label>
      <p v-if="fields.display_name" id="display-name-error" class="error">{{ fields.display_name }}</p>
      <label>
        Password
        <input v-model="password" name="password" type="password" autocomplete="new-password" required
               :aria-invalid="'password' in fields"
               :aria-describedby="describedBy('password', 'password-error')" />
      </label>
      <p v-if="fields.password" id="password-error" class="error">{{ fields.password }}</p>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button type="submit" :disabled="busy">Create account</button>
      <RecoveryNotice />
      <p v-if="!embedded" class="muted">
        Already have an account? <RouterLink :to="{ name: 'sign-in' }">Sign in</RouterLink>
      </p>
    </form>
  </component>
</template>
