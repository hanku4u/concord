<script setup lang="ts">
// Account settings (`10` P14; ADR 0020 A15e): display name, password, sessions, account deletion, and the A9b text.
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import type { Schemas } from "../api/client";
import { call } from "../api/typed";
import { describe, fieldErrors, formError } from "../errors";
import { changeDisplayName, changePassword, deleteAccount, endSession, session } from "../session";
import RecoveryNotice from "./RecoveryNotice.vue";

const router = useRouter();

// Display name (Q3b): an empty value restores the username default.
const ownName = session.account?.display_name ?? "";
const displayName = ref(ownName === session.account?.username ? "" : ownName);
const nameFields = ref<Record<string, string>>({});
const nameStatus = ref<string | null>(null);

async function saveName(): Promise<void> {
  nameFields.value = {};
  nameStatus.value = null;
  try {
    await changeDisplayName(displayName.value);
    nameStatus.value = "Saved.";
  } catch (refusal) {
    nameFields.value = fieldErrors(refusal, { DisplayNameInvalid: "display_name" });
    nameStatus.value = formError(refusal, nameFields.value);
  }
}

// Password (AUTH-11): the connection is renewed with 4002 and the page stays signed in (P27).
const current = ref("");
const next = ref("");
const passwordFields = ref<Record<string, string>>({});
const passwordStatus = ref<string | null>(null);

async function savePassword(): Promise<void> {
  passwordFields.value = {};
  passwordStatus.value = null;
  try {
    await changePassword(current.value, next.value);
    current.value = next.value = "";
    passwordStatus.value = "Password changed. Your other sessions were signed out.";
    await loadSessions();
  } catch (refusal) {
    passwordFields.value = fieldErrors(refusal, { CurrentPasswordIncorrect: "current_password" });
    passwordStatus.value = formError(refusal, passwordFields.value);
  }
}

// Sessions (A6b, A6c): creation, last use, and client; the current one is marked, and ending it is sign-out.
const sessions = ref<Schemas["SessionSummary"][]>([]);
const sessionError = ref<string | null>(null);

async function loadSessions(): Promise<void> {
  try {
    sessions.value = (await call("get", "/api/v1/account/sessions")).sessions;
    sessionError.value = null;
  } catch (refusal) {
    sessionError.value = describe(refusal);
  }
}

async function end(item: Schemas["SessionSummary"]): Promise<void> {
  sessionError.value = null;
  try {
    await call("delete", "/api/v1/account/sessions/{session}", { params: { session: item.id } });
    if (item.current) {
      endSession(); // ending the current session is sign-out (P9)
      return;
    }
    await loadSessions();
  } catch (refusal) {
    sessionError.value = describe(refusal);
  }
}

async function endOthers(): Promise<void> {
  for (const item of sessions.value.filter((s) => !s.current)) await end(item);
}

// Delete account (Q15a): the password is re-entered.
const deletePassword = ref("");
const deleteError = ref<string | null>(null);

async function remove(): Promise<void> {
  deleteError.value = null;
  if (!window.confirm("Delete your account? This can't be undone.")) return;
  try {
    await deleteAccount(deletePassword.value);
    await router.replace({ name: "sign-in" });
  } catch (refusal) {
    deleteError.value = describe(refusal);
  }
}

function when(iso: string): string {
  return new Date(iso).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
}

onMounted(loadSessions);
</script>

<template>
  <section class="settings" aria-labelledby="settings-title">
    <h1 id="settings-title">Account settings</h1>

    <form class="panel" aria-labelledby="name-title" @submit.prevent="saveName">
      <h2 id="name-title">Display name</h2>
      <label>
        Display name (leave empty to use @{{ session.account?.username }})
        <input v-model="displayName" name="display_name" :aria-invalid="'display_name' in nameFields"
               :aria-describedby="nameFields.display_name ? 'display-name-error' : undefined" />
      </label>
      <p v-if="nameFields.display_name" id="display-name-error" class="error">{{ nameFields.display_name }}</p>
      <p v-if="nameStatus" role="status">{{ nameStatus }}</p>
      <button type="submit">Save</button>
    </form>

    <form class="panel" aria-labelledby="password-title" @submit.prevent="savePassword">
      <h2 id="password-title">Password</h2>
      <label>
        Current password
        <input v-model="current" name="current_password" type="password" autocomplete="current-password" required
               :aria-invalid="'current_password' in passwordFields"
               :aria-describedby="passwordFields.current_password ? 'settings-current-error' : undefined" />
      </label>
      <p v-if="passwordFields.current_password" id="settings-current-error" class="error">
        {{ passwordFields.current_password }}
      </p>
      <label>
        New password
        <input v-model="next" name="new_password" type="password" autocomplete="new-password" required
               :aria-invalid="'new_password' in passwordFields"
               :aria-describedby="passwordFields.new_password ? 'settings-new-error' : undefined" />
      </label>
      <p v-if="passwordFields.new_password" id="settings-new-error" class="error">{{ passwordFields.new_password }}</p>
      <p v-if="passwordStatus" role="status">{{ passwordStatus }}</p>
      <button type="submit">Change password</button>
    </form>

    <section class="panel" aria-labelledby="sessions-title">
      <h2 id="sessions-title">Sessions</h2>
      <ul class="sessions">
        <li v-for="item in sessions" :key="item.id" :data-current="item.current">
          <div>
            <strong>{{ item.client }}</strong>
            <span v-if="item.current" class="tag">this session</span>
            <div class="muted">Signed in {{ when(item.created_at) }} · last used {{ when(item.last_used_at) }}</div>
          </div>
          <button type="button" class="secondary" @click="end(item)">
            {{ item.current ? "Sign out" : "End" }}
          </button>
        </li>
      </ul>
      <p v-if="sessionError" class="error" role="alert">{{ sessionError }}</p>
      <button v-if="sessions.some((s) => !s.current)" type="button" class="secondary" @click="endOthers">
        Sign out everywhere else
      </button>
    </section>

    <form class="panel danger" aria-labelledby="delete-title" @submit.prevent="remove">
      <h2 id="delete-title">Delete account</h2>
      <p class="muted">Your messages stay, shown as from "Deleted account". This can't be undone.</p>
      <label>
        Password
        <input v-model="deletePassword" name="delete_password" type="password" autocomplete="current-password"
               required />
      </label>
      <p v-if="deleteError" class="error" role="alert">{{ deleteError }}</p>
      <button type="submit" class="danger">Delete my account</button>
    </form>

    <RecoveryNotice />
  </section>
</template>
