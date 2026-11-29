// `10` stage 7: instance administration (T26) and audited reads being explicit (T27).
import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { start, unmount } from "./app";
import { install, refusal, session, type Recorded } from "./stub";

const CREATED = "2026-11-29T12:00:00Z";
type Answer = ReturnType<Parameters<typeof install>[0]>;

function backend(administrator: boolean, overrides: (r: Recorded) => Answer | null = () => null) {
  return install((r) => {
    const custom = overrides(r);
    if (custom) return custom;
    if (r.url === "/api/v1/session") return { status: 200, body: session({ instance_administrator: administrator }) };
    if (!administrator && r.url.startsWith("/api/v1/admin/")) return refusal(403, "forbidden", "Forbidden");
    if (r.url === "/api/v1/servers") return { status: 200, body: { servers: [{ id: "s1", name: "Ops" }] } };
    if (r.url === "/api/v1/servers/s1") {
      return { status: 200, body: { id: "s1", name: "Ops", created_at: CREATED, roster: [] } };
    }
    if (r.url === "/api/v1/servers/s1/channels") {
      return { status: 200, body: { channels: [{ id: "c1", server_id: "s1", name: "general", private: false,
        created_at: CREATED, can_manage: false }] } };
    }
    if (r.url.includes("/messages")) {
      return { status: 200, body: { messages: [{ id: "m1", stream_sequence: 1, body: "edited body",
        created_at: CREATED, edited_at: CREATED, deleted: false,
        author: { kind: "account", account_id: "acct-2", username: "bob", display_name: "Bob" } }], next_before: null } };
    }
    if (r.url === "/api/v1/admin/servers-needing-recovery") {
      return { status: 200, body: { servers: [{ id: "s9", name: "Orphaned" }] } };
    }
    if (r.url === "/api/v1/servers/s9/recovery/members") {
      return { status: 200, body: { members: [{ account_id: "acct-2", username: "bob", display_name: "Bob" }] } };
    }
    if (r.url === "/api/v1/admin/audit-records" || r.url.startsWith("/api/v1/admin/audit-records?")) {
      return { status: 200, body: { records: [{ id: "r1", occurred_at: CREATED, actor_kind: "account",
        actor_id: "acct-1", action: "session_end_by_administrator", target_type: "account", target_id: "acct-2",
        server_id: null, outcome: "succeeded" }], next_cursor: null } };
    }
    if (r.url === "/api/v1/accounts/by-username/bob") {
      return { status: 200, body: { id: "acct-2", username: "bob", display_name: "Bob" } };
    }
    if (r.url === "/api/v1/accounts/by-username/carol") {
      return { status: 200, body: { id: "acct-3", username: "carol", display_name: "Carol" } };
    }
    if (r.url === "/api/v1/accounts/acct-2/sessions" && r.method === "GET") {
      return { status: 200, body: { sessions: [{ id: "x1", client: "Firefox on Linux", created_at: CREATED,
        last_used_at: CREATED, current: false }] } };
    }
    if (r.url === "/api/v1/conversations") return { status: 200, body: { conversations: [] } };
    if (r.url === "/api/v1/conversations/d1") {
      return { status: 200, body: { id: "d1", created_at: CREATED, last_activity_at: CREATED, read_only: false,
        peer: { account_id: "acct-2", username: "bob", display_name: "Bob" } } };
    }
    if (r.method !== "GET") return { status: 204 };
    return refusal(404, "not_found", "NotFound");
  });
}

const audited = (requests: Recorded[]) => requests.filter((r) =>
  r.url.includes("/versions") || r.url.startsWith("/api/v1/admin/direct-messages"));

beforeEach(() => window.history.replaceState(null, "", "/"));
afterEach(() => {
  unmount();
  vi.unstubAllGlobals();
});

describe("T26 — instance administration (UI-1)", () => {
  it("with the flag set, the create-server control and the administration link show", async () => {
    backend(true);
    const { wrapper } = await start("/");
    expect(wrapper.find('a[aria-label="Create a server"]').exists()).toBe(true);
    expect(wrapper.find('a[href="/admin"]').exists()).toBe(true);
  });

  it("with it unset neither shows, and a direct visit shows the refusal", async () => {
    backend(false);
    const { wrapper } = await start("/admin/audit");
    expect(wrapper.find('a[aria-label="Create a server"]').exists()).toBe(false);
    expect(wrapper.find('a[href="/admin"]').exists()).toBe(false);
    expect(wrapper.find('[role="alert"]').text()).toBe("You can't do that.");
  });

  it("recovery lists names and members only, and sends a pick or a self-join", async () => {
    const requests = backend(true);
    vi.stubGlobal("confirm", () => true);
    const { wrapper } = await start("/admin/recovery");
    expect(wrapper.text()).toContain("Orphaned");
    await wrapper.find('[data-server="s9"] button').trigger("click"); // show members
    await flushPromises();
    expect(wrapper.text()).toContain("@bob");
    expect(requests.some((r) => r.url.includes("/messages"))).toBe(false); // names and members only, no content
    const pick = wrapper.findAll('[data-server="s9"] button').find((b) => b.text() === "Make Administrator")!;
    await pick.trigger("click");
    await flushPromises();
    expect(requests.find((r) => r.method === "POST")?.body).toEqual({ account: "acct-2" });
    const self = wrapper.findAll('[data-server="s9"] button').find((b) => b.text().includes("myself"))!;
    await self.trigger("click");
    await flushPromises();
    expect(requests.filter((r) => r.method === "POST").at(-1)?.body).toEqual({ account: "acct-1" });
  });

  it.each([
    ["RecoveryNotRequired", "conflict", "no longer needs recovery"],
    ["RecoveryTargetUnusable", "conflict", "can't be made Administrator"],
  ])("shows %s", async (identifier, category, text) => {
      backend(true, (r) => (r.method === "POST" && r.url === "/api/v1/servers/s9/recovery"
        ? refusal(409, category, identifier) : null));
      vi.stubGlobal("confirm", () => true);
      const { wrapper } = await start("/admin/recovery");
      await wrapper.findAll('[data-server="s9"] button').find((b) => b.text().includes("myself"))!.trigger("click");
      await flushPromises();
      expect(wrapper.find('[role="alert"]').text()).toContain(text);
    });

  it.each([
    ["/admin/sessions", { username: "bob" }],
    ["/admin/direct-messages", { first: "bob", second: "carol" }],
  ])("without the flag, %s spends no resolution and shows the refusal", async (path, inputs) => {
    const requests = backend(false);
    const { wrapper } = await start(path);
    for (const [name, value] of Object.entries(inputs)) await wrapper.find(`input[name="${name}"]`).setValue(value);
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(wrapper.find('[role="alert"]').text()).toBe("You can't do that.");
    expect(requests.some((r) => r.url.startsWith("/api/v1/accounts/by-username/"))).toBe(false);
  });

  it("ending an account's sessions shows a confirmation step first", async () => {
    const requests = backend(true);
    let asked = 0;
    vi.stubGlobal("confirm", () => { asked += 1; return false; });
    const { wrapper } = await start("/admin/sessions");
    await wrapper.find('input[name="username"]').setValue("bob");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(wrapper.text()).toContain("Firefox on Linux");
    await wrapper.findAll("button").find((b) => b.text() === "End every session")!.trigger("click");
    await flushPromises();
    expect(asked).toBe(1);
    expect(requests.filter((r) => r.method === "DELETE")).toEqual([]);
    vi.stubGlobal("confirm", () => { asked += 1; return true; });
    await wrapper.findAll(".sessions button").find((b) => b.text() === "End")!.trigger("click");
    await flushPromises();
    expect(asked).toBe(2); // confirmed before the single ending too
    expect(requests.find((r) => r.method === "DELETE")?.url).toBe("/api/v1/accounts/acct-2/sessions/x1");
  });
});

describe("T27 — audited reads are explicit", () => {
  it("opening server messages, DMs, and the audit page makes no audited read", async () => {
    const requests = backend(true);
    const { wrapper, router } = await start("/servers/s1/channels/c1");
    expect(wrapper.find('[data-id="m1"]').text()).toContain("edited body"); // the edited server message is open
    // An edited server message and an edited DM are opened, as an instance administrator, with no version read.
    for (const path of ["/dms", "/dms/d1", "/admin", "/admin/audit", "/admin/direct-messages", "/admin/recovery"]) {
      await router.push(path);
      await flushPromises();
      if (path === "/dms/d1") expect(wrapper.find('[data-id="m1"]').text()).toContain("edited body"); // the edited DM
    }
    expect(audited(requests)).toEqual([]);
  });

  it("the DM view and its previous versions are read only on request", async () => {
    const requests = backend(true, (r) => {
      if (r.url.startsWith("/api/v1/admin/direct-messages")) {
        return { status: 200, body: { conversation_id: "d1", next_before: null, participants: [
          { account_id: "acct-2", username: "bob", display_name: "Bob" },
          { account_id: "acct-3", username: "carol", display_name: "Carol" }],
        messages: [{ id: "m5", stream_sequence: 1, body: "a private note", created_at: CREATED, edited_at: CREATED,
          deleted: false, author: { kind: "account", account_id: "acct-2", username: "bob", display_name: "Bob" } }] } };
      }
      if (r.url === "/api/v1/messages/m5/versions") {
        return { status: 200, body: { versions: [{ version: 1, body: "the draft", replaced_at: CREATED }] } };
      }
      return null;
    });
    const { wrapper } = await start("/admin/direct-messages");
    expect(audited(requests)).toEqual([]);
    await wrapper.find('input[name="first"]').setValue("bob");
    await wrapper.find('input[name="second"]').setValue("carol");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(audited(requests).map((r) => r.url)).toEqual(["/api/v1/admin/direct-messages?accounts=acct-2%2Cacct-3"]);
    expect(wrapper.text()).toContain("a private note");
    await wrapper.findAll("button").find((b) => b.text() === "Previous versions")!.trigger("click");
    await flushPromises();
    expect(audited(requests).map((r) => r.url)).toEqual([
      "/api/v1/admin/direct-messages?accounts=acct-2%2Cacct-3", "/api/v1/messages/m5/versions"]);
    expect(wrapper.find(".versions").text()).toContain("the draft");
  });
});
