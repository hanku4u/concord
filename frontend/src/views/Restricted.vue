<script setup lang="ts">
// The restricted session (`10` P6; `02` P38): only the known-password change, with the one-time password as the
// current one, and sign-out. The page makes no other request.
import { ref } from "vue";
import { useRouter } from "vue-router";

import { fieldErrors, formError } from "../errors";
import { changePassword, signOut } from "../session";

const router = useRouter();
const current = ref("");
const next = ref("");
const error = ref<string | null>(null);
const fields = ref<Record<string, string>>({});
const busy = ref(false);

async function submit(): Promise<void> {
  busy.value = true;
  error.value = null;
  fields.value = {};
  try {
    await changePassword(current.value, next.value);
    current.value = next.value = "";
    await router.replace({ name: "home" });
  } catch (refusal) {
    // Shown beside the field it concerns, else once for the form (P10); the input is kept for a resend (P8).
    fields.value = fieldErrors(refusal, { CurrentPasswordIncorrect: "current_password" });
    error.value = formError(refusal, fields.value);
  } finally {
    busy.value = false;
  }
}

async function leave(): Promise<void> {
  await signOut();
  await router.replace({ name: "sign-in" });
}
</script>

<template>
  <main class="centered">
    <form class="card" aria-labelledby="restricted-title" @submit.prevent="submit">
      <h1 id="restricted-title">Choose a new password</h1>
      <p>You signed in with a one-time password. Choose a new password to continue.</p>
      <label>
        One-time password
        <input v-model="current" name="current" type="password" autocomplete="current-password" required
               :aria-invalid="'current_password' in fields"
               :aria-describedby="fields.current_password ? 'current-error' : undefined" />
      </label>
      <p v-if="fields.current_password" id="current-error" class="error">{{ fields.current_password }}</p>
      <label>
        New password
        <input v-model="next" name="new" type="password" autocomplete="new-password" required
               :aria-invalid="'new_password' in fields"
               :aria-describedby="fields.new_password ? 'new-error' : undefined" />
      </label>
      <p v-if="fields.new_password" id="new-error" class="error">{{ fields.new_password }}</p>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button type="submit" :disabled="busy">Change password</button>
      <button type="button" class="secondary" @click="leave">Sign out</button>
    </form>
  </main>
</template>
