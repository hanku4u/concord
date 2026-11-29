// The invitation code from a `/join#<code>` link (`10` P13; SRV-13). It is taken from the address bar before the router
// exists, because the router records the full current URL (fragment included) in the history entry's state as soon
// as it is created; taking it first means no URL, history entry, or history state ever holds it. It is kept here in
// memory only, and handed to the `/join` page once.
let pending: string | null = null;

/** Call before the router is created. Strips the fragment first, then decodes, so a malformed one cannot linger. */
export function captureInvitation(): void {
  if (!/^\/join\/?$/.test(window.location.pathname) || !window.location.hash) return; // `/join` or `/join/`
  const fragment = window.location.hash.slice(1);
  window.history.replaceState(null, "", "/join");
  try {
    pending = decodeURIComponent(fragment) || null;
  } catch {
    pending = null; // a malformed code is treated as missing
  }
}

/** The captured code, handed over once. */
export function takeInvitation(): string | null {
  const code = pending;
  pending = null;
  return code;
}

/** Forget a captured code the visitor will not use (sent elsewhere, as a restricted session is). */
export function dropInvitation(): void {
  pending = null;
}
