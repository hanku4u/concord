// `10` stage 8: the P34 baseline that a component test can check (T31's keyboard and naming parts). The automated
// accessibility checker and the real-browser keyboard run wait for H6's choices.
import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { start, unmount } from "./app";
import { install, refusal, session, StubSocket } from "./stub";

const CREATED = "2026-11-29T12:00:00Z";

function backend(acknowledged = true) {
  return install((r) => {
    if (r.url === "/api/v1/session") return { status: 200, body: session({ dm_notice_acknowledged: acknowledged }) };
    if (r.url === "/api/v1/servers") return { status: 200, body: { servers: [{ id: "s1", name: "Ops" }] } };
    if (r.url === "/api/v1/servers/s1") {
      return { status: 200, body: { id: "s1", name: "Ops", created_at: CREATED, roster: [] } };
    }
    if (r.url === "/api/v1/servers/s1/channels") {
      return { status: 200, body: { channels: [{ id: "c1", server_id: "s1", name: "general", private: true,
        created_at: CREATED, can_manage: false }] } };
    }
    if (r.url === "/api/v1/conversations") return { status: 200, body: { conversations: [] } };
    if (r.url === "/api/v1/conversations/d1") {
      return { status: 200, body: { id: "d1", created_at: CREATED, last_activity_at: CREATED, read_only: false,
        peer: { account_id: "acct-2", username: "bob", display_name: "Bob" } } };
    }
    if (r.url.includes("/messages") && r.method === "GET") {
      return { status: 200, body: { messages: [{ id: "m1", stream_sequence: 1, body: "hi", created_at: CREATED,
        edited_at: null, deleted: false, author: { kind: "account", account_id: "acct-2", username: "bob",
          display_name: "Bob" } }], next_before: null } };
    }
    return refusal(404, "not_found", "NotFound");
  });
}

beforeEach(() => window.history.replaceState(null, "", "/"));
afterEach(() => {
  unmount();
  vi.unstubAllGlobals();
});

describe("T31 — the P34 baseline", () => {
  it("every button, link, and field in the channel screen has an accessible name", async () => {
    backend();
    const { wrapper } = await start("/servers/s1/channels/c1");
    const unnamed = wrapper.findAll("button, a, input, textarea, select").filter((node) => {
      const el = node.element as HTMLElement;
      const labelled = el.getAttribute("aria-label") || el.getAttribute("aria-labelledby") || el.closest("label");
      return !labelled && !el.textContent?.trim() && !el.getAttribute("placeholder");
    }).map((node) => node.html());
    expect(unnamed).toEqual([]);
  });

  it("the private-channel marker is text, not colour alone", async () => {
    backend();
    const { wrapper } = await start("/servers/s1/channels/c1");
    expect(wrapper.find(".channels .tag").text()).toBe("private");
  });

  it("the author's @username is focusable and present as text, not only a tooltip", async () => {
    backend();
    const { wrapper } = await start("/servers/s1/channels/c1");
    const author = wrapper.find('[data-id="m1"] .author');
    expect(author.attributes("tabindex")).toBe("0");
    expect(author.text()).toContain("@bob");
  });

  it("live messages land in a polite live region", async () => {
    backend();
    const { wrapper } = await start("/servers/s1/channels/c1");
    StubSocket.latest.push({ type: "hello" });
    await flushPromises();
    const region = wrapper.find(".history");
    expect(region.attributes("role")).toBe("log");
    expect(region.attributes("aria-live")).toBe("polite");
  });

  it("the DM notice dialog moves focus in, traps Tab, closes on Escape, and returns focus", async () => {
    backend(false);
    const { wrapper } = await start("/dms/d1");
    const composer = wrapper.find(".composer textarea");
    (composer.element as HTMLElement).focus();
    await composer.setValue("hello");
    await wrapper.find(".composer").trigger("submit");
    await flushPromises();
    const dialog = wrapper.find(".dm-gate");
    expect(dialog.attributes("aria-modal")).toBe("true");
    const buttons = dialog.findAll("button").map((b) => b.element as HTMLElement);
    expect(document.activeElement).toBe(buttons[0]); // focus moved in
    buttons.at(-1)!.focus();
    await dialog.trigger("keydown", { key: "Tab" });
    expect(document.activeElement).toBe(buttons[0]); // wrapped forward
    await dialog.trigger("keydown", { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(buttons.at(-1)); // wrapped back
    await dialog.trigger("keydown", { key: "Escape" });
    await flushPromises();
    expect(wrapper.find(".dm-gate").exists()).toBe(false);
    expect(document.activeElement).toBe(composer.element); // returned
    expect((composer.element as HTMLTextAreaElement).value).toBe("hello"); // the draft is kept
  });
});
