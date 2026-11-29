// The account's own conversations (`10` P19; DM-1; ADR 0020 Q12a, Q12b), in memory only and dropped at session end.
import { reactive } from "vue";

import type { Schemas } from "../api/client";
import { call } from "../api/typed";
import { onSessionEnd } from "../session";
import { registerContainer } from "./messages";

export const conversations = reactive({
  list: [] as Schemas["ConversationView"][],
  loaded: false,
});

onSessionEnd(() => {
  conversations.list = [];
  conversations.loaded = false;
});

function remember(view: Schemas["ConversationView"]): void {
  registerContainer(view.id, "conversation"); // its history and sends use the conversation paths
}

/** Newest activity first, as the server orders them; never any content (Q12a, Q3c). */
export async function loadConversations(): Promise<void> {
  const list = (await call("get", "/api/v1/conversations")).conversations;
  list.forEach(remember);
  conversations.list = list;
  conversations.loaded = true;
}

export async function readConversation(id: string): Promise<Schemas["ConversationView"]> {
  const view = await call("get", "/api/v1/conversations/{conversation}", { params: { conversation: id } });
  remember(view);
  return view;
}

/** By case-insensitive username (Q2a); a repeat returns the existing conversation; oneself is allowed (Q12b). */
export async function startConversation(username: string): Promise<Schemas["ConversationView"]> {
  const view = await call("post", "/api/v1/conversations", { body: { username } });
  remember(view);
  await loadConversations();
  return view;
}
