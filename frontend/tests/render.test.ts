// `10` stage 8: one rendering path (T29, with `01` T43, T70, T71, T74 and `04` T23), no body in storage (T30), and
// the bundled-asset licence check (T35).
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import MessageBody from "../src/views/MessageBody.vue";
import { start, unmount } from "./app";
import { install, refusal, session } from "./stub";

function render(source: string) {
  return mount(MessageBody, { props: { source } });
}

const SRC = join(__dirname, "..", "src");

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? files(path) : [path];
  });
}

describe("T29 / `01` T43 — the supported Markdown renders; the rest stays literal", () => {
  it("renders emphasis, strong, code, lists, blockquotes, and inline links", () => {
    const html = render([
      "**bold** and *em* and `code`", "", "- one", "- two", "", "1. first", "", "> quoted", "",
      "```", "const x = 1;", "```", "", "[a link](https://example.com)",
    ].join("\n")).html();
    for (const tag of ["<strong>bold</strong>", "<em>em</em>", "<code>code</code>", "<ul>", "<ol>", "<blockquote>",
      "<pre><code>const x = 1;\n</code></pre>"]) {
      expect(html).toContain(tag);
    }
    expect(html).toContain('<a href="https://example.com" target="_blank" rel="noopener noreferrer nofollow">');
    expect(html).not.toMatch(/class="(hljs|language-)/); // no syntax highlighting (M6d)
  });

  it.each([
    ["# Heading", "# Heading"],
    ["| a | b |\n|---|---|\n| 1 | 2 |", "| a | b |"],
    ["[ref][r]\n\n[r]: https://example.com", "[ref][r]"],
    ["---", "---"],
    ["* * *", "* * *"],
    ["- - -", "- - -"],
    ["    indented code", "indented code"],
  ])("leaves %j as literal text", (source, literal) => {
    const wrapper = render(source);
    expect(wrapper.text()).toContain(literal);
    expect(wrapper.find("h1, table, a, hr, ul, pre").exists()).toBe(false);
  });

  it("keeps an ordered list's start, including zero", () => {
    expect(render("0. zero\n1. one").find("ol").attributes("start")).toBe("0");
  });
});

describe("T29 / `01` T70, `04` T23 — raw HTML is text", () => {
  it("never becomes markup, and the source shows as text", () => {
    const source = '<script>alert(1)</script><img src="x" onerror="alert(2)"><b>bold</b>';
    const wrapper = render(source);
    expect(wrapper.find("script, img, b").exists()).toBe(false);
    expect(wrapper.text()).toContain("<script>alert(1)</script>"); // shown as text
    const attributes = wrapper.findAll("*").flatMap((node) => Object.keys(node.attributes()));
    expect(attributes.filter((name) => name.startsWith("on"))).toEqual([]); // no event handler on any element
  });
});

describe("T29 / `01` T71 — only http, https, and mailto links are navigable", () => {
  it.each(["https://example.com", "http://example.com", "mailto:someone@example.com"])("%s is a link", (url) => {
    expect(render(`[go](${url})`).find("a").attributes("href")).toBe(url);
  });

  it.each(["javascript:alert(1)", "data:text/html,hi", "vbscript:msgbox", "file:///etc/passwd"])(
    "%s stays its literal source text", (url) => {
      const wrapper = render(`[go](${url})`);
      expect(wrapper.find("a").exists()).toBe(false);
      expect(wrapper.text()).toBe(`[go](${url})`);
    });

  it("an autolink with an allowed scheme links; one with another scheme does not", () => {
    expect(render("<https://example.com>").find("a").attributes("href")).toBe("https://example.com");
    expect(render("<javascript:alert(1)>").find("a").exists()).toBe(false);
  });
});

describe("T29 / `01` T74 — image syntax loads nothing", () => {
  it("an allowed image becomes a link labelled with its alt text; a disallowed one is inert", () => {
    const allowed = render("![a cat](https://example.com/cat.png)");
    expect(allowed.find("img").exists()).toBe(false);
    expect(allowed.find("a").attributes("href")).toBe("https://example.com/cat.png");
    expect(allowed.find("a").text()).toBe("a cat");
    const inert = render("![x](javascript:alert(1))");
    expect(inert.find("img, a").exists()).toBe(false);
    expect(inert.text()).toBe("![x](javascript:alert(1))");
  });

  it("an image inside a link is its alt text, never an anchor inside an anchor", () => {
    const wrapper = render("[![icon](https://example.com/i.png)](https://example.com/l)");
    expect(wrapper.findAll("a")).toHaveLength(1);
    expect(wrapper.find("a").attributes("href")).toBe("https://example.com/l");
    expect(wrapper.find("a").text()).toBe("icon");
  });
});

describe("T29 — one rendering path", () => {
  it("no source file outside the renderer uses v-html or innerHTML", () => {
    const offenders = files(SRC).filter((path) => /\.(vue|ts)$/.test(path) && !path.endsWith("render.ts"))
      .filter((path) => /v-html\s*=|innerHTML|outerHTML|insertAdjacentHTML/.test(readFileSync(path, "utf8")));
    expect(offenders).toEqual([]);
  });

  it("channel messages, DMs, and previous versions all render through it", () => {
    const users = ["MessageList.vue", "admin/ViewDirectMessage.vue"].map((f) => readFileSync(join(SRC, "views", f),
      "utf8"));
    for (const text of users) {
      expect(text).toContain("<MessageBody");
      expect(text).not.toMatch(/\{\{\s*(message|item)\.body\s*\}\}/); // no raw body interpolation left
    }
  });
});

describe("T30, `04` T45 — no body reaches storage", () => {
  beforeEach(() => window.history.replaceState(null, "", "/"));
  afterEach(() => {
    unmount();
    vi.unstubAllGlobals();
  });

  it("loading, sending, editing, and deleting write nothing to any browser store", async () => {
    const BODY = "a secret body that must stay in memory";
    const touched: string[] = [];
    const spy = (name: string) => new Proxy({}, {
      get: (_t, key) => {
        touched.push(`${name}.${String(key)}`);
        return () => undefined;
      },
    });
    vi.stubGlobal("indexedDB", spy("indexedDB"));
    vi.stubGlobal("caches", spy("caches"));
    Object.defineProperty(navigator, "serviceWorker", { value: spy("serviceWorker"), configurable: true });
    vi.stubGlobal("confirm", () => true);
    const message = (id: string, body: string) => ({ id, stream_sequence: 9, body, created_at: new Date().toISOString(),
      edited_at: null, deleted: false, author: { kind: "account", account_id: "acct-1", username: "alice",
        display_name: "Alice" } });
    install((r) => {
      if (r.url === "/api/v1/session") return { status: 200, body: session() };
      if (r.url === "/api/v1/servers") return { status: 200, body: { servers: [{ id: "s1", name: "Ops" }] } };
      if (r.url === "/api/v1/servers/s1") {
        return { status: 200, body: { id: "s1", name: "Ops", created_at: "2026-11-29T12:00:00Z", roster: [] } };
      }
      if (r.url === "/api/v1/servers/s1/channels") {
        return { status: 200, body: { channels: [{ id: "c1", server_id: "s1", name: "general", private: false,
          created_at: "2026-11-29T12:00:00Z", can_manage: false }] } };
      }
      if (r.method === "POST") return { status: 201, body: message("m9", BODY) };
      if (r.method === "PATCH") {
        return { status: 200, body: { ...message("m9", `${BODY}, edited`), edited_at: new Date().toISOString() } };
      }
      if (r.method === "DELETE") return { status: 204 };
      if (r.url.startsWith("/api/v1/channels/c1/messages")) {
        return { status: 200, body: { messages: [message("m1", `${BODY}, loaded`)], next_before: null } };
      }
      return refusal(404, "not_found", "NotFound");
    });
    const { wrapper } = await start("/servers/s1/channels/c1");
    await wrapper.find(".composer textarea").setValue("an unsent draft");
    await wrapper.find(".composer textarea").setValue(BODY);
    await wrapper.find(".composer").trigger("submit");
    await flushPromises();
    expect(wrapper.text()).toContain(BODY);
    await wrapper.findAll('[data-id="m9"] .actions button').find((b) => b.text() === "Edit")!.trigger("click");
    await wrapper.find('[data-id="m9"] .edit textarea').setValue(`${BODY}, edited`);
    await wrapper.find('[data-id="m9"] .edit').trigger("submit");
    await flushPromises();
    expect(wrapper.find('[data-id="m9"]').text()).toContain("edited");
    await wrapper.findAll('[data-id="m9"] .actions button').find((b) => b.text() === "Delete")!.trigger("click");
    await flushPromises();
    expect(wrapper.find('[data-id="m9"]').text()).toContain("Message deleted");
    // Only vue-router's own scroll positions may be stored; no value holds a body or a draft.
    const stored = [localStorage, sessionStorage].flatMap((store) => Object.keys(store).map((key) => [key,
      store.getItem(key) ?? ""]));
    expect(stored.map(([key]) => key).filter((key) => key !== "vue-router:scroll")).toEqual([]);
    expect(stored.filter(([, value]) => value.includes("secret body") || value.includes("draft"))).toEqual([]);
    expect(touched).toEqual([]); // IndexedDB, Cache Storage, and service workers are never touched
    const source = files(SRC).map((path) => readFileSync(path, "utf8")).join("\n");
    expect(source).not.toMatch(
      /setItem|(local|session)Storage\s*(\[|\.(?!length|key|getItem|removeItem))|indexedDB|caches\.|serviceWorker/);
  });
});

describe("T29, `01` T70 — every surface renders through it, mounted", () => {
  beforeEach(() => window.history.replaceState(null, "", "/"));
  afterEach(() => {
    unmount();
    vi.unstubAllGlobals();
  });

  const HOSTILE = "<b>raw</b> [bad](javascript:alert(1)) **ok**";
  const msg = { id: "m5", stream_sequence: 1, body: HOSTILE, created_at: "2026-11-29T12:00:00Z",
    edited_at: "2026-11-29T12:00:00Z", deleted: false,
    author: { kind: "account", account_id: "acct-2", username: "bob", display_name: "Bob" } };
  const safe = (html: string) => !/<b>|href="javascript/i.test(html) && html.includes("<strong>ok</strong>");

  it("a direct message, and the administrator's DM view with its previous versions", async () => {
    install((r) => {
      if (r.url === "/api/v1/session") return { status: 200, body: session({ instance_administrator: true }) };
      if (r.url === "/api/v1/servers") return { status: 200, body: { servers: [] } };
      if (r.url === "/api/v1/conversations") return { status: 200, body: { conversations: [] } };
      if (r.url === "/api/v1/conversations/d1") {
        return { status: 200, body: { id: "d1", created_at: msg.created_at, last_activity_at: msg.created_at,
          read_only: false, peer: { account_id: "acct-2", username: "bob", display_name: "Bob" } } };
      }
      if (r.url.startsWith("/api/v1/conversations/d1/messages")) {
        return { status: 200, body: { messages: [msg], next_before: null } };
      }
      if (r.url.startsWith("/api/v1/accounts/by-username/")) {
        const name = r.url.split("/").pop()!;
        return { status: 200, body: { id: `id-${name}`, username: name, display_name: name } };
      }
      if (r.url.startsWith("/api/v1/admin/direct-messages")) {
        return { status: 200, body: { conversation_id: "d1", next_before: null, messages: [msg], participants: [] } };
      }
      if (r.url === "/api/v1/messages/m5/versions") {
        return { status: 200, body: { versions: [{ version: 1, body: HOSTILE, replaced_at: msg.created_at }] } };
      }
      return refusal(404, "not_found", "NotFound");
    });
    const { wrapper, router } = await start("/dms/d1");
    expect(safe(wrapper.find('[data-id="m5"] .markdown').html())).toBe(true);
    expect(wrapper.find('[data-id="m5"]').text()).toContain("<b>raw</b>");
    await router.push("/admin/direct-messages");
    await flushPromises();
    await wrapper.find('input[name="first"]').setValue("bob");
    await wrapper.find('input[name="second"]').setValue("carol");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(safe(wrapper.find(".markdown").html())).toBe(true);
    await wrapper.findAll("button").find((b) => b.text() === "Previous versions")!.trigger("click");
    await flushPromises();
    expect(safe(wrapper.find(".versions .markdown").html())).toBe(true);
  });
});

describe("T35 — bundled assets are listed with their licence", () => {
  it("every font, icon, or image the source or build ships is listed in frontend/README.md", () => {
    const readme = readFileSync(join(__dirname, "..", "README.md"), "utf8");
    const assetPattern = /\.(woff2?|ttf|otf|svg|png|jpe?g|gif|webp|ico)$/i;
    const shipped = files(SRC).filter((path) => assetPattern.test(path));
    const dist = join(__dirname, "..", "dist");
    try {
      shipped.push(...files(dist).filter((path) => assetPattern.test(path)));
    } catch {
      // No build output yet: the source scan alone applies.
    }
    const unlisted = shipped.map((path) => path.split("/").pop()!).filter((name) => !readme.includes(name));
    expect(unlisted).toEqual([]);
    expect(readme).toContain("## Bundled assets");
  });
});
