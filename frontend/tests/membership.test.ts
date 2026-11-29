// `10` stage 5a: invitations and `/join` (T21), channel creation (T23's flag), and leaving (T22's ADM-9 refusal).
import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { start, unmount } from "./app";
import { install, refusal, session, type Recorded } from "./stub";

const CODE = "secret-invite-code-123";
const CREATED = "2026-11-29T12:00:00Z";
type Answer = ReturnType<Parameters<typeof install>[0]>;

function backend(overrides: (r: Recorded) => Answer | null = () => null, signedIn = true) {
  let signed = signedIn;
  let member = false;
  return install((r) => {
    const custom = overrides(r);
    if (custom) return custom;
    if (r.url === "/api/v1/sessions") {
      signed = true;
      return { status: 201, body: { account: { id: "acct-1", username: "alice", display_name: "Alice" } } };
    }
    if (r.url === "/api/v1/session") {
      return signed ? { status: 200, body: session() } : refusal(401, "unauthenticated", "SessionRequired");
    }
    if (r.url === "/api/v1/invitation-acceptances") {
      member = true;
      return { status: 201, body: { server_id: "s1" } };
    }
    if (r.url === "/api/v1/servers") {
      return { status: 200, body: { servers: member || signedIn ? [{ id: "s1", name: "Ops" }] : [] } };
    }
    if (r.url === "/api/v1/servers/s1") {
      return { status: 200, body: { id: "s1", name: "Ops", created_at: CREATED, roster: [] } };
    }
    if (r.url === "/api/v1/servers/s1/channels") {
      return { status: 200, body: { channels: [{ id: "c1", server_id: "s1", name: "general", private: false,
        created_at: CREATED }] } };
    }
    if (r.url.startsWith("/api/v1/channels/")) return { status: 200, body: { messages: [], next_before: null } };
    if (r.url === "/api/v1/servers/s1/invitations") {
      return { status: 201, body: { id: "inv1", code: CODE, link: `https://chat.example.test/join#${CODE}`,
        created_at: CREATED, expires_at: CREATED } };
    }
    return refusal(404, "not_found", "NotFound");
  });
}

/** Every place the code must never reach (SRV-13): request URLs, storage, the console, the address bar, the history
 * entry's state, and every URL or state written to history after the page started loading. */
function leaks(requests: Recorded[], logged: string[]): string[] {
  const places = [
    ...requests.map((r) => r.url),
    ...Object.keys(localStorage).map((k) => `${k}=${localStorage.getItem(k)}`),
    ...Object.keys(sessionStorage).map((k) => `${k}=${sessionStorage.getItem(k)}`),
    ...logged, window.location.href, JSON.stringify(window.history.state), ...written,
  ];
  return places.filter((p) => p.includes(CODE));
}

let logged: string[] = [];
let written: string[] = [];

/** Open a `/join#<code>` link: the page loads with the fragment, and only later writes to history are recorded. */
function arriveAtJoin(): void {
  window.history.replaceState(null, "", `/join#${CODE}`);
  written = [];
  for (const method of ["pushState", "replaceState"] as const) {
    const real = window.history[method].bind(window.history);
    vi.spyOn(window.history, method).mockImplementation((state: unknown, unused: string, url?: string | URL | null) => {
      written.push(JSON.stringify(state), String(url ?? ""));
      real(state, unused, url);
    });
  }
}

beforeEach(() => {
  window.history.replaceState(null, "", "/");
  logged = [];
  written = [];
  for (const level of ["log", "info", "warn", "error", "debug"] as const) {
    vi.spyOn(console, level).mockImplementation((...args: unknown[]) => { logged.push(args.map(String).join(" ")); });
  }
});
afterEach(() => {
  unmount();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("T21 — invitations", () => {
  it("issuing shows the link and the bare code, each copyable", async () => {
    backend();
    const written: string[] = [];
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText: async (t: string) => { written.push(t); } } });
    const { wrapper } = await start("/servers/s1/invite");
    await wrapper.find(".invite button").trigger("click");
    await flushPromises();
    const values = wrapper.findAll(".invite input").map((i) => (i.element as HTMLInputElement).value);
    expect(values).toEqual([`https://chat.example.test/join#${CODE}`, CODE]);
    for (const button of wrapper.findAll(".copy-row button")) await button.trigger("click");
    await flushPromises();
    expect(written).toEqual([`https://chat.example.test/join#${CODE}`, CODE]);
  });

  it("a signed-out visitor at /join signs in and the code goes once, in the body only", async () => {
    arriveAtJoin();
    const requests = backend(() => null, false);
    const { wrapper, router } = await start("/join");
    expect(window.location.hash).toBe(""); // removed from the address bar on load
    expect(wrapper.text()).toContain("Sign in or create an account to accept this invitation.");
    await wrapper.find('input[name="username"]').setValue("alice");
    await wrapper.find('input[name="password"]').setValue("a long passphrase");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    const accepts = requests.filter((r) => r.url === "/api/v1/invitation-acceptances");
    expect(accepts).toHaveLength(1);
    expect(accepts[0].body).toEqual({ code: CODE });
    expect(router.currentRoute.value.params.server).toBe("s1"); // a success opens the server
    expect(leaks(requests, logged)).toEqual([]);
  });

  it.each([
    ["InvitationExpired", 409, "conflict", "That invitation has expired."],
    ["InvitationAlreadyUsed", 409, "conflict", "already been used"],
    ["InvitationRevoked", 409, "conflict", "was revoked"],
    ["InvitationNotFound", 404, "not_found", "isn't valid"],
    ["AlreadyMember", 409, "conflict", "already a member"],
    ["RateLimited", 429, "rate_limited", "Too many attempts"],
  ])("shows %s", async (identifier, status, category, text) => {
    arriveAtJoin();
    const requests = backend((r) => (r.url === "/api/v1/invitation-acceptances"
      ? refusal(status, category, identifier) : null));
    const { wrapper } = await start("/join");
    expect(wrapper.find('[role="alert"]').text()).toContain(text);
    expect(wrapper.text()).not.toContain(CODE);
    expect(leaks(requests, logged)).toEqual([]);
  });
});

describe("T21 — the code leaves no trace in history", () => {
  it("navigating away after a refusal writes no URL or state holding the code", async () => {
    arriveAtJoin();
    const requests = backend((r) => (r.url === "/api/v1/invitation-acceptances"
      ? refusal(409, "conflict", "InvitationExpired") : null));
    const { wrapper, router } = await start("/join");
    await wrapper.find('a[href="/"]').trigger("click"); // "Go to your servers"
    await flushPromises();
    expect(router.currentRoute.value.name).not.toBe("join");
    expect(leaks(requests, logged)).toEqual([]);
  });

  it("a hand-edited /join/ is captured the same way", async () => {
    arriveAtJoin();
    window.history.replaceState(null, "", `/join/#${CODE}`);
    written = [];
    const requests = backend();
    await start("/join");
    expect(requests.find((r) => r.url === "/api/v1/invitation-acceptances")?.body).toEqual({ code: CODE });
    expect(leaks(requests, logged)).toEqual([]);
  });

  it("a malformed fragment is still removed from the address bar", async () => {
    window.history.replaceState(null, "", "/join#%E0%A4%A");
    backend();
    await start("/join");
    expect(window.location.hash).toBe("");
  });
});

describe("T23 — channel creation sends the flag", () => {
  it.each([[true], [false]])("private = %s", async (isPrivate) => {
    const requests = backend((r) => (r.method === "POST" && r.url === "/api/v1/servers/s1/channels"
      ? { status: 201, body: { id: "c2", server_id: "s1", name: "new-one", private: isPrivate, created_at: CREATED } }
      : null));
    const { wrapper } = await start("/servers/s1/new-channel");
    await wrapper.find('input[name="name"]').setValue("new-one");
    await wrapper.find('input[name="private"]').setValue(isPrivate);
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(requests.find((r) => r.method === "POST")?.body).toEqual({ name: "new-one", private: isPrivate });
  });

  it("shows ChannelNameTaken beside the name", async () => {
    backend((r) => (r.method === "POST" ? refusal(409, "conflict", "ChannelNameTaken") : null));
    const { wrapper } = await start("/servers/s1/new-channel");
    await wrapper.find('input[name="name"]').setValue("general");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(wrapper.find("#channel-name-error").text()).toBe("There's already a channel with that name.");
  });
});

describe("T22 — leaving", () => {
  it("shows ServerRequiresAdministrator and stays", async () => {
    backend((r) => (r.method === "DELETE" && r.url === "/api/v1/servers/s1/membership"
      ? refusal(409, "conflict", "ServerRequiresAdministrator") : null));
    vi.stubGlobal("confirm", () => true);
    const { wrapper, router } = await start("/servers/s1/channels/c1");
    await wrapper.find(".server-actions button").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("A server would be left without an administrator.");
    expect(router.currentRoute.value.params.server).toBe("s1");
  });

  it("leaves and returns home", async () => {
    let left = false;
    const requests = backend((r) => {
      if (r.method === "DELETE" && r.url === "/api/v1/servers/s1/membership") { left = true; return { status: 204 }; }
      if (r.url === "/api/v1/servers" && left) return { status: 200, body: { servers: [] } };
      return null;
    });
    vi.stubGlobal("confirm", () => true);
    const { wrapper, router } = await start("/servers/s1/channels/c1");
    await wrapper.find(".server-actions button").trigger("click");
    await flushPromises();
    expect(requests.some((r) => r.method === "DELETE")).toBe(true);
    expect(router.currentRoute.value.name).toBe("home");
    expect(wrapper.find('.rail a[aria-label="Ops"]').exists()).toBe(false);
  });
});
