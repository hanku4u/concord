// `10` stage 4: registration and account settings (T6 to T8), and the P29 store guard carried from stage 3.
import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { start, unmount } from "./app";
import { install, refusal, session, StubSocket, type Recorded } from "./stub";

const A9B = "There's no self-service password recovery. If you lose your password, contact the operator of this "
  + "deployment.";
const CREATED = "2026-11-29T12:00:00Z";

type Answer = ReturnType<Parameters<typeof install>[0]>;

function signedOut(overrides: (r: Recorded) => Answer | null = () => null, afterRegister = false) {
  let registered = false;
  return install((r) => {
    const custom = overrides(r);
    if (custom) return custom;
    if (r.url === "/api/v1/registrations") {
      registered = afterRegister;
      return { status: 201, body: { account: { id: "acct-9", username: "newbie", display_name: "newbie" } } };
    }
    if (r.url === "/api/v1/session") {
      return registered ? { status: 200, body: session({ account: { id: "acct-9", username: "newbie",
        display_name: "newbie" } }) } : refusal(401, "unauthenticated", "SessionRequired");
    }
    if (r.url === "/api/v1/servers") return { status: 200, body: { servers: [] } };
    return refusal(404, "not_found", "NotFound");
  });
}

function validation(field: string, rule: string): Answer {
  return { status: 422, body: { category: "validation_failed", domain_error: rule, message: "x", request_id: "r",
    details: { fields: [{ field, rule }] } } };
}

async function fillRegistration(wrapper: Awaited<ReturnType<typeof start>>["wrapper"]): Promise<void> {
  await wrapper.find('input[name="username"]').setValue("newbie");
  await wrapper.find('input[name="password"]').setValue("a long new passphrase");
  await wrapper.find("form").trigger("submit");
  await flushPromises();
}

beforeEach(() => window.history.replaceState(null, "", "/"));
afterEach(() => {
  unmount();
  vi.unstubAllGlobals();
});

describe("T6 — registration", () => {
  it("is reached from sign-in, shows the A9b text, and a success leads to the shell", async () => {
    const requests = signedOut(() => null, true);
    const { wrapper, router } = await start("/");
    await wrapper.find('a[href="/register"]').trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.name).toBe("register");
    expect(wrapper.text()).toContain(A9B);
    await fillRegistration(wrapper);
    expect(requests.find((r) => r.url === "/api/v1/registrations")?.body)
      .toEqual({ username: "newbie", password: "a long new passphrase" });
    expect(wrapper.find(".shell").exists()).toBe(true);
  });

  it("shows registration as unavailable on SetupRequired", async () => {
    signedOut((r) => (r.url === "/api/v1/registrations" ? refusal(409, "conflict", "SetupRequired") : null));
    const { wrapper } = await start("/register");
    await fillRegistration(wrapper);
    expect(wrapper.text()).toContain("Registration isn't open yet");
  });

  it.each([
    ["username", "UsernameInvalid", "#username-error"],
    ["username", "UsernameReserved", "#username-error"],
    ["display_name", "DisplayNameInvalid", "#display-name-error"],
    ["password", "PasswordTooShort", "#password-error"],
    ["password", "PasswordTooCommon", "#password-error"],
    ["password", "PasswordTooLong", "#password-error"],
  ])("shows %s's %s beside its field", async (field, rule, selector) => {
    signedOut((r) => (r.url === "/api/v1/registrations" ? validation(field, rule) : null));
    const { wrapper } = await start("/register");
    await fillRegistration(wrapper);
    expect(wrapper.find(selector).exists()).toBe(true);
    expect(wrapper.find(`input[name="${field}"]`).attributes("aria-invalid")).toBe("true");
  });

  it("shows UsernameAlreadyTaken beside the username", async () => {
    signedOut((r) => (r.url === "/api/v1/registrations" ? refusal(409, "conflict", "UsernameAlreadyTaken") : null));
    const { wrapper } = await start("/register");
    await fillRegistration(wrapper);
    expect(wrapper.find("#username-error").text()).toBe("That username is taken.");
  });
});

/** A signed-in account with two sessions. */
function account(overrides: (r: Recorded) => Answer | null = () => null) {
  let token = "token-1";
  return install((r) => {
    const custom = overrides(r);
    if (custom) return custom;
    if (r.url === "/api/v1/session") return { status: 200, body: session({ csrf_token: token }) };
    if (r.url === "/api/v1/servers") return { status: 200, body: { servers: [] } };
    if (r.url === "/api/v1/account/sessions") {
      return { status: 200, body: { sessions: [
        { id: "sess-1", client: "Firefox on Linux", created_at: CREATED, last_used_at: CREATED, current: true },
        { id: "sess-2", client: "Chrome on Android", created_at: CREATED, last_used_at: CREATED, current: false },
      ] } };
    }
    if (r.url === "/api/v1/account/password") {
      token = "token-2";
      return { status: 204 };
    }
    return { status: 204 };
  });
}

describe("T7 — password change renews the connection", () => {
  it("shows CurrentPasswordIncorrect beside the current-password field", async () => {
    account((r) => (r.url === "/api/v1/account/password" ? refusal(403, "forbidden", "CurrentPasswordIncorrect") : null));
    const { wrapper } = await start("/settings");
    await wrapper.find('input[name="current_password"]').setValue("not my password");
    await wrapper.find('input[name="new_password"]').setValue("a long new passphrase");
    await wrapper.find('form[aria-labelledby="password-title"]').trigger("submit");
    await flushPromises();
    expect(wrapper.text()).toContain("Your current password is incorrect.");
  });

  it("re-reads the session, reconnects after 4002 with positions, and stays signed in", async () => {
    const requests = account();
    const { wrapper } = await start("/settings");
    const first = StubSocket.latest;
    first.push({ type: "hello" });
    await flushPromises();
    for (const frame of first.subscriptions()) first.push({ type: "subscribed", stream: frame.stream, head: 4 });
    await flushPromises();
    const sessionReads = requests.filter((r) => r.url === "/api/v1/session").length;
    await wrapper.find('input[name="current_password"]').setValue("my old passphrase");
    await wrapper.find('input[name="new_password"]').setValue("a long new passphrase");
    await wrapper.find('form[aria-labelledby="password-title"]').trigger("submit");
    await flushPromises();
    expect(requests.filter((r) => r.url === "/api/v1/session").length).toBe(sessionReads + 1); // one re-read
    first.serverClose(4002); // the server renews the connection
    await flushPromises();
    const second = StubSocket.latest;
    expect(second).not.toBe(first);
    second.push({ type: "hello" });
    await flushPromises();
    expect(second.subscriptions()).toContainEqual({ type: "subscribe", stream: { kind: "account", id: "acct-1" },
      after: 4 });
    expect(wrapper.find(".shell").exists()).toBe(true);
    expect(wrapper.text()).not.toContain("Sign in to Concord");
    const write = requests.filter((r) => r.method !== "GET").at(-1);
    expect(write?.url).toBe("/api/v1/account/password");
  });
});

describe("T8 — sessions and account deletion", () => {
  it("lists sessions with their fields, marks the current one, and ends another", async () => {
    const requests = account();
    const { wrapper } = await start("/settings");
    const items = wrapper.findAll(".sessions li");
    expect(items.map((i) => i.text())).toEqual([
      expect.stringContaining("Firefox on Linux"), expect.stringContaining("Chrome on Android"),
    ]);
    expect(items[0].text()).toContain("this session");
    expect(items[0].text()).toContain("last used");
    await items[1].find("button").trigger("click");
    await flushPromises();
    expect(requests.some((r) => r.method === "DELETE" && r.url === "/api/v1/account/sessions/sess-2")).toBe(true);
    expect(wrapper.find(".shell").exists()).toBe(true);
  });

  it("ending the current session runs the session-end handler", async () => {
    account();
    const { wrapper } = await start("/settings");
    await wrapper.findAll(".sessions li")[0].find("button").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Sign in to Concord");
  });

  it("sends the re-entered password; ServerRequiresAdministrator changes nothing; success runs P9", async () => {
    let refuse = true;
    const requests = account((r) => (r.method === "DELETE" && r.url === "/api/v1/account" && refuse
      ? refusal(409, "conflict", "ServerRequiresAdministrator") : null));
    vi.stubGlobal("confirm", () => true);
    const { wrapper } = await start("/settings");
    await wrapper.find('input[name="delete_password"]').setValue("my passphrase");
    await wrapper.find('form[aria-labelledby="delete-title"]').trigger("submit");
    await flushPromises();
    expect(requests.find((r) => r.method === "DELETE" && r.url === "/api/v1/account")?.body)
      .toEqual({ password: "my passphrase" });
    expect(wrapper.text()).toContain("A server would be left without an administrator.");
    expect(wrapper.find(".shell").exists()).toBe(true);
    refuse = false;
    await wrapper.find('form[aria-labelledby="delete-title"]').trigger("submit");
    await flushPromises();
    expect(wrapper.text()).toContain("Sign in to Concord");
  });

  it("shows InstanceAdministratorDeletionForbidden", async () => {
    account((r) => (r.method === "DELETE" && r.url === "/api/v1/account"
      ? refusal(403, "forbidden", "InstanceAdministratorDeletionForbidden") : null));
    vi.stubGlobal("confirm", () => true);
    const { wrapper } = await start("/settings");
    await wrapper.find('input[name="delete_password"]').setValue("my passphrase");
    await wrapper.find('form[aria-labelledby="delete-title"]').trigger("submit");
    await flushPromises();
    expect(wrapper.text()).toContain("An instance administrator's account can't be deleted.");
    expect(wrapper.find(".shell").exists()).toBe(true);
  });

  it("shows the A9b text on the settings page", async () => {
    account();
    const { wrapper } = await start("/settings");
    expect(wrapper.text()).toContain(A9B);
  });
});

describe("P14 — display name", () => {
  it("sends an empty value as typed, and the account bar shows the username default", async () => {
    let display = "Alice Cooper";
    const requests = account((r) => {
      if (r.method === "PATCH" && r.url === "/api/v1/account") {
        display = (r.body as { display_name: string }).display_name || "alice";
        return { status: 200, body: { id: "acct-1", username: "alice", display_name: display } }; // as the backend
      }
      if (r.url === "/api/v1/session") {
        return { status: 200, body: session({ account: { id: "acct-1", username: "alice", display_name: display } }) };
      }
      return null;
    });
    const { wrapper } = await start("/settings");
    await wrapper.find('input[name="display_name"]').setValue("");
    await wrapper.find('form[aria-labelledby="name-title"]').trigger("submit");
    await flushPromises();
    expect(requests.find((r) => r.method === "PATCH")?.body).toEqual({ display_name: "" });
    expect(wrapper.find(".account").text()).toContain("alice");
    expect(wrapper.find(".account").text()).not.toContain("Alice Cooper");
  });

  it("shows DisplayNameInvalid beside the field", async () => {
    const requests = account((r) => (r.method === "PATCH" ? refusal(422, "validation_failed", "DisplayNameInvalid")
      : null));
    const { wrapper } = await start("/settings");
    await wrapper.find('input[name="display_name"]').setValue("   ");
    await wrapper.find('form[aria-labelledby="name-title"]').trigger("submit");
    await flushPromises();
    expect(requests.find((r) => r.method === "PATCH")?.body).toEqual({ display_name: "   " }); // the server judges it
    expect(wrapper.find("#display-name-error").text()).toBe("That display name isn't allowed.");
  });
});

describe("P29 — a load in flight when access is lost writes nothing", () => {
  it("drops a page that lands after the container was dropped", async () => {
    let release: () => void = () => undefined;
    const gate = new Promise<void>((resolve) => { release = resolve; });
    install(async (r) => {
      if (r.url === "/api/v1/session") return { status: 200, body: session() };
      if (r.url === "/api/v1/servers") return { status: 200, body: { servers: [] } }; // the shell's own read
      if (!r.url.startsWith("/api/v1/channels/c1/messages")) return refusal(404, "not_found", "NotFound");
      await gate; // only the channel's history read is held
      return { status: 200, body: { messages: [{ id: "m1", stream_sequence: 1, body: "revoked words",
        created_at: CREATED, edited_at: null, deleted: false,
        author: { kind: "account", account_id: "acct-2", username: "bob", display_name: "Bob" } }],
        next_before: null } };
    });
    await start("/sign-in");
    const store = await import("../src/stores/messages");
    const loading = store.loadNewest("c1");
    store.drop("c1"); // access lost while the read is in flight
    release();
    await loading;
    expect(store.messagesOf("c1")).toEqual([]);
  });
});
