// `10` T1 to T5: bootstrap routing, tokens on writes, the single retry, the session-end handler, sign-in refusals.
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, onTestFinished, vi } from "vitest";

import { install, refusal, session, settle, StubSocket, type Recorded } from "./stub";

type Modules = {
  session: typeof import("../src/session");
  client: typeof import("../src/api/client");
  wrapper: VueWrapper;
};

let mounted: VueWrapper | null = null;

/** Fresh modules for every test, then bootstrap and mount the host as `main.ts` does. */
async function start(): Promise<Modules> {
  vi.resetModules();
  const sessionModule = await import("../src/session");
  const client = await import("../src/api/client");
  const { makeRouter } = await import("../src/router");
  const App = (await import("../src/App.vue")).default;
  await sessionModule.bootstrap().catch(() => undefined);
  const router = makeRouter();
  mounted = mount(App, { global: { plugins: [router] }, attachTo: document.body });
  await router.push("/");
  await router.isReady();
  await flushPromises();
  return { session: sessionModule, client, wrapper: mounted };
}

beforeEach(() => {
  window.history.replaceState(null, "", "/");
  window.localStorage.clear();
});

afterEach(() => {
  mounted?.unmount();
  mounted = null;
});

const isSession = (r: Recorded) => r.method === "GET" && r.url === "/api/v1/session";

describe("T1 — bootstrap routes by session state", () => {
  it("shows sign-in when there is no session", async () => {
    install(() => refusal(401, "unauthenticated", "SessionRequired"));
    const { wrapper } = await start();
    expect(wrapper.text()).toContain("Sign in to Concord");
    expect(StubSocket.instances).toHaveLength(0);
  });

  it("shows the shell and opens the WebSocket for a full session", async () => {
    install(() => ({ status: 200, body: session() }));
    const { wrapper } = await start();
    expect(wrapper.find(".shell").exists()).toBe(true);
    expect(StubSocket.instances.map((s) => new URL(s.url).pathname)).toEqual(["/api/v1/events"]);
  });

  it("offers only the password change and sign-out to a restricted session", async () => {
    const requests = install((r) =>
      isSession(r) ? { status: 200, body: session({ password_change_required: true }) } : { status: 204 },
    );
    const { wrapper } = await start();
    expect(wrapper.text()).toContain("Choose a new password");
    expect(wrapper.find(".shell").exists()).toBe(false);
    expect(StubSocket.instances).toHaveLength(0);
    const buttons = wrapper.findAll("button").map((b) => b.text());
    expect(buttons).toEqual(["Change password", "Sign out"]);
    expect(requests.every(isSession)).toBe(true);
  });
});

describe("T2 — every write carries the current token; the cookie is never read", () => {
  it("sends the latest token on writes only, with relative URLs", async () => {
    const cookieRead = vi.fn(() => "");
    const original = Object.getOwnPropertyDescriptor(Document.prototype, "cookie");
    Object.defineProperty(document, "cookie", { configurable: true, get: cookieRead, set: () => {} });
    onTestFinished(() => {
      delete (document as unknown as Record<string, unknown>).cookie; // back to the prototype's accessor
      expect(Object.getOwnPropertyDescriptor(Document.prototype, "cookie")).toEqual(original);
    });
    let token = "token-1";
    const requests = install((r) => {
      if (isSession(r)) return { status: 200, body: session({ csrf_token: token }) };
      if (r.url === "/api/v1/account/password") token = "token-2"; // the change rotates the token (P7)
      if (r.url === "/api/v1/sessions") token = "token-3";
      return { status: r.method === "POST" && r.url === "/api/v1/sessions" ? 201 : 204 };
    });
    const { session: s, client } = await start();
    await s.changePassword("a long old passphrase", "a long new passphrase");
    await client.request("PATCH", "/account", { display_name: "Alice" });
    await client.request("PUT", "/stub-put", {});
    await s.signIn("alice", "a long new passphrase");
    await client.request("DELETE", "/session");

    const writes = requests.filter((r) => r.method !== "GET");
    expect(writes.map((r) => [r.method, r.headers["X-CSRF-Token"]])).toEqual([
      ["POST", "token-1"],
      ["PATCH", "token-2"],
      ["PUT", "token-2"],
      ["POST", "token-2"],
      ["DELETE", "token-3"],
    ]);
    expect(requests.filter((r) => r.method === "GET").every((r) => !("X-CSRF-Token" in r.headers))).toBe(true);
    expect(requests.every((r) => r.url.startsWith("/api/v1/"))).toBe(true);
    expect(cookieRead).not.toHaveBeenCalled();
  });
});

describe("T3 — retry only after CsrfTokenInvalid", () => {
  it("re-reads the session and resends once", async () => {
    let refused = false;
    const requests = install((r) => {
      if (isSession(r)) return { status: 200, body: session() };
      if (!refused) {
        refused = true;
        return refusal(403, "forbidden", "CsrfTokenInvalid");
      }
      return { status: 201, body: { id: "m1" } };
    });
    const { client } = await start();
    const before = requests.length;
    await client.request("POST", "/channels/c1/messages", { body: "hello there" });
    expect(requests.slice(before).map((r) => `${r.method} ${r.url}`)).toEqual([
      "POST /api/v1/channels/c1/messages",
      "GET /api/v1/session",
      "POST /api/v1/channels/c1/messages",
    ]);
  });

  it("never resends a write whose outcome is unknown, and keeps the user's input", async () => {
    const requests = install((r) =>
      isSession(r) ? { status: 200, body: session({ password_change_required: true }) } : "drop",
    );
    const { wrapper } = await start();
    await wrapper.find('input[name="current"]').setValue("the one time password");
    await wrapper.find('input[name="new"]').setValue("a brand new passphrase");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(requests.filter((r) => r.method === "POST")).toHaveLength(1);
    expect(wrapper.find('[role="alert"]').text()).toContain("may not have completed");
    expect((wrapper.find('input[name="new"]').element as HTMLInputElement).value).toBe("a brand new passphrase");
  });
});

describe("T4 — every session end runs the same handler", () => {
  async function signedIn(answer: (r: Recorded) => ReturnType<Parameters<typeof install>[0]> | null) {
    install((r) => answer(r) ?? (isSession(r) ? { status: 200, body: session() } : { status: 204 }));
    const modules = await start();
    const bodies = ["a body in memory"];
    modules.session.onSessionEnd(() => bodies.splice(0));
    window.localStorage.setItem("concord.ext.notes", "x");
    window.sessionStorage.setItem("concord.ext.draft", "y");
    window.localStorage.setItem("unrelated", "kept");
    return { ...modules, bodies };
  }

  function expectEnded(wrapper: VueWrapper, bodies: string[]): void {
    expect(wrapper.text()).toContain("Sign in to Concord");
    expect(bodies).toEqual([]);
    expect(window.localStorage.getItem("concord.ext.notes")).toBeNull();
    expect(window.sessionStorage.getItem("concord.ext.draft")).toBeNull();
    expect(window.localStorage.getItem("unrelated")).toBe("kept");
    expect(StubSocket.instances).toHaveLength(1); // no reconnect
  }

  it("on a SessionRequired response", async () => {
    const { client, wrapper, bodies } = await signedIn((r) =>
      r.url === "/api/v1/servers" ? refusal(401, "unauthenticated", "SessionRequired") : null,
    );
    await client.request("GET", "/servers").catch(() => undefined);
    await flushPromises();
    expectEnded(wrapper, bodies);
  });

  it("on a WebSocket close with 4001", async () => {
    const { wrapper, bodies } = await signedIn(() => null);
    StubSocket.instances[0].serverClose(4001);
    await flushPromises();
    expectEnded(wrapper, bodies);
  });

  it("on sign-out", async () => {
    const { wrapper, bodies } = await signedIn(() => null);
    await wrapper.find(".account button").trigger("click");
    await flushPromises();
    expectEnded(wrapper, bodies);
  });

  it("clears extension storage before another account's view loads", async () => {
    let keyAtSessionRead: string | null | undefined;
    let signedInYet = false;
    install((r) => {
      if (r.url === "/api/v1/sessions") {
        signedInYet = true;
        return { status: 201 };
      }
      if (isSession(r) && !signedInYet) return refusal(401, "unauthenticated", "SessionRequired");
      if (isSession(r)) {
        keyAtSessionRead = window.localStorage.getItem("concord.ext.notes");
        return { status: 200, body: session({ account: { id: "acct-2", username: "bob", display_name: "Bob" } }) };
      }
      return { status: 204 };
    });
    const { session: s } = await start();
    window.localStorage.setItem("concord.ext.notes", "left by the previous account");
    await s.signIn("bob", "a long passphrase");
    expect(keyAtSessionRead).toBeNull();
  });
});

describe("T5 — sign-in refusals", () => {
  async function refusedWith(answer: ReturnType<typeof refusal>): Promise<string> {
    install((r) => (isSession(r) ? refusal(401, "unauthenticated", "SessionRequired") : answer));
    const { wrapper } = await start();
    await wrapper.find('input[name="username"]').setValue("alice");
    await wrapper.find('input[name="password"]').setValue("a long passphrase");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    await settle();
    return wrapper.find('[role="alert"]').text();
  }

  it("shows one generic message for invalid credentials", async () => {
    expect(await refusedWith(refusal(401, "unauthenticated", "InvalidCredentials"))).toBe(
      "That username and password don't match an account.",
    );
  });

  it("shows when to retry after a rate limit", async () => {
    const limited = { ...refusal(429, "rate_limited", "RateLimited"), headers: { "Retry-After": "30" } };
    expect(await refusedWith(limited as ReturnType<typeof refusal>)).toContain("30 seconds");
  });
});

describe("P9 — a session that ends during the token refresh", () => {
  it("runs the session-end handler when the re-read finds no session", async () => {
    let ended = false;
    install((r) => {
      if (isSession(r)) return ended ? refusal(401, "unauthenticated", "SessionRequired") : { status: 200, body: session() };
      ended = true; // the write is refused, and the session ends before the re-read
      return refusal(403, "forbidden", "CsrfTokenInvalid");
    });
    const { client, wrapper } = await start();
    await client.request("POST", "/channels/c1/messages", { body: "hello there" }).catch(() => undefined);
    await flushPromises();
    expect(wrapper.text()).toContain("Sign in to Concord");
  });
});

describe("P10 — errors by identifier, beside their field, and the unavailable banner", () => {
  it("shows field-level refusals beside their fields", async () => {
    install((r) => {
      if (isSession(r)) return { status: 200, body: session({ password_change_required: true }) };
      return { status: 422, body: { category: "validation_failed", domain_error: "PasswordTooShort", message: "x",
        request_id: "r", details: { fields: [{ field: "new_password", rule: "PasswordTooShort" }] } } };
    });
    const { wrapper } = await start();
    await wrapper.find('input[name="current"]').setValue("the one time password");
    await wrapper.find('input[name="new"]').setValue("short");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(wrapper.find("#new-error").text()).toBe("That password is too short.");
    expect(wrapper.find('input[name="new"]').attributes("aria-invalid")).toBe("true");
    expect(wrapper.find('[role="alert"]').exists()).toBe(false); // nothing left for the form-level message
  });

  it("attributes CurrentPasswordIncorrect to the current-password field", async () => {
    install((r) =>
      isSession(r) ? { status: 200, body: session({ password_change_required: true }) }
        : refusal(403, "forbidden", "CurrentPasswordIncorrect"),
    );
    const { wrapper } = await start();
    await wrapper.find('input[name="current"]').setValue("not the one time password");
    await wrapper.find('input[name="new"]').setValue("a brand new passphrase");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(wrapper.find("#current-error").text()).toBe("Your current password is incorrect.");
  });

  it("shows a deployment-wide banner while the deployment is unavailable", async () => {
    let down = true;
    install((r) => (isSession(r) ? { status: 200, body: session() }
      : down ? refusal(503, "unavailable", "RestoreRequired") : { status: 200, body: { servers: [] } }));
    const { client, wrapper } = await start();
    await client.request("GET", "/servers").catch(() => undefined);
    await flushPromises();
    expect(wrapper.find(".banner").text()).toBe("Concord is temporarily unavailable."); // no cause beyond that
    expect(wrapper.text()).not.toContain("RestoreRequired");
    down = false;
    await client.request("GET", "/servers");
    await flushPromises();
    expect(wrapper.find(".banner").exists()).toBe(false);
  });
});
