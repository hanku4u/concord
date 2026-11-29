// Servers, their rosters, and their channels, held in memory and dropped at session end (`10` P9, P15).
import { reactive } from "vue";

import type { Schemas } from "../api/client";
import { call } from "../api/typed";
import { onSessionEnd } from "../session";

export const servers = reactive({
  list: [] as Schemas["ServerSummary"][],
  loaded: false,
  details: {} as Record<string, Schemas["ServerDetail"]>,
  channels: {} as Record<string, Schemas["ChannelView"][]>,
});

onSessionEnd(() => {
  servers.list = [];
  servers.loaded = false;
  servers.details = {};
  servers.channels = {};
});

export async function loadServers(): Promise<void> {
  servers.list = (await call("get", "/api/v1/servers")).servers;
  servers.loaded = true;
}

/** The roster and the channels, in the order the backend returns them (Q9a). */
export async function loadServer(id: string): Promise<void> {
  const [detail, channels] = await Promise.all([
    call("get", "/api/v1/servers/{server}", { params: { server: id } }),
    call("get", "/api/v1/servers/{server}/channels", { params: { server: id } }),
  ]);
  servers.details[id] = detail;
  servers.channels[id] = channels.channels;
}

/** Instance administrators only (ADM-7); the first channel is non-private, suggested as `general` (Q9b). */
export async function createServer(name: string, firstChannel: string): Promise<Schemas["ServerSummary"]> {
  const created = await call("post", "/api/v1/servers", { body: { name, first_channel: firstChannel } });
  await loadServers();
  return created;
}
