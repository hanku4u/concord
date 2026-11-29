// The host renderer (`10` P32; `04` P14b and stage 8; MSG-10; ADR 0020 M6a to M6f). `D2` is markdown-it, pinned in
// `package.json`, configured to parse only MSG-10's subset; its tokens are turned straight into Vue nodes, never into
// an HTML string, so no markup from a body can become executable (safe by construction, and the CSP needs no
// `v-html`). Every body path uses it: channel and DM messages, previous versions, and the administrator's DM view.
import MarkdownIt, { type Token } from "markdown-it";
import { h, type VNode } from "vue";

const ALLOWED_SCHEMES = /^(https?:|mailto:)/i; // MSG-10: only these are navigable

const md = new MarkdownIt("commonmark", { html: false, linkify: false, typographer: false });
// M6a: headings, tables, HTML, and reference-style links render as literal text; so does anything else outside
// the allowlist. Indented code is off (only fenced code is allowed). Thematic breaks stay parsed, so that `* * *` is
// not read as nested empty lists, and are then shown as their source line. Tables and strikethrough are not in the
// CommonMark preset.
md.disable(["heading", "lheading", "html_block", "html_inline", "reference", "code"]);
// MSG-10, M6b: a link (or image, M6c) with any other scheme is not a link at all: the parser leaves its source as text.
md.validateLink = (url: string) => ALLOWED_SCHEMES.test(url.trim());

type Child = VNode | string;

/** Render the tokens between `start` and the matching close into nodes; returns the nodes and the next index. */
function block(tokens: Token[], start: number, stop: (t: Token) => boolean, lines: string[]): [Child[], number] {
  const out: Child[] = [];
  let i = start;
  while (i < tokens.length && !stop(tokens[i])) {
    const token = tokens[i];
    switch (token.type) {
      case "paragraph_open": {
        const [children, next] = block(tokens, i + 1, (t) => t.type === "paragraph_close", lines);
        // A tight list item's paragraph is hidden: render its inline content without a <p>.
        out.push(...(token.hidden ? children : [h("p", children)]));
        i = next + 1;
        continue;
      }
      case "bullet_list_open":
      case "ordered_list_open": {
        const close = token.type === "bullet_list_open" ? "bullet_list_close" : "ordered_list_close";
        const [children, next] = block(tokens, i + 1, (t) => t.type === close, lines);
        const startAt = token.attrGet("start");
        out.push(h(token.type === "bullet_list_open" ? "ul" : "ol", startAt !== null ? { start: Number(startAt) } : {},
          children));
        i = next + 1;
        continue;
      }
      case "list_item_open": {
        const [children, next] = block(tokens, i + 1, (t) => t.type === "list_item_close", lines);
        out.push(h("li", children));
        i = next + 1;
        continue;
      }
      case "blockquote_open": {
        const [children, next] = block(tokens, i + 1, (t) => t.type === "blockquote_close", lines);
        out.push(h("blockquote", children));
        i = next + 1;
        continue;
      }
      case "fence":
        out.push(h("pre", [h("code", token.content)])); // no syntax highlighting (M6d)
        break;
      case "hr": // M6a: not in the subset, so its source line, as text
        out.push(h("p", token.map ? lines.slice(token.map[0], token.map[1]).join("\n").trim() : token.markup));
        break;
      case "inline":
        out.push(...inline(token.children ?? []));
        break;
      default:
        if (token.content) out.push(token.content); // anything unexpected stays inert text
    }
    i += 1;
  }
  return [out, i];
}

function inline(tokens: Token[], inLink = false): Child[] {
  const out: Child[] = [];
  let i = 0;
  const until = (type: string): [Child[], number] => {
    let depth = 0;
    let j = i + 1;
    for (; j < tokens.length; j++) {
      if (tokens[j].type === tokens[i].type) depth += 1;
      if (tokens[j].type === type) {
        if (depth === 0) break;
        depth -= 1;
      }
    }
    const saved = i;
    const children = inline(tokens.slice(i + 1, j), inLink || type === "link_close");
    i = saved;
    return [children, j];
  };
  while (i < tokens.length) {
    const token = tokens[i];
    switch (token.type) {
      case "text":
        out.push(token.content); // Vue renders a string as a text node: escaped, never parsed
        break;
      case "softbreak":
        out.push("\n");
        break;
      case "hardbreak":
        out.push(h("br"));
        break;
      case "code_inline":
        out.push(h("code", token.content));
        break;
      case "em_open":
      case "strong_open": {
        const tag = token.type === "em_open" ? "em" : "strong";
        const [children, next] = until(token.type === "em_open" ? "em_close" : "strong_close");
        out.push(h(tag, children));
        i = next;
        break;
      }
      case "link_open": {
        const [children, next] = until("link_close");
        out.push(link(String(token.attrGet("href") ?? ""), children));
        i = next;
        break;
      }
      case "image": {
        // M6c: a link labelled with the alt text; nothing is fetched. The scheme was already checked.
        const src = String(token.attrGet("src") ?? "");
        const alt = (token.children ?? []).map((c: Token) => c.content).join("") || src;
        out.push(inLink ? alt : link(src, [alt])); // never an anchor inside an anchor
        break;
      }
      default:
        if (token.content) out.push(token.content);
    }
    i += 1;
  }
  return out;
}

function link(href: string, children: Child[]): VNode {
  if (!ALLOWED_SCHEMES.test(href)) return h("span", children); // defence in depth: never a navigable link
  return h("a", { href, target: "_blank", rel: "noopener noreferrer nofollow" }, children);
}

/** The nodes for one stored body (M6e, M6f: the source text is all the server keeps). */
export function renderBody(source: string): Child[] {
  return block(md.parse(source, {}), 0, () => false, source.split("\n"))[0];
}
