<script setup lang="ts">
// The read-only audit page (`10` P20; ADR 0020 A18d, A18e): newest first, a page at a time, content-free.
import { onMounted, ref } from "vue";

import type { Schemas } from "../../api/client";
import { call } from "../../api/typed";
import { describe } from "../../errors";

const records = ref<Schemas["AuditRecordView"][]>([]);
const next = ref<string | null>(null);
const error = ref<string | null>(null);
const loaded = ref(false);

async function load(cursor?: string): Promise<void> {
  try {
    const page = await call("get", "/api/v1/admin/audit-records", { query: cursor ? { cursor } : {} });
    records.value = cursor ? [...records.value, ...page.records] : page.records;
    next.value = page.next_cursor;
    loaded.value = true;
  } catch (refusal) {
    error.value = describe(refusal); // a direct visit without the authority shows the refusal
  }
}

function when(iso: string): string {
  return new Date(iso).toLocaleString([], { dateStyle: "medium", timeStyle: "medium" });
}

onMounted(() => load());
</script>

<template>
  <section class="settings audit" aria-labelledby="audit-title">
    <h1 id="audit-title">Audit records</h1>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="loaded && !records.length" class="muted">No records yet.</p>
    <table v-if="records.length" class="audit-table">
      <thead>
        <tr><th>Time</th><th>Actor</th><th>Action</th><th>Target</th><th>Server</th><th>Outcome</th></tr>
      </thead>
      <tbody>
        <tr v-for="record in records" :key="record.id">
          <td>{{ when(record.occurred_at) }}</td>
          <td>{{ record.actor_kind === "operator" ? "operator" : record.actor_id }}</td>
          <td>{{ record.action.replaceAll("_", " ") }}</td>
          <td>{{ record.target_type }} {{ record.target_id }}</td>
          <td>{{ record.server_id ?? "" }}</td>
          <td>{{ record.outcome }}</td>
        </tr>
      </tbody>
    </table>
    <button v-if="next" type="button" class="secondary" @click="load(next)">Load older records</button>
  </section>
</template>
