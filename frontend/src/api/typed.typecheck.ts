// Compile-time tests of the typed layer, run by `vue-tsc -b` (the build and `npm run typecheck`): good calls must
// compile, and each `@ts-expect-error` must meet a real error. Nothing imports this file, so it never ships.
import { call } from "./typed";
// Must compile:
export async function ok() {
  const s = await call("get", "/api/v1/session");
  s.instance_administrator satisfies boolean;
  await call("post", "/api/v1/servers", { body: { name: "x", first_channel: "general" } });
  await call("get", "/api/v1/servers/{server}", { params: { server: "s1" } });
  await call("get", "/api/v1/channels/{channel}/messages", {
    params: { channel: "c" }, query: { before: 3, limit: 1 },
  });
  await call("patch", "/api/v1/account", { body: { display_name: "" } });
  await call("get", "/api/v1/admin/direct-messages", { query: { accounts: "a,b" } });
  const ended = await call("delete", "/api/v1/session");
  ended satisfies undefined;
}
// Must NOT compile:
export async function bad() {
  // @ts-expect-error null display name
  await call("patch", "/api/v1/account", { body: { display_name: null } });
  // @ts-expect-error missing path params
  await call("get", "/api/v1/servers/{server}");
  // @ts-expect-error unknown path
  await call("get", "/api/v1/nope");
  // @ts-expect-error wrong method
  await call("put", "/api/v1/session");
  // @ts-expect-error missing body
  await call("post", "/api/v1/servers");
  // @ts-expect-error missing required query
  await call("get", "/api/v1/admin/direct-messages");
  // @ts-expect-error wrongly typed query value
  await call("get", "/api/v1/channels/{channel}/messages", { params: { channel: "c" }, query: { before: "x" } });
}
