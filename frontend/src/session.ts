// Bootstrap, sign-in, sign-out, and the one session-end handler (`10` P4, P6, P7, P9). Everything here lives in
// memory: no credential, token, or body is written to storage (AUTH-7, AUTH-8; ADR 0020 Q16f).
import { reactive } from "vue";

import { ApiError, install, type Schemas } from "./api/client";
import { call } from "./api/typed";
import { live } from "./live";

export type Phase = "loading" | "signed-out" | "restricted" | "ready";

export const session = reactive({
  phase: "loading" as Phase,
  account: null as Schemas["Account"] | null,
  csrfToken: null as string | null,
  dmNoticeAcknowledged: false,
  releaseVersion: null as string | null,
  instanceAdministrator: false, // UI-1
});

const EXTENSION_STORAGE = "concord.ext."; // `07` P49

/** Remove every `concord.ext.` key, at every session end and before a new account's view loads (`07` P49). */
export function clearExtensionStorage(): void {
  for (const store of [window.localStorage, window.sessionStorage]) {
    for (const key of Object.keys(store)) {
      if (key.startsWith(EXTENSION_STORAGE)) store.removeItem(key);
    }
  }
}

const cleanups = new Set<() => void>();

/** Register in-memory state (bodies, cached views) to drop at session end (P9). */
export function onSessionEnd(cleanup: () => void): () => void {
  cleanups.add(cleanup);
  return () => cleanups.delete(cleanup);
}

function apply(read: Schemas["SessionRead"]): void {
  session.account = read.account;
  session.csrfToken = read.csrf_token;
  session.dmNoticeAcknowledged = read.dm_notice_acknowledged;
  session.releaseVersion = read.release_version;
  session.instanceAdministrator = read.instance_administrator;
  session.phase = read.password_change_required ? "restricted" : "ready";
}

/** Read the session and route by its state (P4). Opens the WebSocket only for a full session. */
export async function bootstrap(): Promise<void> {
  try {
    apply(await call("get", "/api/v1/session"));
  } catch (error) {
    if (error instanceof ApiError && error.category === "unauthenticated") {
      endSession();
      return;
    }
    throw error;
  }
  if (session.phase === "ready") {
    live.connect();
    if (session.account) live.subscribe({ kind: "account", id: session.account.id }); // P24
  }
}

/** Re-read the session in place, keeping the connection (a renewed token, a changed flag). */
export async function refreshSession(): Promise<void> {
  apply(await call("get", "/api/v1/session"));
}

/** P9: one handler for `SessionRequired`, a 4001 close, and sign-out. It never says why the session ended. */
export function endSession(): void {
  live.disconnect();
  for (const cleanup of cleanups) cleanup();
  clearExtensionStorage();
  session.account = null;
  session.csrfToken = null;
  session.dmNoticeAcknowledged = false;
  session.instanceAdministrator = false;
  session.phase = "signed-out";
}

export async function signIn(username: string, password: string): Promise<void> {
  clearExtensionStorage(); // before the new account's view loads (`07` P49)
  await call("post", "/api/v1/sessions", { body: { username, password } });
  await bootstrap(); // the token rotates with the new session (P7)
}

/** Registration signs in (ADR 0020 A4); the token rotates with the new session (P7). */
export async function register(username: string, password: string, displayName: string): Promise<void> {
  clearExtensionStorage(); // before the new account's view loads (`07` P49)
  await call("post", "/api/v1/registrations", {
    body: { username, password, ...(displayName ? { display_name: displayName } : {}) }, // the server judges it (P12)
  });
  await bootstrap();
}

/** Sent as typed: an empty value restores the username default, and the server judges anything else (Q3b; `05`). */
export async function changeDisplayName(displayName: string): Promise<void> {
  await call("patch", "/api/v1/account", { body: { display_name: displayName } });
  await refreshSession();
}

/** Q15a: the password is re-entered; a success ends the session everywhere (P9). */
export async function deleteAccount(password: string): Promise<void> {
  await call("delete", "/api/v1/account", { body: { password } });
  endSession();
}

export async function signOut(): Promise<void> {
  try {
    await call("delete", "/api/v1/session");
  } finally {
    endSession();
  }
}

/** The restricted page's only action besides sign-out (P6), and account settings' change (P14). */
export async function changePassword(current: string, next: string): Promise<void> {
  const wasRestricted = session.phase === "restricted";
  await call("post", "/api/v1/account/password", {
    body: { current_password: current, new_password: next },
  });
  // The token rotates (P7). A restricted session becomes a full one and connects (P6); a full one keeps its socket,
  // which the server closes with 4002 so it reconnects on the renewed session (P27).
  if (wasRestricted) await bootstrap();
  else await refreshSession();
}

install({
  token: () => session.csrfToken,
  refreshToken: async () => {
    try {
      apply(await call("get", "/api/v1/session"));
    } catch (error) {
      // The session ended between the refusal and the re-read: the one handler runs (P9).
      if (error instanceof ApiError && error.category === "unauthenticated") endSession();
      throw error;
    }
  },
  sessionEnded: endSession,
});

live.onSessionEnded(endSession);

// P27: after a transport loss or a renewal, the session read decides between reconnecting and P9.
live.onSessionCheck(async () => {
  try {
    await refreshSession();
    return session.phase === "ready";
  } catch (error) {
    if (error instanceof ApiError && error.category === "unauthenticated") {
      endSession();
      return false;
    }
    return true; // unreachable or unavailable: keep trying on the backoff
  }
});
