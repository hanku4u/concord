// `10` stage 3: the live delivery client (T14 to T20).
import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { start, unmount } from "./app";
import { install, refusal, session, StubSocket, type Recorded } from "./stub";

const CREATED = "2026-11-29T12:00:00Z";
const CHANNEL = { kind: "channel", id: "c1" };

function message(id: string, sequence: number, overrides: Record<string, unknown> = {}) {
  return {
    id, stream_sequence: sequence, body: `body of ${id}`, created_at: CREATED, edited_at: null, deleted: false,
    author: { kind: "account", account_id: "acct-2", username: "bob", display_name: "Bob" }, ...overrides,
  };
}

let eventCounter = 0;
function event(type: string, sequence: number, subject: Record<string, string>, overrides: Record<string, unknown> = {}) {
  return {
    type: "event", event_id: `e${++eventCounter}`, instance_id: "i", stream_kind: "channel", stream_id: "c1",
    stream_sequence: sequence, event_type: type, event_version: 1, occurred_at: CREATED, actor_account_id: "acct-2",
    subject, payload: {}, ...overrides,
  };
}

type Answer = ReturnType<Parameters<typeof install>[0]>;

/** One server, one channel whose history the test scripts through `messages`. */
function backend(messages: () => unknown[], overrides: (r: Recorded) => Answer | null = () => null) {
  return install((r) => {
    const custom = overrides(r);
    if (custom) return custom;
    if (r.url === "/api/v1/session") return { status: 200, body: session() };
    if (r.url === "/api/v1/servers") return { status: 200, body: { servers: [{ id: "s1", name: "Ops" }] } };
    if (r.url === "/api/v1/servers/s1") {
      return { status: 200, body: { id: "s1", name: "Ops", created_at: CREATED, roster: [] } };
    }
    if (r.url === "/api/v1/servers/s1/channels") {
      return { status: 200, body: { channels: [{ id: "c1", server_id: "s1", name: "general", private: false,
        created_at: CREATED }] } };
    }
    const one = /^\/api\/v1\/channels\/c1\/messages\?before=(\d+)&limit=1$/.exec(r.url);
    if (one) {
      const found = (messages() as { stream_sequence: number }[]).filter((m) => m.stream_sequence < Number(one[1]))
        .sort((a, b) => b.stream_sequence - a.stream_sequence).slice(0, 1);
      return { status: 200, body: { messages: found, next_before: null } };
    }
    if (r.url === "/api/v1/channels/c1/messages") {
      return { status: 200, body: { messages: [...messages()].reverse(), next_before: null } };
    }
    return { status: 404, body: { category: "not_found", domain_error: "NotFound", message: "x", request_id: "r" } };
  });
}

type Timer = { callback: () => void; delay: number };

/** Open the channel and complete the handshake: `hello`, then `subscribed` for every subscription sent. Timers
 * are captured, never run on their own. */
async function opened(heads: Record<string, number> = {}, timers: Timer[] = []) {
  const started = await start("/servers/s1/channels/c1", (clock) =>
    clock.setScheduler((callback, delay) => { timers.push({ callback, delay }); return () => undefined; }));
  const socket = StubSocket.latest;
  socket.push({ type: "hello", protocol: 1, connection_id: "x", release_version: "0.1.0" });
  await flushPromises();
  for (const frame of socket.subscriptions()) {
    const stream = frame.stream as { kind: string; id: string };
    socket.push({ type: "subscribed", stream, head: heads[`${stream.kind}:${stream.id}`] ?? 1 });
  }
  await flushPromises();
  return { ...started, socket };
}

const bodies = (wrapper: { findAll: (s: string) => { text: () => string }[] }) =>
  wrapper.findAll(".message .body").map((b) => b.text());

beforeEach(() => window.history.replaceState(null, "", "/"));
afterEach(() => {
  unmount();
  vi.unstubAllGlobals();
});

describe("P24 — subscriptions", () => {
  it("follows the account stream, every listed server, and the open channel", async () => {
    backend(() => [message("m1", 1)]);
    const { socket } = await opened();
    const streams = socket.subscriptions().map((f) => f.stream);
    expect(streams).toEqual(expect.arrayContaining([
      { kind: "account", id: "acct-1" }, { kind: "server", id: "s1" }, CHANNEL,
    ]));
  });
});

describe("T14 — duplicates are applied once", () => {
  it("applies a repeated created and edited event once, and ignores a replay at the position", async () => {
    let history = [message("m1", 1)];
    const requests = backend(() => history);
    const { wrapper, socket } = await opened({ "channel:c1": 1 });
    history = [...history, message("m2", 2)];
    const created = event("message.created", 2, { message: "m2", channel: "c1" });
    socket.push(created);
    socket.push(created); // the same event_id again
    await flushPromises();
    history = [message("m1", 1), message("m2", 2, { body: "edited body", edited_at: CREATED })];
    const edited = event("message.edited", 3, { message: "m2", channel: "c1" });
    socket.push(edited);
    socket.push(edited);
    socket.push(event("message.created", 3, { message: "m9", channel: "c1" })); // at the position: ignored
    await flushPromises();
    expect(bodies(wrapper)).toEqual(["body of m1", "edited body"]);
    expect(requests.filter((r) => r.url.includes("limit=1"))).toHaveLength(2); // one fetch per applied event
  });
});

describe("T15 — bodies come from HTTP and leave on deletion", () => {
  it("fetches a created message with before = sequence + 1, limit = 1, and refetches an edit", async () => {
    let history = [message("m1", 1)];
    const requests = backend(() => history);
    const { wrapper, socket } = await opened({ "channel:c1": 1 });
    history = [...history, message("m2", 2, { body: "a new body" })];
    socket.push(event("message.created", 2, { message: "m2", channel: "c1" }));
    await flushPromises();
    expect(requests.at(-1)?.url).toBe("/api/v1/channels/c1/messages?before=3&limit=1");
    expect(bodies(wrapper)).toContain("a new body");
    history = [message("m1", 1, { body: "m1 changed", edited_at: CREATED }), history[1]];
    socket.push(event("message.edited", 3, { message: "m1", channel: "c1" }));
    await flushPromises();
    expect(requests.at(-1)?.url).toBe("/api/v1/channels/c1/messages?before=2&limit=1"); // its own sequence
    expect(bodies(wrapper)).toContain("m1 changed");
  });

  it("removes a deleted body before any further request", async () => {
    const requests = backend(() => [message("m1", 1, { body: "soon gone" })]);
    const { wrapper, socket } = await opened({ "channel:c1": 1 });
    const before = requests.length;
    socket.push(event("message.deleted", 2, { message: "m1", channel: "c1" }));
    await flushPromises();
    expect(requests.length).toBe(before);
    expect(wrapper.text()).not.toContain("soon gone");
    expect(wrapper.find('[data-id="m1"] .placeholder').text()).toBe("Message deleted");
  });

  it("does not fetch the sender's own message again", async () => {
    const requests = backend(() => [message("m1", 1)], (r) =>
      r.method === "POST" ? { status: 201, body: message("m2", 2, { body: "mine" }) } : null);
    const { wrapper, socket } = await opened({ "channel:c1": 1 });
    await wrapper.find(".composer textarea").setValue("mine");
    await wrapper.find(".composer").trigger("submit");
    await flushPromises();
    socket.push(event("message.created", 2, { message: "m2", channel: "c1" }));
    await flushPromises();
    expect(requests.filter((r) => r.url.includes("limit=1"))).toHaveLength(0);
    expect(wrapper.findAll('[data-id="m2"]')).toHaveLength(1);
  });
});

describe("T16 — resync", () => {
  it("subscribes without after, then reads the newest page; an event in between is shown once", async () => {
    let history = [message("m1", 1), message("m2", 2)];
    const requests = backend(() => history);
    const { wrapper, socket } = await opened({ "channel:c1": 2 });
    socket.push(event("message.created", 5, { message: "m5", channel: "c1" })); // a gap: 3 and 4 are missing
    await flushPromises();
    const resub = socket.subscriptions().at(-1)!;
    expect(resub).toEqual({ type: "subscribe", stream: CHANNEL }); // no `after`
    history = [message("m1", 1), message("m2", 2), message("m3", 3), message("m4", 4), message("m5", 5)];
    socket.push({ type: "subscribed", stream: CHANNEL, head: 5 });
    await flushPromises();
    expect(requests.at(-1)?.url).toBe("/api/v1/channels/c1/messages"); // the newest page
    history = [...history, message("m6", 6)];
    socket.push(event("message.created", 6, { message: "m6", channel: "c1" })); // later events arrive live
    await flushPromises();
    expect(wrapper.findAll(".message").map((m) => m.attributes("data-id"))).toEqual(["m1", "m2", "m3", "m4", "m5", "m6"]);
  });

  it("resyncs on replay_unavailable, for a channel and a conversation, reading each newest page", async () => {
    const requests = backend(() => [message("m1", 1)], (r) =>
      r.url === "/api/v1/conversations/d1/messages" ? { status: 200, body: { messages: [message("dm1", 1)],
        next_before: null } } : null);
    const { socket } = await opened({ "channel:c1": 1 });
    const { live } = await import("../src/live");
    (await import("../src/stores/messages")).registerContainer("d1", "conversation");
    const dm = { kind: "conversation", id: "d1" };
    live.subscribe(dm as never);
    for (const stream of [CHANNEL, dm]) {
      socket.push({ type: "replay_unavailable", stream, domain_error: "ReplayUnavailable", head: 9 });
      await flushPromises();
      expect(socket.subscriptions().at(-1)).toEqual({ type: "subscribe", stream });
      const before = requests.length;
      socket.push({ type: "subscribed", stream, head: 9 });
      await flushPromises();
      expect(requests.slice(before).map((r) => r.url)).toContain(`/api/v1/${stream.kind === "channel" ? "channels/c1"
        : "conversations/d1"}/messages`);
    }
  });

  it("shows an event committed between the resubscribe and the read once", async () => {
    let history = [message("m1", 1)];
    const requests = install((r) => {
      if (r.url === "/api/v1/session") return { status: 200, body: session() };
      if (r.url === "/api/v1/servers") return { status: 200, body: { servers: [{ id: "s1", name: "Ops" }] } };
      if (r.url === "/api/v1/servers/s1") return { status: 200, body: { id: "s1", name: "Ops", created_at: CREATED, roster: [] } };
      if (r.url === "/api/v1/servers/s1/channels") {
        return { status: 200, body: { channels: [{ id: "c1", server_id: "s1", name: "general", private: false,
          created_at: CREATED }] } };
      }
      if (r.url.includes("limit=1")) return { status: 200, body: { messages: [message("m3", 3)], next_before: null } };
      return { status: 200, body: { messages: [...history].reverse(), next_before: null } };
    });
    const { wrapper, socket } = await opened({ "channel:c1": 1 });
    socket.push({ type: "replay_unavailable", stream: CHANNEL, domain_error: "ReplayUnavailable", head: 2 });
    await flushPromises();
    history = [message("m1", 1), message("m2", 2), message("m3", 3)]; // the read will already include m3
    socket.push({ type: "subscribed", stream: CHANNEL, head: 2 });
    socket.push(event("message.created", 3, { message: "m3", channel: "c1" })); // committed meanwhile
    await flushPromises();
    expect(wrapper.findAll('[data-id="m3"]')).toHaveLength(1);
    expect(wrapper.findAll(".message").map((m) => m.attributes("data-id"))).toEqual(["m1", "m2", "m3"]);
    expect(requests.some((r) => r.url === "/api/v1/channels/c1/messages")).toBe(true);
  });
});

describe("T17 — close codes and reconnect", () => {
  it("4003 reconnects on the backoff and resyncs every subscribed stream, reading each again", async () => {
    const requests = backend(() => [message("m1", 1)]);
    const timers: Timer[] = [];
    const { socket } = await opened({ "channel:c1": 1 }, timers);
    socket.serverClose(4003);
    await flushPromises();
    timers.at(-1)!.callback();
    const next = StubSocket.latest;
    expect(next).not.toBe(socket);
    await socket_handshake(next, { "channel:c1": 1 });
    await flushPromises();
    expect(next.subscriptions().every((f) => !("after" in f))).toBe(true);
    const after = requests.slice(-6).map((r) => r.url);
    expect(after).toContain("/api/v1/channels/c1/messages"); // the channel's newest page, read again
    expect(after).toContain("/api/v1/servers"); // and the server list for the server stream
  });

  it("never reconnects in a tight loop: the delay grows to its cap while nothing gets through", async () => {
    backend(() => [message("m1", 1)]);
    const timers: Timer[] = [];
    await opened({ "channel:c1": 1 }, timers);
    const delays: number[] = [];
    for (let i = 0; i < 8; i++) {
      StubSocket.latest.push({ type: "hello" }); // the handshake succeeds, then the connection fails again
      StubSocket.latest.serverClose(i % 2 ? 4003 : 1006);
      await flushPromises();
      const timer = timers.at(-1)!;
      delays.push(timer.delay);
      timer.callback();
    }
    const bounds = [1000, 2000, 4000, 8000, 16000, 30000, 30000, 30000];
    delays.forEach((delay, i) => {
      expect(delay).toBeGreaterThanOrEqual(bounds[i] / 2);
      expect(delay).toBeLessThanOrEqual(bounds[i]);
    });
  });

  it("treats a refused handshake as a transport loss", async () => {
    const requests = backend(() => [message("m1", 1)]);
    const timers: Timer[] = [];
    await opened({ "channel:c1": 1 }, timers);
    StubSocket.latest.serverClose(1006);
    await flushPromises();
    timers.at(-1)!.callback();
    const reads = requests.filter((r) => r.url === "/api/v1/session").length;
    StubSocket.latest.serverClose(1006); // closed before any `hello`: the upgrade was refused
    await flushPromises();
    expect(requests.filter((r) => r.url === "/api/v1/session").length).toBe(reads + 1);
    expect(timers.at(-1)!.delay).toBeGreaterThanOrEqual(1000); // the second step of the schedule
  });

  it("a transport close re-reads the session, then reconnects on the backoff with positions", async () => {
    backend(() => [message("m1", 1)]);
    const delays: { callback: () => void; delay: number }[] = [];
    const { socket, wrapper } = await start("/servers/s1/channels/c1", (clock) =>
      clock.setScheduler((callback, delay) => { delays.push({ callback, delay }); return () => undefined; }));
    await socket_handshake(StubSocket.latest, { "channel:c1": 7 });
    await flushPromises();
    void socket;
    const first = StubSocket.latest;
    first.serverClose(1006);
    await flushPromises();
    const retry = delays.at(-1)!;
    expect(retry.delay).toBeGreaterThanOrEqual(500);
    expect(retry.delay).toBeLessThanOrEqual(1000);
    expect(StubSocket.latest).toBe(first); // nothing reconnects before the timer fires
    retry.callback();
    const second = StubSocket.latest;
    second.push({ type: "hello" });
    await flushPromises();
    expect(second.subscriptions()).toContainEqual({ type: "subscribe", stream: CHANNEL, after: 7 });
    expect(wrapper.find(".shell").exists()).toBe(true);
  });

  it("runs the session-end handler instead when the re-read finds no session", async () => {
    let ended = false;
    backend(() => [message("m1", 1)], (r) =>
      ended && r.url === "/api/v1/session" ? refusal(401, "unauthenticated", "SessionRequired") : null);
    const { wrapper } = await opened();
    const count = StubSocket.instances.length;
    ended = true;
    StubSocket.latest.serverClose(1006);
    await flushPromises();
    expect(wrapper.text()).toContain("Sign in to Concord");
    expect(StubSocket.instances.length).toBe(count);
  });

  it("4002 re-reads the session and reconnects at once", async () => {
    const requests = backend(() => [message("m1", 1)]);
    const { socket } = await opened({ "channel:c1": 1 });
    const reads = requests.filter((r) => r.url === "/api/v1/session").length;
    socket.serverClose(4002);
    await flushPromises();
    expect(requests.filter((r) => r.url === "/api/v1/session").length).toBe(reads + 1);
    expect(StubSocket.latest).not.toBe(socket);
  });
});

/** `hello`, then (once it is handled and the subscriptions are sent) `subscribed` for each. */
async function socket_handshake(socket: StubSocket, heads: Record<string, number>): Promise<void> {
  socket.push({ type: "hello" });
  await flushPromises();
  for (const frame of socket.subscriptions()) {
    const stream = frame.stream as { kind: string; id: string };
    socket.push({ type: "subscribed", stream, head: heads[`${stream.kind}:${stream.id}`] ?? 1 });
  }
}

describe("T18 — lost access ends one stream only", () => {
  it("replaces the open channel with a notice, drops its bodies, re-reads the channels, and keeps others", async () => {
    const requests = backend(() => [message("m1", 1, { body: "private words" })]);
    const { wrapper, socket } = await opened({ "channel:c1": 1 });
    const reads = requests.filter((r) => r.url === "/api/v1/servers/s1/channels").length;
    socket.push({ type: "stream_ended", stream: CHANNEL });
    await flushPromises();
    expect(wrapper.text()).toContain("This channel is no longer available.");
    expect(wrapper.text()).not.toContain("private words");
    expect(requests.filter((r) => r.url === "/api/v1/servers/s1/channels").length).toBe(reads + 1);
    expect(socket.closed).toBe(false); // the connection stays open (WS-9)
    socket.push({ ...event("channel.created", 2, { channel: "c9" }), stream_kind: "server", stream_id: "s1" });
    await flushPromises();
    expect(requests.filter((r) => r.url === "/api/v1/servers/s1/channels").length).toBe(reads + 2);
  });

  it("keeps the notice when the channel also leaves the list, while a conversation stream keeps applying", async () => {
    let listed = true;
    const requests = backend(() => [message("m1", 1)], (r) => {
      if (r.url === "/api/v1/servers/s1/channels") {
        return { status: 200, body: { channels: listed ? [{ id: "c1", server_id: "s1", name: "general",
          private: false, created_at: CREATED }] : [] } };
      }
      if (r.url.startsWith("/api/v1/conversations/d1/messages")) {
        return { status: 200, body: { messages: [message("dm2", 2, { body: "a direct message" })], next_before: null } };
      }
      return null;
    });
    const { wrapper, socket } = await opened({ "channel:c1": 1 });
    const { live } = await import("../src/live");
    const store = await import("../src/stores/messages");
    store.registerContainer("d1", "conversation");
    live.subscribe({ kind: "conversation", id: "d1" });
    socket.push({ type: "subscribed", stream: { kind: "conversation", id: "d1" }, head: 1 });
    await flushPromises();
    listed = false;
    socket.push({ type: "stream_ended", stream: CHANNEL });
    await flushPromises();
    expect(wrapper.text()).toContain("This channel is no longer available.");
    socket.push({ ...event("message.created", 2, { message: "dm2", conversation: "d1" }),
      stream_kind: "conversation", stream_id: "d1" });
    await flushPromises();
    expect(requests.at(-1)?.url).toBe("/api/v1/conversations/d1/messages?before=3&limit=1");
    expect(store.messagesOf("d1").map((m) => m.body)).toEqual(["a direct message"]);
    expect(socket.closed).toBe(false);
  });

  it("treats subscribe_refused the same way", async () => {
    backend(() => [message("m1", 1)]);
    const { wrapper, socket } = await opened({ "channel:c1": 1 });
    socket.push({ type: "subscribe_refused", stream: CHANNEL, domain_error: "NotFound" });
    await flushPromises();
    expect(wrapper.text()).toContain("This channel is no longer available.");
  });
});

describe("T19 — unknown events are ignorable (M2g)", () => {
  it("skips an unknown type but advances, and refetches a newer version of a known one", async () => {
    let history = [message("m1", 1)];
    const requests = backend(() => history);
    const info = vi.spyOn(console, "info").mockImplementation(() => undefined);
    const { wrapper, socket } = await opened({ "channel:c1": 1 });
    socket.push(event("reaction.added", 2, { message: "m1", channel: "c1" }));
    history = [...history, message("m3", 3)];
    socket.push(event("message.created", 3, { message: "m3", channel: "c1" }));
    await flushPromises();
    expect(bodies(wrapper)).toEqual(["body of m1", "body of m3"]); // applied: no gap was detected
    expect(info).toHaveBeenCalledTimes(1);
    const before = requests.length;
    socket.push(event("message.edited", 4, { message: "m1", channel: "c1" }, { event_version: 2 }));
    await flushPromises();
    expect(requests.slice(before).map((r) => r.url)).toEqual(["/api/v1/channels/c1/messages?before=2&limit=1"]);
    expect(socket.closed).toBe(false);
    expect(wrapper.find('[role="alert"]').exists()).toBe(false);
    socket.push({ type: "some_future_frame" }); // an unknown frame type is ignored
    await flushPromises();
    expect(socket.closed).toBe(false);
  });
});

describe("T20 — control events refresh lists", () => {
  const control = (type: string, subject: Record<string, string>, sequence: number) =>
    ({ ...event(type, sequence, subject), stream_kind: "server", stream_id: "s1" });

  it("channel.created re-reads the channel list; role events re-read the roster", async () => {
    let bobPosition = "member";
    const requests = backend(() => [message("m1", 1)], (r) => (r.url === "/api/v1/servers/s1" ? { status: 200, body: {
      id: "s1", name: "Ops", created_at: CREATED, roster: [{ account_id: "acct-2", username: "bob", display_name: "Bob",
        position: bobPosition, server_administrator: bobPosition === "administrator" }] } } : null));
    const { socket, wrapper } = await opened({ "server:s1": 1 });
    const reads = () => requests.filter((r) => r.url === "/api/v1/servers/s1").length;
    const channelReads = () => requests.filter((r) => r.url === "/api/v1/servers/s1/channels").length;
    const [r0, c0] = [reads(), channelReads()];
    socket.push(control("channel.created", { channel: "c2" }, 2));
    await flushPromises();
    expect(channelReads()).toBe(c0 + 1);
    bobPosition = "administrator";
    socket.push(control("role.appointed", { account: "acct-2" }, 3));
    await flushPromises();
    expect(reads()).toBe(r0 + 2);
    // The roster shows the appointment; the administrator controls themselves arrive with stage 5.
    expect(wrapper.find(".members").text()).toContain("Administrator");
  });

  it("membership.removed for the current account removes the server", async () => {
    let listed = true;
    backend(() => [message("m1", 1)], (r) =>
      r.url === "/api/v1/servers" ? { status: 200, body: { servers: listed ? [{ id: "s1", name: "Ops" }] : [] } } : null);
    const { wrapper, socket, router } = await opened({ "server:s1": 1 });
    listed = false;
    socket.push(control("membership.removed", { account: "acct-1" }, 2));
    await flushPromises();
    expect(wrapper.find('.rail a[aria-label="Ops"]').exists()).toBe(false);
    expect(router.currentRoute.value.name).toBe("home");
  });
});

describe("P26 — a deletion is final, whatever order reads and events arrive in", () => {
  it("a stale resync read does not bring back a deleted body", async () => {
    const stale = [message("m1", 1, { body: "should stay gone" })];
    backend(() => stale);
    const { wrapper, socket } = await opened({ "channel:c1": 1 });
    socket.push({ type: "replay_unavailable", stream: CHANNEL, domain_error: "ReplayUnavailable", head: 1 });
    await flushPromises();
    socket.push({ type: "subscribed", stream: CHANNEL, head: 1 }); // starts the resync's read
    socket.push(event("message.deleted", 2, { message: "m1", channel: "c1" })); // arrives while the read is in flight
    await flushPromises();
    expect(wrapper.text()).not.toContain("should stay gone");
  });

  it("a fetch that lands after the deletion of a just-created message stays a placeholder", async () => {
    let history = [message("m1", 1)];
    backend(() => history);
    const { wrapper, socket } = await opened({ "channel:c1": 1 });
    history = [...history, message("m2", 2, { body: "created then deleted" })];
    socket.push(event("message.created", 2, { message: "m2", channel: "c1" }));
    socket.push(event("message.deleted", 3, { message: "m2", channel: "c1" }));
    await flushPromises();
    expect(wrapper.text()).not.toContain("created then deleted");
  });

  it("an older copy never replaces a newer edit", async () => {
    const store = await import("../src/stores/messages");
    store.upsert("cx", message("m1", 1, { body: "edited", edited_at: "2026-11-29T12:05:00Z" }));
    store.upsert("cx", message("m1", 1, { body: "original" }));
    expect(store.messagesOf("cx")[0].body).toBe("edited");
  });
});

/** A response the test releases when it chooses. */
function held() {
  let release: () => void = () => undefined;
  const gate = new Promise<void>((resolve) => { release = resolve; });
  return { gate, release: () => release() };
}

function fixture(r: Recorded, page: () => unknown[], single: () => unknown[]): Answer | null {
  if (r.url === "/api/v1/session") return { status: 200, body: session() };
  if (r.url === "/api/v1/servers") return { status: 200, body: { servers: [{ id: "s1", name: "Ops" }] } };
  if (r.url === "/api/v1/servers/s1") return { status: 200, body: { id: "s1", name: "Ops", created_at: CREATED, roster: [] } };
  if (r.url === "/api/v1/servers/s1/channels") {
    return { status: 200, body: { channels: [{ id: "c1", server_id: "s1", name: "general", private: false,
      created_at: CREATED }] } };
  }
  if (r.url.includes("limit=1")) return { status: 200, body: { messages: single(), next_before: null } };
  if (r.url === "/api/v1/channels/c1/messages") return { status: 200, body: { messages: page(), next_before: null } };
  return null;
}

describe("P24, P28 — the first open of a channel", () => {
  it("applies an event that arrives while the first page is still loading", async () => {
    const first = held();
    let firstPage = true;
    install(async (r) => {
      if (r.url === "/api/v1/channels/c1/messages" && firstPage) {
        firstPage = false;
        await first.gate; // the snapshot was taken before m2 committed
        return { status: 200, body: { messages: [message("m1", 1)], next_before: null } };
      }
      return fixture(r, () => [message("m1", 1)], () => [message("m2", 2)])!;
    });
    const { wrapper } = await start("/servers/s1/channels/c1");
    const socket = StubSocket.latest;
    await socket_handshake(socket, { "channel:c1": 1 });
    socket.push(event("message.created", 2, { message: "m2", channel: "c1" })); // delivered before the page lands
    await flushPromises();
    first.release();
    await flushPromises();
    expect(wrapper.findAll(".message").map((m) => m.attributes("data-id"))).toEqual(["m1", "m2"]);
  });
});

describe("The frame queue", () => {
  it("keeps applying events after a lost-access handler fails", async () => {
    let failServers = false;
    install((r) => (failServers && r.url === "/api/v1/servers"
      ? { status: 500, body: { category: "internal", message: "x", request_id: "r" } }
      : fixture(r, () => [message("m1", 1)], () => [message("m2", 2)])!));
    const { wrapper } = await start("/servers/s1/channels/c1");
    const socket = StubSocket.latest;
    await socket_handshake(socket, { "channel:c1": 1 });
    await flushPromises();
    failServers = true;
    socket.push({ type: "stream_ended", stream: { kind: "server", id: "s1" } }); // its handler's read fails
    socket.push(null as unknown as Record<string, unknown>); // and a frame that parses to null
    socket.push(event("message.created", 2, { message: "m2", channel: "c1" }));
    await flushPromises();
    // The server's view is gone with its stream, but the channel's event was still handled.
    const store = await import("../src/stores/messages");
    expect(store.messagesOf("c1").map((m) => m.id)).toContain("m2");
    void wrapper;
  });

  it("a 4003 during a resync's read still resyncs after reconnecting", async () => {
    const read = held();
    let holdRead = false;
    const requests = install(async (r) => {
      if (holdRead && r.url === "/api/v1/channels/c1/messages") {
        holdRead = false;
        await read.gate;
      }
      return fixture(r, () => [message("m1", 1)], () => [])!;
    });
    const timers: Timer[] = [];
    await start("/servers/s1/channels/c1", (clock) =>
      clock.setScheduler((callback, delay) => { timers.push({ callback, delay }); return () => undefined; }));
    const socket = StubSocket.latest;
    await socket_handshake(socket, { "channel:c1": 1 });
    await flushPromises();
    socket.push({ type: "replay_unavailable", stream: CHANNEL, domain_error: "ReplayUnavailable", head: 5 });
    await flushPromises();
    holdRead = true;
    socket.push({ type: "subscribed", stream: CHANNEL, head: 5 }); // the resync's read starts and hangs
    await flushPromises();
    socket.serverClose(4003); // while that read is in flight
    read.release();
    await flushPromises();
    timers.at(-1)!.callback();
    const next = StubSocket.latest;
    const reads = requests.filter((r) => r.url === "/api/v1/channels/c1/messages").length;
    await socket_handshake(next, { "channel:c1": 9 });
    await flushPromises();
    expect(next.subscriptions()).toContainEqual({ type: "subscribe", stream: CHANNEL }); // no `after`
    expect(requests.filter((r) => r.url === "/api/v1/channels/c1/messages").length).toBe(reads + 1);
  });

  it("drops frames still queued from a socket let go at session end", async () => {
    const requests = install((r) => fixture(r, () => [message("m1", 1)], () => [message("m2", 2)])!);
    const { session: s } = await start("/servers/s1/channels/c1");
    const socket = StubSocket.latest;
    await socket_handshake(socket, { "channel:c1": 1 });
    socket.push(event("message.created", 2, { message: "m2", channel: "c1" }));
    s.endSession(); // before the queued frame is handled
    await flushPromises();
    expect(requests.some((r) => r.url.includes("limit=1"))).toBe(false);
  });

  it("starts the backoff over after a connection that stayed up, even a quiet one", async () => {
    install((r) => fixture(r, () => [message("m1", 1)], () => [])!);
    const timers: Timer[] = [];
    let time = 1_000_000;
    await start("/servers/s1/channels/c1", (clock) => {
      clock.setClock(() => time);
      clock.setScheduler((callback, delay) => { timers.push({ callback, delay }); return () => undefined; });
    });
    for (let i = 0; i < 4; i++) { // four quick failures climb the schedule
      StubSocket.latest.push({ type: "hello" });
      StubSocket.latest.serverClose(1006);
      await flushPromises();
      timers.at(-1)!.callback();
    }
    StubSocket.latest.push({ type: "hello" });
    await flushPromises();
    time += 61_000; // a minute of a quiet but working connection
    StubSocket.latest.serverClose(1006);
    await flushPromises();
    expect(timers.at(-1)!.delay).toBeLessThanOrEqual(1000); // back to the first step
  });
});

describe("P9 — a read in flight at session end writes nothing afterwards", () => {
  it("drops a fetch result that lands after sign-out", async () => {
    const pending = held();
    let holdFetch = false;
    install(async (r) => {
      if (holdFetch && r.url.includes("limit=1")) {
        holdFetch = false;
        await pending.gate;
      }
      return fixture(r, () => [message("m1", 1)], () => [message("m2", 2, { body: "late body" })])!;
    });
    const { session: s } = await start("/servers/s1/channels/c1");
    const socket = StubSocket.latest;
    await socket_handshake(socket, { "channel:c1": 1 });
    holdFetch = true;
    socket.push(event("message.created", 2, { message: "m2", channel: "c1" })); // its fetch starts and hangs
    await flushPromises();
    s.endSession();
    pending.release();
    await flushPromises();
    const store = await import("../src/stores/messages");
    expect(store.messagesOf("c1")).toEqual([]);
  });
});
