// Channel and conversation history, held in memory only (`10` P17, P33; ADR 0020 Q16f) and dropped at session end
// (P9). Every message is keyed by its identifier, so the copy a send returns and the copy its later event brings
// merge into one (P26).
import { reactive } from "vue";

import type { Schemas } from "../api/client";
import { call, type QueryFor } from "../api/typed";
import { now } from "../clock";
import { onSessionEnd } from "../session";

export type Message = Schemas["MessageView"];
export const MAX_CODE_POINTS = 4000; // MSG-1's limit, counted in code points, not UTF-16 units (M6g)
export const EDIT_WINDOW_MS = 24 * 60 * 60 * 1000; // MSG-1

interface History {
  byId: Record<string, Message>;
  deleted: Set<string>; // deletions seen, even before the message itself arrived (P26)
  nextBefore: number | null;
  loaded: boolean;
}

const histories = reactive({} as Record<string, History>);

// Bumped at every session end: a read that started before it must not write its result afterwards (P9). Each
// container has its own generation too, bumped when access to it is lost (P29), for the same reason.
let epoch = 0;
const generations: Record<string, number> = {};

/** Await `read`, then return its result only if neither the session nor the container's access changed meanwhile. */
async function current<T>(container: string, read: Promise<T>): Promise<T | undefined> {
  const started = [epoch, generations[container] ?? 0];
  const result = await read;
  return started[0] === epoch && started[1] === (generations[container] ?? 0) ? result : undefined;
}

onSessionEnd(() => {
  epoch += 1;
  for (const key of Object.keys(histories)) delete histories[key];
  for (const key of Object.keys(kinds)) delete kinds[key];
});

function history(channel: string): History {
  return (histories[channel] ??= { byId: {}, deleted: new Set(), nextBefore: null, loaded: false });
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

/** The copy to keep when two copies of one message meet. A deletion is final, so a body never returns once its
 * deletion is known, whatever order HTTP reads and events arrive in (Q16f); otherwise the later edit wins. */
function newer(existing: Message | undefined, incoming: Message, deleted: boolean): Message {
  if (deleted || existing?.deleted) {
    const base = existing ?? incoming;
    return { ...base, body: null, deleted: true };
  }
  if (incoming.deleted) return incoming;
  if (existing?.edited_at && (!incoming.edited_at || incoming.edited_at < existing.edited_at)) return existing;
  return incoming;
}

/** Merge one message by identifier (P26). Every write to a history goes through here. */
export function upsert(channel: string, message: Message): void {
  const target = history(channel);
  target.byId[message.id] = newer(target.byId[message.id], message, target.deleted.has(message.id));
}

export type Container = "channel" | "conversation";
const kinds: Record<string, Container> = {};

type Page = QueryFor<"/api/v1/channels/{channel}/messages", "get">;

/** A channel's or a conversation's history read (P17). Containers are channels unless registered otherwise. */
function read(id: string, query: Page = {}): Promise<Schemas["MessagePage"]> {
  return kinds[id] === "conversation"
    ? call("get", "/api/v1/conversations/{conversation}/messages", { params: { conversation: id }, query })
    : call("get", "/api/v1/channels/{channel}/messages", { params: { channel: id }, query });
}

export function registerContainer(id: string, kind: Container): void {
  kinds[id] = kind;
}

/** P28: replace the container's state with the newest page, keeping anything newer that arrived live meanwhile. */
export async function reloadNewest(container: string): Promise<void> {
  const page = await current(container, read(container));
  if (!page) return;
  const target = history(container);
  const newest = page.messages.reduce((top, m) => Math.max(top, m.stream_sequence), 0);
  const inPage = new Set(page.messages.map((m) => m.id));
  const kept = Object.values(target.byId).filter((m) => m.stream_sequence > newest || inPage.has(m.id));
  // Replace the state with the page, merging what arrived live meanwhile through the same rules as every write.
  target.byId = Object.fromEntries(kept.map((m) => [m.id, m]));
  for (const message of page.messages) upsert(container, message);
  target.nextBefore = page.next_before;
  target.loaded = true;
}

/** P26: one message by its creation counter, `before` = sequence + 1 and `limit` = 1. */
export async function fetchOne(container: string, sequence: number): Promise<void> {
  const page = await current(container, read(container, { before: sequence + 1, limit: 1 }));
  if (!page) return;
  for (const message of page.messages) upsert(container, message);
}

export function has(container: string, id: string): boolean {
  return id in history(container).byId;
}

export function find(container: string, id: string): Message | undefined {
  return history(container).byId[id];
}

/** P26 `message.deleted`: drop the body at once and show the placeholder (Q16f, Q13e). */
export function tombstone(container: string, id: string): void {
  const target = history(container);
  target.deleted.add(id);
  const existing = target.byId[id];
  if (existing) target.byId[id] = { ...existing, body: null, deleted: true };
}

/** P29: lost access drops the container's bodies from memory. */
export function drop(container: string): void {
  generations[container] = (generations[container] ?? 0) + 1;
  delete histories[container];
}

/** The newest page (API-3). */
export async function loadNewest(channel: string): Promise<void> {
  const page = await current(channel, read(channel));
  if (!page) return;
  const target = history(channel);
  for (const message of page.messages) upsert(channel, message);
  target.nextBefore = page.next_before;
  target.loaded = true;
}

/** The next older page, following `next_before` until it is null (API-3). */
export async function loadOlder(channel: string): Promise<void> {
  const target = history(channel);
  if (target.nextBefore === null) return;
  const page = await current(channel, read(channel, { before: target.nextBefore }));
  if (!page) return;
  for (const message of page.messages) upsert(channel, message);
  target.nextBefore = page.next_before;
}

export function codePoints(body: string): number {
  return Array.from(body).length;
}

export async function send(channel: string, body: string): Promise<Message> {
  const started = epoch;
  const sent = kinds[channel] === "conversation"
    ? await call("post", "/api/v1/conversations/{conversation}/messages", {
      params: { conversation: channel }, body: { body },
    })
    : await call("post", "/api/v1/channels/{channel}/messages", { params: { channel }, body: { body } });
  if (started === epoch) upsert(channel, sent); // shown at once (P17)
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
  const edited = await current(channel, call("patch", "/api/v1/messages/{message}", { params: { message: id },
    body: { body } }));
  if (edited) upsert(channel, edited);
}

/** The tombstone keeps author and time and shows no content (Q13e, M4a). */
export async function remove(channel: string, id: string): Promise<void> {
  const started = epoch;
  await call("delete", "/api/v1/messages/{message}", { params: { message: id } });
  if (started === epoch) tombstone(channel, id);
}
