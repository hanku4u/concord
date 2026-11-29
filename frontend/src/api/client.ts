// The host request service (`10` P5, P8, P10; `05` P8, P9, P10, P19). Every host request goes through `request`: it
// uses a relative `/api/v1` URL on the one origin, sends the session cookie by `credentials: 'same-origin'` (never
// reading it), adds the in-memory CSRF token to every write, and decodes the `05` P10 error envelope.
import { notices } from "../notices";
import type { components } from "./schema";

export type Schemas = components["schemas"];

const API = "/api/v1";
const WRITES = new Set(["POST", "PUT", "PATCH", "DELETE"]);

/** A refusal in the `05` P10 envelope, or `outcome_unknown` when no envelope arrived (P8). */
export class ApiError extends Error {
  readonly status: number;
  readonly category: string;
  readonly domainError: string | null;
  readonly details: unknown;
  readonly requestId: string | null;
  readonly retryAfter: number | null;

  constructor(status: number, body: Partial<Record<string, unknown>>, retryAfter: number | null) {
    super(typeof body.message === "string" ? body.message : "The request failed.");
    this.status = status;
    this.category = typeof body.category === "string" ? body.category : "outcome_unknown";
    this.domainError = typeof body.domain_error === "string" ? body.domain_error : null;
    this.details = body.details ?? null;
    this.requestId = typeof body.request_id === "string" ? body.request_id : null;
    this.retryAfter = retryAfter;
  }

  /** The write may or may not have happened: never resend it automatically (P8; `05` P9). */
  get outcomeUnknown(): boolean {
    return this.category === "outcome_unknown";
  }
}

export interface Hooks {
  /** The current CSRF token, held in memory only (AUTH-8). */
  token(): string | null;
  /** Re-read the session after `CsrfTokenInvalid`, refreshing the token (P8). */
  refreshToken(): Promise<void>;
  /** Run the one session-end handler on `SessionRequired` (P9). */
  sessionEnded(): void;
}

let hooks: Hooks = { token: () => null, refreshToken: async () => {}, sessionEnded: () => {} };

export function install(next: Hooks): void {
  hooks = next;
}

async function send(method: string, path: string, body: unknown): Promise<Response> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const token = hooks.token();
  if (WRITES.has(method) && token) headers["X-CSRF-Token"] = token;
  return fetch(API + path, {
    method,
    headers,
    credentials: "same-origin",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

async function refusal(response: Response): Promise<ApiError> {
  let body: Record<string, unknown> = {};
  try {
    body = (await response.json()) as Record<string, unknown>;
  } catch {
    // A 5xx without an envelope: the outcome of a write is unknown (P8).
  }
  const after = Number(response.headers.get("Retry-After"));
  return new ApiError(response.status, body, Number.isFinite(after) && after > 0 ? after : null);
}

/**
 * Call one operation. A write refused with `CsrfTokenInvalid` changed nothing, so it is resent once after the token
 * is refreshed; nothing else is ever resent (P8). `SessionRequired` runs the session-end handler (P9), except for
 * the session read itself, whose caller decides (P4).
 */
export async function request<T>(method: string, path: string, body?: unknown, retried = false): Promise<T> {
  let response: Response;
  try {
    response = await send(method, path, body);
  } catch {
    throw new ApiError(0, {}, null);
  }
  if (response.ok) {
    notices.unavailable = false;
    const text = await response.text();
    return (text ? JSON.parse(text) : undefined) as T;
  }
  const error = await refusal(response);
  if (error.category === "unavailable") notices.unavailable = true;
  if (error.domainError === "CsrfTokenInvalid" && !retried) {
    await hooks.refreshToken();
    return request<T>(method, path, body, true);
  }
  if (error.domainError === "SessionRequired" && path !== "/session") hooks.sessionEnded();
  throw error;
}
