// `10` stage 5, part 2: administration controls (T12, T22, T23), private-channel access (T24), and T27's server part.
import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { start, unmount } from "./app";
import { install, refusal, session, StubSocket, type Recorded } from "./stub";

const CREATED = "2026-11-29T12:00:00Z";
type Answer = ReturnType<Parameters<typeof install>[0]>;
type Who = "admin" | "member" | "creator" | "grantee";

const ACCOUNTS: Record<Who, { id: string; username: string }> = {
  admin: { id: "acct-a", username: "ada" },
  creator: { id: "acct-c", username: "cy" },
  grantee: { id: "acct-g", username: "gus" },
  member: { id: "acct-m", username: "moe" },
};

function rosterEntry(who: Who) {
  const { id, username } = ACCOUNTS[who];
  const admin = who === "admin";
  return { account_id: id, username, display_name: username, position: admin ? "administrator" : "member",
    server_administrator: admin };
}

function message(id: string, sequence: number, author: Who, extra: Record<string, unknown> = {}) {
  const { id: account, username } = ACCOUNTS[author];
  return { id, stream_sequence: sequence, body: `body of ${id}`, created_at: CREATED, edited_at: null, deleted: false,
    author: { kind: "account", account_id: account, username, display_name: username }, ...extra };
}

/** A server with a non-private `general` and a private `secret` created by the creator, seen as `me`. With
 * `creatorAdministers`, the creator also holds the Administrator position. */
function backend(me: Who, overrides: (r: Recorded) => Answer | null = () => null, creatorAdministers = false) {
  const manages = (channel: string) => me === "admin" || (me === "creator" && channel === "c2");
  return install((r) => {
    const custom = overrides(r);
    if (custom) return custom;
    if (r.url === "/api/v1/session") {
      return { status: 200, body: session({ account: { id: ACCOUNTS[me].id, username: ACCOUNTS[me].username,
        display_name: ACCOUNTS[me].username } }) };
    }
    if (r.url === "/api/v1/servers") return { status: 200, body: { servers: [{ id: "s1", name: "Ops" }] } };
    if (r.url === "/api/v1/servers/s1") {
      return { status: 200, body: { id: "s1", name: "Ops", created_at: CREATED,
        roster: (["admin", "creator", "grantee", "member"] as Who[]).map((who) => {
          const entry = rosterEntry(who);
          return who === "creator" && creatorAdministers
            ? { ...entry, position: "administrator", server_administrator: true } : entry;
        }) } };
    }
    if (r.url === "/api/v1/servers/s1/channels") {
      const channels = [{ id: "c1", server_id: "s1", name: "general", private: false, created_at: CREATED,
        can_manage: manages("c1") }];
      if (me !== "member") {
        channels.push({ id: "c2", server_id: "s1", name: "secret", private: true, created_at: CREATED,
          can_manage: manages("c2") });
      }
      return { status: 200, body: { channels } };
    }
    if (r.url === "/api/v1/channels/c2/access") {
      if (!manages("c2")) return me === "grantee" ? refusal(403, "forbidden", "Forbidden")
        : refusal(404, "not_found", "NotFound");
      return { status: 200, body: { grantees: [{ account_id: "acct-g", username: "gus", display_name: "gus" }],
        creator: { account_id: "acct-c", username: "cy", display_name: "cy" }, creator_access_revoked: false } };
    }
    if (r.url.startsWith("/api/v1/channels/c1/messages") || r.url.startsWith("/api/v1/channels/c2/messages")) {
      return { status: 200, body: { messages: [message("m2", 2, "grantee", { edited_at: CREATED }),
        message("m1", 1, me)], next_before: null } };
    }
    if (r.url === "/api/v1/servers/s1/invitations" && r.method === "GET") {
      return { status: 200, body: { invitations: [{ id: "inv1", issuer_account_id: "acct-m", issuer_username: "moe",
        issuer_display_name: "moe", created_at: CREATED, expires_at: CREATED }] } };
    }
    if (r.method !== "GET") return { status: 204 };
    return refusal(404, "not_found", "NotFound");
  });
}

const audited = (requests: Recorded[]) =>
  requests.filter((r) => r.url.includes("/versions") || r.url.includes("/admin/direct-messages"));

beforeEach(() => window.history.replaceState(null, "", "/"));
afterEach(() => {
  unmount();
  vi.unstubAllGlobals();
});

describe("T12 — delete and administrator controls", () => {
  it("an administrator sees delete and previous versions on another member's message, fetched on request", async () => {
    const requests = backend("admin", (r) => (r.url === "/api/v1/messages/m2/versions"
      ? { status: 200, body: { versions: [{ version: 1, body: "the first draft", replaced_at: CREATED }] } } : null));
    const { wrapper } = await start("/servers/s1/channels/c1");
    const actions = wrapper.find('[data-id="m2"] .actions');
    expect(actions.text()).toContain("Delete");
    expect(actions.text()).toContain("Previous versions");
    expect(audited(requests)).toEqual([]); // nothing audited until asked
    await actions.findAll("button").find((b) => b.text() === "Previous versions")!.trigger("click");
    await flushPromises();
    expect(audited(requests).map((r) => r.url)).toEqual(["/api/v1/messages/m2/versions"]);
    expect(wrapper.find(".versions").text()).toContain("the first draft");
  });

  it("a member sees neither control on another member's message", async () => {
    backend("member", (r) => (r.method === "DELETE" ? refusal(403, "forbidden", "Forbidden") : null));
    const { wrapper } = await start("/servers/s1/channels/c1");
    expect(wrapper.find('[data-id="m2"] .actions').text()).toBe(""); // another member's message: neither control
    const own = wrapper.find('[data-id="m1"] .actions');
    expect(own.text()).toContain("Delete"); // the author's own message
  });

  it("a delete the test forces visible gets the stub's Forbidden, which is shown with nothing changed", async () => {
    // The roster the host reads wrongly marks the member as an administrator, so the control shows; the server
    // still refuses (P11).
    backend("member", (r) => {
      if (r.method === "DELETE" && r.url === "/api/v1/messages/m2") return refusal(403, "forbidden", "Forbidden");
      if (r.url === "/api/v1/servers/s1") {
        return { status: 200, body: { id: "s1", name: "Ops", created_at: CREATED, roster: [
          { ...rosterEntry("member"), server_administrator: true }, rosterEntry("grantee")] } };
      }
      return null;
    });
    vi.stubGlobal("confirm", () => true);
    const { wrapper } = await start("/servers/s1/channels/c1");
    await wrapper.find('[data-id="m2"] .actions').findAll("button").find((b) => b.text() === "Delete")!
      .trigger("click");
    await flushPromises();
    expect(wrapper.find('[role="alert"]').text()).toBe("You can't do that.");
    expect(wrapper.find('[data-id="m2"] .body').text()).toBe("body of m2"); // not deleted
  });
});

describe("T22 — server administration", () => {
  it("appoint and demote ask for confirmation before any request", async () => {
    const requests = backend("admin");
    let asked = 0;
    vi.stubGlobal("confirm", () => { asked += 1; return false; });
    const { wrapper } = await start("/servers/s1/channels/c1");
    const make = wrapper.findAll(".member-actions button").find((b) => b.text() === "Make admin")!;
    await make.trigger("click");
    const stepDown = wrapper.findAll(".member-actions button").find((b) => b.text() === "Step down")!;
    await stepDown.trigger("click"); // self-demotion is offered (R6g)
    await flushPromises();
    expect(asked).toBe(2);
    expect(requests.filter((r) => r.url.includes("/administrators"))).toEqual([]);
    vi.stubGlobal("confirm", () => true);
    await make.trigger("click");
    await flushPromises();
    expect(requests.find((r) => r.url === "/api/v1/servers/s1/administrators")?.body).toEqual({ account: "acct-c" });
  });

  it("server deletion sends the typed name and shows ServerNameConfirmationMismatch", async () => {
    const requests = backend("admin", (r) => (r.method === "DELETE" && r.url === "/api/v1/servers/s1"
      ? refusal(422, "validation_failed", "ServerNameConfirmationMismatch") : null));
    const { wrapper } = await start("/servers/s1/settings");
    await wrapper.find('input[name="confirm_name"]').setValue("Opz");
    await wrapper.find('form[aria-labelledby="delete-server-title"]').trigger("submit");
    await flushPromises();
    expect(requests.find((r) => r.method === "DELETE")?.body).toEqual({ confirm_name: "Opz" });
    expect(wrapper.text()).toContain("That name doesn't match the server's name.");
  });

  it("the outstanding-invitation list shows no code", async () => {
    backend("admin");
    const { wrapper } = await start("/servers/s1/settings");
    const list = wrapper.find('section[aria-labelledby="invitations-title"]');
    expect(list.text()).toContain("moe"); // the issuer and times, never a code or link
    expect(list.find("input").exists()).toBe(false);
    expect(list.html()).not.toContain("join#");
  });

  it("a member opening the settings URL directly gets no administrator controls", async () => {
    backend("member");
    const { wrapper } = await start("/servers/s1/settings");
    expect(wrapper.find('input[name="confirm_name"]').exists()).toBe(false);
    expect(wrapper.find('input[name="server_name"]').exists()).toBe(false);
  });

  it("a member is offered none of the administrator controls", async () => {
    backend("member");
    const { wrapper } = await start("/servers/s1/channels/c1");
    expect(wrapper.find(".member-actions").exists()).toBe(false);
    expect(wrapper.find('a[href="/servers/s1/settings"]').exists()).toBe(false);
    expect(wrapper.find(".channel-actions").exists()).toBe(false);
  });
});

describe("T23 — channel management follows the can-manage flag", () => {
  it.each([["admin", true], ["member", false]] as const)("as %s on general: offered = %s", async (who, offered) => {
    backend(who);
    const { wrapper } = await start("/servers/s1/channels/c1");
    expect(wrapper.find(".channel-actions").exists()).toBe(offered);
  });

  it.each([["creator", true], ["grantee", false], ["admin", true]] as const)(
    "as %s on the private channel: offered = %s", async (who, offered) => {
      backend(who);
      const { wrapper } = await start("/servers/s1/channels/c2");
      expect(wrapper.find(".channel-actions").exists()).toBe(offered);
    });

  it("a rename the test forces visible gets the stub's Forbidden, shown with nothing changed", async () => {
    const requests = backend("member", (r) => {
      if (r.method === "PATCH" && r.url === "/api/v1/channels/c1") return refusal(403, "forbidden", "Forbidden");
      if (r.url === "/api/v1/servers/s1/channels") { // the flag wrongly set: the control shows
        return { status: 200, body: { channels: [{ id: "c1", server_id: "s1", name: "general", private: false,
          created_at: CREATED, can_manage: true }] } };
      }
      return null;
    });
    vi.stubGlobal("prompt", () => "renamed");
    const { wrapper } = await start("/servers/s1/channels/c1");
    const reads = requests.filter((r) => r.url === "/api/v1/servers/s1/channels").length;
    await wrapper.findAll(".channel-actions button").find((b) => b.text() === "Rename")!.trigger("click");
    await flushPromises();
    expect(wrapper.find('[role="alert"]').text()).toBe("You can't do that.");
    expect(wrapper.find(".channel-header h1").text()).toContain("general");
    expect(requests.filter((r) => r.url === "/api/v1/servers/s1/channels").length).toBe(reads); // nothing re-read
  });

  it("shows LastChannelDeletionForbidden", async () => {
    backend("admin", (r) => (r.method === "DELETE" && r.url === "/api/v1/channels/c1"
      ? refusal(409, "conflict", "LastChannelDeletionForbidden") : null));
    vi.stubGlobal("confirm", () => true);
    const { wrapper } = await start("/servers/s1/channels/c1");
    await wrapper.findAll(".channel-actions button").find((b) => b.text() === "Delete")!.trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("its last channel can't be deleted");
  });

  it("makes no access read for a non-private channel", async () => {
    const requests = backend("admin");
    await start("/servers/s1/channels/c1");
    expect(requests.some((r) => r.url.endsWith("/access"))).toBe(false);
  });
});

describe("T24 — private-channel access (UI-2, UI-6)", () => {
  it("(a) the creator sees the list with add and remove, and no creator-access control", async () => {
    const requests = backend("creator");
    const { wrapper } = await start("/servers/s1/channels/c2/access");
    expect(requests.some((r) => r.url === "/api/v1/channels/c2/access")).toBe(true);
    expect(wrapper.text()).toContain("gus");
    expect(wrapper.text()).toContain("Created by cy");
    expect(wrapper.find('select[name="add_member"]').exists()).toBe(true);
    expect(wrapper.text()).not.toContain("creator's access");
  });

  it("(b) an administrator also gets revoke or restore of the creator's access", async () => {
    const requests = backend("admin");
    const { wrapper } = await start("/servers/s1/channels/c2/access");
    const revoke = wrapper.findAll("button").find((b) => b.text() === "Revoke the creator's access")!;
    await revoke.trigger("click");
    await flushPromises();
    expect(requests.some((r) => r.method === "DELETE" && r.url === "/api/v1/channels/c2/creator-access")).toBe(true);
    expect(requests.filter((r) => r.url === "/api/v1/channels/c2/access").length).toBe(2); // re-read after
  });

  it("(c) a grantee makes no access read and is offered no management", async () => {
    const requests = backend("grantee");
    const { wrapper } = await start("/servers/s1/channels/c2");
    expect(requests.some((r) => r.url.endsWith("/access"))).toBe(false);
    expect(wrapper.find(".channel-actions").exists()).toBe(false);
  });

  it("(d) a member does not see the private channel", async () => {
    backend("member");
    const { wrapper } = await start("/servers/s1/channels/c1");
    expect(wrapper.findAll(".channels li").map((li) => li.text())).toEqual([expect.stringContaining("general")]);
  });

  it("(b) no creator-access revoke is offered while the creator counts as an administrator (SRV-7)", async () => {
    backend("admin", () => null, true);
    const { wrapper } = await start("/servers/s1/channels/c2/access");
    expect(wrapper.text()).toContain("Created by cy");
    expect(wrapper.text()).not.toContain("creator's access");
  });

  it("(f) adding and removing a grantee each re-read the list", async () => {
    const requests = backend("admin");
    const { wrapper } = await start("/servers/s1/channels/c2/access");
    const reads = () => requests.filter((r) => r.url === "/api/v1/channels/c2/access").length;
    const first = reads();
    await wrapper.find('select[name="add_member"]').setValue("acct-m");
    await wrapper.find(".panel form").trigger("submit");
    await flushPromises();
    expect(requests.some((r) => r.method === "POST" && r.url === "/api/v1/channels/c2/access/acct-m")).toBe(true);
    expect(reads()).toBe(first + 1);
    await wrapper.findAll(".panel .sessions button").find((b) => b.text() === "Remove")!.trigger("click");
    await flushPromises();
    expect(requests.some((r) => r.method === "DELETE" && r.url === "/api/v1/channels/c2/access/acct-g")).toBe(true);
    expect(reads()).toBe(first + 2);
  });

  it.each([
    ["grantee", "You can't do that."], // (c) a forced read: Forbidden, shown
    ["member", "That isn't available."], // (d) NotFound
  ] as const)("a read forced as the %s shows its refusal", async (who, text) => {
    backend(who);
    await start("/sign-in"); // mounted on its own below, with the flag forced on
    const { mount } = await import("@vue/test-utils");
    const ChannelAccess = (await import("../src/views/ChannelAccess.vue")).default;
    const panel = mount(ChannelAccess, { props: { channel: { id: "c2", server_id: "s1", name: "secret",
      private: true, created_at: CREATED, can_manage: true } } });
    await flushPromises();
    expect(panel.find('[role="alert"]').text()).toBe(text);
    panel.unmount();
  });

  it("(e) the revoked creator loses the channel from the list", async () => {
    let revoked = false;
    backend("creator", (r) => (revoked && r.url === "/api/v1/servers/s1/channels"
      ? { status: 200, body: { channels: [{ id: "c1", server_id: "s1", name: "general", private: false,
        created_at: CREATED, can_manage: false }] } } : null));
    const { wrapper, router } = await start("/servers/s1/channels/c1");
    expect(wrapper.text()).toContain("secret");
    revoked = true;
    const { loadServer } = await import("../src/stores/servers");
    await loadServer("s1");
    await router.push("/servers/s1/channels/c1");
    await flushPromises();
    expect(wrapper.findAll(".channels li").map((li) => li.text())).toEqual([expect.stringContaining("general")]);
  });

  it.each(["channel_access.granted", "channel_access.removed"])("(f) %s re-reads the open list", async (type) => {
    const requests = backend("admin");
    await start("/servers/s1/channels/c2/access");
    const socket = StubSocket.latest;
    socket.push({ type: "hello" });
    await flushPromises();
    for (const frame of socket.subscriptions()) socket.push({ type: "subscribed", stream: frame.stream, head: 1 });
    await flushPromises();
    const before = requests.filter((r) => r.url === "/api/v1/channels/c2/access").length;
    socket.push({ type: "event", event_id: "e1", stream_kind: "server", stream_id: "s1", stream_sequence: 2,
      event_type: type, event_version: 1, actor_account_id: "acct-a",
      subject: { channel: "c2", account: "acct-m" }, payload: { private: true } });
    await flushPromises();
    expect(requests.filter((r) => r.url === "/api/v1/channels/c2/access").length).toBe(before + 1);
  });
});

describe("T27 (server part) — audited reads are explicit", () => {
  it("opening channels and the server settings makes no audited read", async () => {
    const requests = backend("admin");
    const { router } = await start("/servers/s1/channels/c1");
    await router.push("/servers/s1/channels/c2");
    await router.push("/servers/s1/settings");
    await flushPromises();
    expect(audited(requests)).toEqual([]);
  });
});
