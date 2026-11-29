// `10` stage 6: direct messages (T25; DM-1, DM-2, R6e, Q15d, AGT-3).
import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { start, unmount } from "./app";
import { install, refusal, session, StubSocket, type Recorded } from "./stub";

const NOTICE = "Instance administrators can read direct messages. Each access is recorded.";
const CREATED = "2026-11-29T12:00:00Z";
type Answer = ReturnType<Parameters<typeof install>[0]>;

function conversation(id: string, readOnly = false) {
  return { id, created_at: CREATED, last_activity_at: CREATED, read_only: readOnly,
    peer: readOnly ? { account_id: "acct-2", username: null, display_name: "Deleted account" }
      : { account_id: "acct-2", username: "bob", display_name: "Bob" } };
}

function message(id: string, sequence: number, mine: boolean) {
  return { id, stream_sequence: sequence, body: `body of ${id}`, created_at: CREATED, edited_at: null, deleted: false,
    author: mine ? { kind: "account", account_id: "acct-1", username: "alice", display_name: "Alice" }
      : { kind: "account", account_id: "acct-2", username: "bob", display_name: "Bob" } };
}

function backend(options: { acknowledged?: boolean; readOnly?: boolean } = {},
  overrides: (r: Recorded) => Answer | null = () => null) {
  let acknowledged = options.acknowledged ?? true;
  return install((r) => {
    const custom = overrides(r);
    if (custom) return custom;
    if (r.url === "/api/v1/session") return { status: 200, body: session({ dm_notice_acknowledged: acknowledged }) };
    if (r.url === "/api/v1/servers") return { status: 200, body: { servers: [] } };
    if (r.url === "/api/v1/conversations" && r.method === "GET") {
      return { status: 200, body: { conversations: [conversation("d1", options.readOnly)] } };
    }
    if (r.url === "/api/v1/conversations/d1") return { status: 200, body: conversation("d1", options.readOnly) };
    if (r.url.startsWith("/api/v1/conversations/d1/messages") && r.method === "GET") {
      return { status: 200, body: { messages: [message("m2", 2, false), message("m1", 1, true)], next_before: null } };
    }
    if (r.url === "/api/v1/conversations/d1/messages" && r.method === "POST") {
      return { status: 201, body: { ...message("m3", 3, true), body: (r.body as { body: string }).body } };
    }
    if (r.url === "/api/v1/account/notice-acknowledgements") {
      acknowledged = true;
      return { status: 204 };
    }
    if (r.method === "DELETE") return { status: 204 };
    return refusal(404, "not_found", "NotFound");
  });
}

async function type(wrapper: Awaited<ReturnType<typeof start>>["wrapper"], text: string): Promise<void> {
  await wrapper.find(".composer textarea").setValue(text);
  await wrapper.find(".composer").trigger("submit");
  await flushPromises();
}

beforeEach(() => window.history.replaceState(null, "", "/"));
afterEach(() => {
  unmount();
  vi.unstubAllGlobals();
});

describe("T25 — direct messages", () => {
  it("lists conversations with the peer and last activity, from the rail's entry", async () => {
    backend();
    const { wrapper, router } = await start("/");
    await wrapper.find('a[aria-label="Direct messages"]').trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.name).toBe("dms");
    const item = wrapper.find(".conversations li").text();
    expect(item).toContain("Bob");
    expect(item).toContain("@bob");
    expect(wrapper.find(".conversations .when").exists()).toBe(true);
  });

  it("a start by an unknown username shows NotFound", async () => {
    const requests = backend({}, (r) => (r.method === "POST" && r.url === "/api/v1/conversations"
      ? refusal(404, "not_found", "NotFound") : null));
    const { wrapper } = await start("/dms");
    await wrapper.find('input[name="peer"]').setValue("Nobody");
    await wrapper.find(".new-dm").trigger("submit");
    await flushPromises();
    expect(requests.find((r) => r.method === "POST")?.body).toEqual({ username: "Nobody" });
    expect(wrapper.find('[role="alert"]').text()).toBe("That isn't available.");
  });

  it("a start opens the conversation", async () => {
    backend({}, (r) => (r.method === "POST" && r.url === "/api/v1/conversations"
      ? { status: 200, body: conversation("d1") } : null));
    const { wrapper, router } = await start("/dms");
    await wrapper.find('input[name="peer"]').setValue("bob");
    await wrapper.find(".new-dm").trigger("submit");
    await flushPromises();
    expect(router.currentRoute.value.params.conversation).toBe("d1");
  });

  it("every conversation header shows the R6e text", async () => {
    backend();
    const { wrapper } = await start("/dms/d1");
    expect(wrapper.find(".dm-notice").text()).toBe(NOTICE);
    expect(wrapper.findAll(".message")).toHaveLength(2);
  });

  it("the first send shows the notice and sends nothing; cancelling keeps the draft", async () => {
    const requests = backend({ acknowledged: false });
    const { wrapper } = await start("/dms/d1");
    await type(wrapper, "my first direct message");
    expect(wrapper.find(".dm-gate").text()).toContain(NOTICE);
    expect(requests.filter((r) => r.method === "POST")).toEqual([]);
    await wrapper.findAll(".dm-gate button").find((b) => b.text() === "Cancel")!.trigger("click");
    expect(wrapper.find(".dm-gate").exists()).toBe(false);
    expect((wrapper.find(".composer textarea").element as HTMLTextAreaElement).value).toBe("my first direct message");
  });

  it("acknowledging calls acknowledgeDmNotice and then sends", async () => {
    const requests = backend({ acknowledged: false });
    const { wrapper } = await start("/dms/d1");
    await type(wrapper, "my first direct message");
    await wrapper.findAll(".dm-gate button").find((b) => b.text().startsWith("I understand"))!.trigger("click");
    await flushPromises();
    expect(requests.filter((r) => r.method === "POST").map((r) => r.url)).toEqual([
      "/api/v1/account/notice-acknowledgements", "/api/v1/conversations/d1/messages",
    ]);
    expect(wrapper.find('[data-id="m3"] .body').text()).toBe("my first direct message");
    await type(wrapper, "a second one"); // acknowledged now: no notice
    expect(wrapper.find(".dm-gate").exists()).toBe(false);
  });

  it("DirectMessageNoticeNotAcknowledged re-shows the notice", async () => {
    backend({}, (r) => (r.method === "POST" && r.url === "/api/v1/conversations/d1/messages"
      ? refusal(403, "forbidden", "DirectMessageNoticeNotAcknowledged") : null));
    const { wrapper } = await start("/dms/d1");
    await type(wrapper, "hello there");
    expect(wrapper.find(".dm-gate").exists()).toBe(true);
  });

  it("a read-only conversation disables the composer, and own messages can still be deleted", async () => {
    const requests = backend({ readOnly: true });
    vi.stubGlobal("confirm", () => true);
    const { wrapper } = await start("/dms/d1");
    expect(wrapper.find(".composer").exists()).toBe(false);
    expect(wrapper.find(".read-only").text()).toContain("read-only");
    expect(wrapper.find('[data-id="m1"] .actions').text()).not.toContain("Edit");
    await wrapper.find('[data-id="m1"] .actions button').trigger("click");
    await flushPromises();
    expect(requests.some((r) => r.method === "DELETE" && r.url === "/api/v1/messages/m1")).toBe(true);
  });

  it("offers no administrator controls and no tag suggestions in a DM", async () => {
    backend();
    const { wrapper } = await start("/dms/d1");
    expect(wrapper.find('[data-id="m2"] .actions').text()).toBe(""); // the peer's message
    await wrapper.find(".composer textarea").setValue("@b");
    // Tag suggestions arrive with `07` P50; revisit this when they do, so it checks a DM still offers none (AGT-3).
    expect(wrapper.find(".suggestions").exists()).toBe(false);
  });

  it("a pane closed before its first read resolves leaves no subscription", async () => {
    let release: () => void = () => undefined;
    const gate = new Promise<void>((resolve) => { release = resolve; });
    install(async (r) => {
      if (r.url === "/api/v1/session") return { status: 200, body: session() };
      if (r.url === "/api/v1/servers") return { status: 200, body: { servers: [] } };
      if (r.url === "/api/v1/conversations/d1") { await gate; return { status: 200, body: conversation("d1") }; }
      if (r.url === "/api/v1/conversations") return { status: 200, body: { conversations: [] } };
      return { status: 200, body: { messages: [], next_before: null } };
    });
    const { router } = await start("/dms/d1");
    const socket = StubSocket.latest;
    socket.push({ type: "hello" });
    await flushPromises();
    await router.push("/dms"); // leave while the read is still pending
    await flushPromises();
    release();
    await flushPromises();
    const dm = JSON.stringify({ kind: "conversation", id: "d1" });
    const frames = socket.sent.filter((f) => JSON.stringify(f.stream) === dm);
    expect(frames.at(-1)?.type).toBe("unsubscribe");
  });

  it("subscribes to the conversation's stream, and conversation.created re-reads the list", async () => {
    const requests = backend();
    await start("/dms/d1");
    const socket = StubSocket.latest;
    socket.push({ type: "hello" });
    await flushPromises();
    expect(socket.subscriptions().map((f) => f.stream)).toContainEqual({ kind: "conversation", id: "d1" });
    for (const frame of socket.subscriptions()) socket.push({ type: "subscribed", stream: frame.stream, head: 1 });
    await flushPromises();
    const reads = requests.filter((r) => r.url === "/api/v1/conversations" && r.method === "GET").length;
    socket.push({ type: "event", event_id: "e1", stream_kind: "account", stream_id: "acct-1", stream_sequence: 2,
      event_type: "conversation.created", event_version: 1, actor_account_id: "acct-3",
      subject: { conversation: "d9" }, payload: {} });
    await flushPromises();
    expect(requests.filter((r) => r.url === "/api/v1/conversations" && r.method === "GET").length).toBe(reads + 1);
  });
});
