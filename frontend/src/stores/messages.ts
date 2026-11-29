// Channel and conversation history, held in memory only (`10` P17, P33; ADR 0020 Q16f) and dropped at session end
// (P9). Every message is keyed by its identifier, so the copy a send returns and the copy its later event brings
// merge into one (P26).
import { reactive } from "vue";

import { request, type Schemas } from "../api/client";
import { now } from "../clock";
import { onSessionEnd } from "../session";

export type Message = Schemas["MessageView"];
export const MAX_CODE_POINTS = 4000; // MSG-1's limit, counted in code points, not UTF-16 units (M6g)
export const EDIT_WINDOW_MS = 24 * 60 * 60 * 1000; // MSG-1

interface History {
  byId: Record<string, Message>;
  nextBefore: number | null;
  loaded: boolean;
}

const histories = reactive({} as Record<string, History>);

onSessionEnd(() => {
  for (const key of Object.keys(histories)) delete histories[key];
});

function history(channel: string): History {
  return (histories[channel] ??= { byId: {}, nextBefore: null, loaded: false });
}

/** Oldest first, by the stream's creation counter. */
export function messagesOf(channel: string): Message[] {
  return Object.values(history(channel).byId).sort((a, b) => a.stream_sequence - b.stream_sequence);
}

export function hasOlder(channel: string): boolean {
  return history(channel).nextBefore !== null;
}

export function isLoaded(channel: string): boolean {
  return history(channel).loaded;
}

/** Merge one message by identifier (P26): a later copy replaces an earlier one. */
export function upsert(channel: string, message: Message): void {
  history(channel).byId[message.id] = message;
}

function path(channel: string): string {
  return `/channels/${encodeURIComponent(channel)}/messages`;
}

/** The newest page (API-3). */
export async function loadNewest(channel: string): Promise<void> {
  const page = await request<Schemas["MessagePage"]>("GET", path(channel));
  const target = history(channel);
  for (const message of page.messages) target.byId[message.id] = message;
  target.nextBefore = page.next_before;
  target.loaded = true;
}

/** The next older page, following `next_before` until it is null (API-3). */
export async function loadOlder(channel: string): Promise<void> {
  const target = history(channel);
  if (target.nextBefore === null) return;
  const page = await request<Schemas["MessagePage"]>("GET", `${path(channel)}?before=${target.nextBefore}`);
  for (const message of page.messages) target.byId[message.id] = message;
  target.nextBefore = page.next_before;
}

export function codePoints(body: string): number {
  return Array.from(body).length;
}

export async function send(channel: string, body: string): Promise<Message> {
  const sent = await request<Message>("POST", path(channel), { body });
  upsert(channel, sent); // shown at once (P17)
  return sent;
}

/** MSG-1: strictly before `created_at` + 24 hours by the host clock (`01` T49). */
export function editable(message: Message, me: string | undefined): boolean {
  if (message.deleted || !me || message.author.account_id !== me || message.author.kind !== "account") return false;
  return now() < Date.parse(message.created_at) + EDIT_WINDOW_MS;
}

export function deletable(message: Message, me: string | undefined): boolean {
  return !message.deleted && !!me && message.author.account_id === me;
}

export async function edit(channel: string, id: string, body: string): Promise<void> {
  upsert(channel, await request<Message>("PATCH", `/messages/${encodeURIComponent(id)}`, { body }));
}

/** The tombstone keeps author and time and shows no content (Q13e, M4a). */
export async function remove(channel: string, id: string): Promise<void> {
  await request("DELETE", `/messages/${encodeURIComponent(id)}`);
  const existing = history(channel).byId[id];
  if (existing) upsert(channel, { ...existing, body: null, deleted: true });
}
