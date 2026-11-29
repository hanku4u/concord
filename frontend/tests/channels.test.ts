// `10` stage 2: T9 to T11, T13, T26's create-server clause, and T3 on the message composer.
import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { start, unmount } from "./app";
import { install, refusal, session, type Recorded } from "./stub";

const CREATED = "2026-11-29T12:00:00Z";

function message(id: string, sequence: number, overrides: Record<string, unknown> = {}) {
  return {
    id, stream_sequence: sequence, body: `body of ${id}`, created_at: CREATED, edited_at: null, deleted: false,
    author: { kind: "account", account_id: "acct-1", username: "alice", display_name: "Alice" }, ...overrides,
  };
}

type Answer = ReturnType<Parameters<typeof install>[0]>;

/** A small backend: one server with two channels, and a scriptable message route. */
function backend(overrides: (r: Recorded) => Answer | null = () => null, flags: Record<string, unknown> = {}) {
  return install((r) => {
    const custom = overrides(r);
    if (custom) return custom;
    if (r.url === "/api/v1/session") return { status: 200, body: session(flags) };
    if (r.url === "/api/v1/servers") return { status: 200, body: { servers: [{ id: "s1", name: "Ops Team" }] } };
    if (r.url === "/api/v1/servers/s1") {
      return { status: 200, body: { id: "s1", name: "Ops Team", created_at: CREATED, roster: [
        { account_id: "acct-1", username: "alice", display_name: "Alice", position: "administrator",
          server_administrator: true },
        { account_id: "acct-2", username: "bob", display_name: "Bob", position: "member", server_administrator: false },
      ] } };
    }
    if (r.url === "/api/v1/servers/s1/channels") {
      return { status: 200, body: { channels: [
        { id: "c1", server_id: "s1", name: "general", private: false, created_at: CREATED },
        { id: "c3", server_id: "s1", name: "alpha", private: false, created_at: CREATED }, // not sorted by the client
        { id: "c2", server_id: "s1", name: "secret", private: true, created_at: CREATED },
      ] } };
    }
    if (r.url === "/api/v1/channels/c1/messages" && r.method === "GET") {
      return { status: 200, body: { messages: [message("m1", 1)], next_before: null } };
    }
    return { status: 404, body: { category: "not_found", domain_error: "NotFound", message: "x", request_id: "r" } };
  });
}

beforeEach(() => window.history.replaceState(null, "", "/"));
afterEach(() => {
  unmount();
  vi.unstubAllGlobals();
});

describe("T9 — server navigation", () => {
  it("renders servers, channels in order with private marked, and the roster; a channel loads its newest page", async () => {
    const requests = backend();
    const { wrapper, router } = await start("/servers/s1");
    expect(wrapper.find(".rail").text()).toContain("OT");
    expect(wrapper.find('.rail a[aria-label="Ops Team"]').exists()).toBe(true);
    expect(wrapper.findAll(".channels li").map((li) => li.text().replace(/\s+/g, " "))).toEqual([
      "# general", "# alpha", "# secret private",
    ]);
    expect(wrapper.find(".members").text()).toContain("Alice@aliceAdministrator");
    expect(wrapper.find(".members").text()).toContain("Bob@bob");
    expect(router.currentRoute.value.params.channel).toBe("c1"); // opened on the first channel returned
    expect(requests.some((r) => r.url === "/api/v1/channels/c1/messages")).toBe(true);
    expect(wrapper.find(".message .body").text()).toBe("body of m1");
  });

  it("loads a channel's newest page when it is selected", async () => {
    const requests = backend((r) =>
      r.url === "/api/v1/channels/c3/messages" ? { status: 200, body: { messages: [message("a1", 1)],
        next_before: null } } : null);
    const { wrapper, router } = await start("/servers/s1");
    await wrapper.findAll(".channels a")[1].trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.params.channel).toBe("c3");
    expect(requests.some((r) => r.url === "/api/v1/channels/c3/messages")).toBe(true);
    expect(wrapper.find('[data-id="a1"]').exists()).toBe(true);
  });
});

describe("T10 — history paging and placeholders", () => {
  it("follows next_before until null, and shows the deleted placeholder with author and time", async () => {
    const requests = backend((r) => {
      if (r.url === "/api/v1/channels/c1/messages") {
        return { status: 200, body: { messages: [message("m5", 5), message("m4", 4, { deleted: true, body: null })],
          next_before: 4 } };
      }
      if (r.url === "/api/v1/channels/c1/messages?before=4") {
        return { status: 200, body: { messages: [message("m3", 3)], next_before: null } };
      }
      return null;
    });
    const { wrapper } = await start("/servers/s1/channels/c1");
    const deleted = wrapper.find('[data-id="m4"]');
    expect(deleted.find(".placeholder").text()).toBe("Message deleted");
    expect(deleted.find("strong").text()).toBe("Alice @alice"); // the name, then the @username (Q3c; P34)
    expect(deleted.find("time").exists()).toBe(true);
    expect(deleted.find(".body").exists()).toBe(false);
    await wrapper.find("button.older").trigger("click");
    await flushPromises();
    expect(requests.some((r) => r.url === "/api/v1/channels/c1/messages?before=4")).toBe(true);
    expect(wrapper.findAll(".message").map((m) => m.attributes("data-id"))).toEqual(["m3", "m4", "m5"]);
    expect(wrapper.find("button.older").exists()).toBe(false);
  });
});

describe("T11 — send", () => {
  it("counts code points, not UTF-16 units, and blocks 4,001 before sending", async () => {
    const requests = backend((r) =>
      r.method === "POST" ? { status: 201, body: message("m9", 9, { body: (r.body as { body: string }).body }) } : null,
    );
    const { wrapper } = await start("/servers/s1/channels/c1");
    const composer = wrapper.find(".composer textarea");
    await composer.setValue("😀".repeat(4001)); // 8,002 UTF-16 units
    expect(wrapper.find(".composer button").attributes("disabled")).toBeDefined();
    await wrapper.find(".composer").trigger("submit");
    await flushPromises();
    expect(requests.filter((r) => r.method === "POST")).toHaveLength(0);
    await composer.setValue("😀".repeat(4000)); // 8,000 UTF-16 units, 4,000 code points
    await wrapper.find(".composer").trigger("submit");
    await flushPromises();
    expect(requests.filter((r) => r.method === "POST")).toHaveLength(1);
  });

  it("shows MessageTooLong from the server", async () => {
    backend((r) => (r.method === "POST" ? refusal(422, "validation_failed", "MessageTooLong") : null));
    const { wrapper } = await start("/servers/s1/channels/c1");
    await wrapper.find(".composer textarea").setValue("hello there");
    await wrapper.find(".composer").trigger("submit");
    await flushPromises();
    expect(wrapper.find('[role="alert"]').text()).toBe("That message is too long.");
  });

  it("shows the sent message once, even when its copy arrives again", async () => {
    backend((r) => (r.method === "POST" ? { status: 201, body: message("m9", 9, { body: "just sent" }) } : null));
    const { wrapper } = await start("/servers/s1/channels/c1");
    await wrapper.find(".composer textarea").setValue("just sent");
    await wrapper.find(".composer").trigger("submit");
    await flushPromises();
    const messages = await import("../src/stores/messages");
    messages.upsert("c1", message("m9", 9, { body: "just sent" })); // the later message.created copy (P26)
    await flushPromises();
    expect(wrapper.findAll('[data-id="m9"]')).toHaveLength(1);
    expect((wrapper.find(".composer textarea").element as HTMLTextAreaElement).value).toBe("");
  });
});

describe("T3 on the composer — retry only after CsrfTokenInvalid", () => {
  it("resends once after CsrfTokenInvalid", async () => {
    let refused = false;
    const requests = backend((r) => {
      if (r.method !== "POST") return null;
      if (!refused) {
        refused = true;
        return refusal(403, "forbidden", "CsrfTokenInvalid");
      }
      return { status: 201, body: message("m9", 9, { body: "after a refresh" }) };
    });
    const { wrapper } = await start("/servers/s1/channels/c1");
    await wrapper.find(".composer textarea").setValue("after a refresh");
    await wrapper.find(".composer").trigger("submit");
    await flushPromises();
    expect(requests.filter((r) => r.method === "POST")).toHaveLength(2);
    expect(wrapper.find('[data-id="m9"]').exists()).toBe(true);
  });

  it("never resends a send whose outcome is unknown, and keeps the draft", async () => {
    const requests = backend((r) => (r.method === "POST" ? "drop" : null));
    const { wrapper } = await start("/servers/s1/channels/c1");
    await wrapper.find(".composer textarea").setValue("did this arrive");
    await wrapper.find(".composer").trigger("submit");
    await flushPromises();
    expect(requests.filter((r) => r.method === "POST")).toHaveLength(1);
    expect(wrapper.find('[role="alert"]').text()).toContain("may not have completed");
    expect((wrapper.find(".composer textarea").element as HTMLTextAreaElement).value).toBe("did this arrive");
  });
});

describe("T13 — the edit control follows the window", () => {
  const at = (offsetMs: number) => (clock: typeof import("../src/clock")) =>
    clock.setClock(() => Date.parse(CREATED) + offsetMs);
  const DAY = 24 * 60 * 60 * 1000;

  it("shows Edit at created_at + 23:59:59", async () => {
    backend();
    const { wrapper } = await start("/servers/s1/channels/c1", at(DAY - 1000));
    expect(wrapper.find('[data-id="m1"] .actions').text()).toContain("Edit");
  });

  it("hides Edit at created_at + 24:00:00 and later", async () => {
    for (const offset of [DAY, DAY + 60_000]) {
      backend();
      const { wrapper } = await start("/servers/s1/channels/c1", at(offset));
      expect(wrapper.find('[data-id="m1"] .actions').text()).not.toContain("Edit");
      expect(wrapper.find('[data-id="m1"] .actions').text()).toContain("Delete"); // deletion has no window
      unmount();
    }
  });

  it("hides Edit at the deadline while the view stays open", async () => {
    backend();
    let time = Date.parse(CREATED) + DAY - 1000;
    const scheduled: { callback: () => void; delay: number }[] = [];
    const { wrapper } = await start("/servers/s1/channels/c1", (clock) => {
      clock.setClock(() => time);
      clock.setScheduler((callback, delay) => {
        scheduled.push({ callback, delay });
        return () => undefined;
      });
    });
    expect(wrapper.find('[data-id="m1"] .actions').text()).toContain("Edit");
    expect(scheduled.at(-1)?.delay).toBe(1000); // a re-render at exactly created_at + 24h
    time += 1000;
    scheduled.at(-1)!.callback();
    await flushPromises();
    expect(wrapper.find('[data-id="m1"] .actions').text()).not.toContain("Edit");
  });

  it("shows EditWindowExpired when the clocks disagree", async () => {
    backend((r) => (r.method === "PATCH" ? refusal(403, "forbidden", "EditWindowExpired") : null));
    const { wrapper } = await start("/servers/s1/channels/c1", at(DAY - 1000));
    await wrapper.find('[data-id="m1"] .actions button').trigger("click");
    await wrapper.find(".edit textarea").setValue("too late now");
    await wrapper.find(".edit").trigger("submit");
    await flushPromises();
    expect(wrapper.find('[role="alert"]').text()).toBe("The edit window for that message has closed.");
  });

  it("offers neither control on another account's message", async () => {
    backend((r) => {
      if (r.url === "/api/v1/servers/s1") { // alice is a plain member here: no administrator controls
        return { status: 200, body: { id: "s1", name: "Ops Team", created_at: CREATED, roster: [
          { account_id: "acct-1", username: "alice", display_name: "Alice", position: "member",
            server_administrator: false }] } };
      }
      return r.url === "/api/v1/channels/c1/messages" ? { status: 200, body: { next_before: null,
        messages: [message("m1", 1, { author: { kind: "account", account_id: "acct-2", username: "bob",
          display_name: "Bob" } })] } } : null;
    });
    const { wrapper } = await start("/servers/s1/channels/c1", at(1000));
    expect(wrapper.find('[data-id="m1"] .actions').text()).toBe("");
    expect(wrapper.find('[data-id="m1"] .author .handle').text()).toBe("@bob"); // on hover and focus (Q3c; P34)
  });
});

describe("T26 — the create-server control follows UI-1's flag", () => {
  it("shows the control to an instance administrator", async () => {
    backend(() => null, { instance_administrator: true });
    const { wrapper } = await start("/");
    expect(wrapper.find('a[aria-label="Create a server"]').exists()).toBe(true);
  });

  it("hides it otherwise", async () => {
    backend(() => null, { instance_administrator: false });
    const { wrapper } = await start("/");
    expect(wrapper.find('a[aria-label="Create a server"]').exists()).toBe(false);
  });

  it("creates a server and opens it", async () => {
    const requests = backend((r) =>
      r.method === "POST" && r.url === "/api/v1/servers" ? { status: 201, body: { id: "s1", name: "Ops Team" } } : null,
    { instance_administrator: true });
    const { wrapper, router } = await start("/servers/new");
    await wrapper.find('input[name="name"]').setValue("Ops Team");
    expect((wrapper.find('input[name="first_channel"]').element as HTMLInputElement).value).toBe("general");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(requests.find((r) => r.method === "POST")?.body).toEqual({ name: "Ops Team", first_channel: "general" });
    expect(router.currentRoute.value.params.server).toBe("s1");
  });
});

describe("Own delete and session end", () => {
  it("deletes the author's message after confirmation and shows the placeholder", async () => {
    const requests = backend((r) => (r.method === "DELETE" ? { status: 204 } : null));
    vi.stubGlobal("confirm", () => true); // restored after the test
    const { wrapper } = await start("/servers/s1/channels/c1");
    const actions = wrapper.find('[data-id="m1"] .actions');
    await actions.findAll("button").find((b) => b.text() === "Delete")!.trigger("click");
    await flushPromises();
    expect(requests.some((r) => r.method === "DELETE" && r.url === "/api/v1/messages/m1")).toBe(true);
    expect(wrapper.find('[data-id="m1"] .placeholder').text()).toBe("Message deleted");
    expect(wrapper.find('[data-id="m1"] .body').exists()).toBe(false);
  });

  it("drops servers and message bodies from memory at session end (P9, P33)", async () => {
    backend();
    const { session: s } = await start("/servers/s1/channels/c1");
    const messages = await import("../src/stores/messages");
    const { servers } = await import("../src/stores/servers");
    expect(messages.messagesOf("c1")).toHaveLength(1);
    s.endSession();
    expect(messages.messagesOf("c1")).toEqual([]);
    expect(servers.list).toEqual([]);
    expect(servers.details).toEqual({});
  });
});
