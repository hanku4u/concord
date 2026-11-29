<script setup lang="ts">
// Sign-in (`10` P12; `02` P1–P11). One generic message for every credential refusal (ADR 0020 A5).
import { ref } from "vue";
import { useRouter } from "vue-router";

import { fieldErrors, formError } from "../errors";
import { signIn } from "../session";

const props = defineProps<{ embedded?: boolean }>(); // inside another page (`/join`): stay on it
const router = useRouter();
const username = ref("");
const password = ref("");
const error = ref<string | null>(null);
const fields = ref<Record<string, string>>({});
const busy = ref(false);

async function submit(): Promise<void> {
  busy.value = true;
  error.value = null;
  fields.value = {};
  try {
    await signIn(username.value, password.value);
    password.value = "";
    if (!props.embedded) await router.replace({ name: "home" });
  } catch (refusal) {
    fields.value = fieldErrors(refusal); // credential refusals stay one generic form-level message (A5)
    error.value = formError(refusal, fields.value);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <component :is="embedded ? 'div' : 'main'" :class="embedded ? 'embedded' : 'centered'">
    <form class="card" aria-labelledby="sign-in-title" @submit.prevent="submit">
      <h1 id="sign-in-title">Sign in to Concord</h1>
      <label>
        Username
        <input v-model="username" name="username" autocomplete="username" required
               :aria-invalid="'username' in fields"
               :aria-describedby="fields.username ? 'username-error' : undefined" />
      </label>
      <p v-if="fields.username" id="username-error" class="error">{{ fields.username }}</p>
      <label>
        Password
        <input v-model="password" name="password" type="password" autocomplete="current-password" required
               :aria-invalid="'password' in fields"
               :aria-describedby="fields.password ? 'password-error' : undefined" />
      </label>
      <p v-if="fields.password" id="password-error" class="error">{{ fields.password }}</p>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button type="submit" :disabled="busy">Sign in</button>
      <p v-if="!embedded" class="muted">
        New here? <RouterLink :to="{ name: 'register' }">Create an account</RouterLink>
      </p>
    </form>
  </component>
</template>
