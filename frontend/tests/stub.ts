// The stub backend (`10` "Testing"): scripted answers to the contract's operations and scripted WebSocket closes,
// recording every request. Installed per test; nothing reaches a network.
import { vi } from "vitest";

export interface Recorded {
  method: string;
  url: string;
  headers: Record<string, string>;
  body: unknown;
}

type Answer = { status: number; body?: unknown; headers?: Record<string, string> } | "drop";
type Handler = (request: Recorded) => Answer | Promise<Answer>;

export function session(overrides: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    account: { id: "acct-1", username: "alice", display_name: "Alice" },
    csrf_token: "token-1",
    dm_notice_acknowledged: false,
    password_change_required: false,
    release_version: "0.1.0",
    instance_administrator: false,
    ...overrides,
  };
}

export function refusal(status: number, category: string, domain_error?: string): Answer {
  return { status, body: { category, domain_error, message: "refused", request_id: "req-1" } };
}

export class StubSocket {
  static instances: StubSocket[] = [];
  readonly url: string;
  readyState = 1;
  closed = false;
  readonly sent: Record<string, unknown>[] = [];
  private listeners: Record<string, ((event: { code?: number; data?: string }) => void)[]> = {};

  constructor(url: string) {
    this.url = url;
    StubSocket.instances.push(this);
  }

  static get latest(): StubSocket {
    return StubSocket.instances[StubSocket.instances.length - 1];
  }

  addEventListener(type: string, listener: (event: { code?: number; data?: string }) => void): void {
    (this.listeners[type] ??= []).push(listener);
  }

  send(data: string): void {
    this.sent.push(JSON.parse(data));
  }

  close(): void {
    this.closed = true;
    this.readyState = 3;
  }

  /** The server sends one frame. */
  push(frame: Record<string, unknown>): void {
    for (const listener of this.listeners.message ?? []) listener({ data: JSON.stringify(frame) });
  }

  /** The server closes the socket with `code`. */
  serverClose(code: number): void {
    this.closed = true;
    this.readyState = 3;
    for (const listener of this.listeners.close ?? []) listener({ code });
  }

  subscriptions(): Record<string, unknown>[] {
    return this.sent.filter((f) => f.type === "subscribe");
  }
}

export function install(handler: Handler): Recorded[] {
  const requests: Recorded[] = [];
  StubSocket.instances = [];
  vi.stubGlobal("WebSocket", StubSocket);
  vi.stubGlobal("fetch", async (url: string, init: RequestInit = {}) => {
    const recorded: Recorded = {
      method: init.method ?? "GET",
      url,
      headers: { ...(init.headers as Record<string, string>) },
      body: init.body ? JSON.parse(init.body as string) : undefined,
    };
    requests.push(recorded);
    const answer = await handler(recorded);
    if (answer === "drop") throw new TypeError("network failure");
    return new Response(answer.body === undefined ? null : JSON.stringify(answer.body), {
      status: answer.status,
      headers: { "Content-Type": "application/json", ...answer.headers },
    });
  });
  return requests;
}

/** Let pending promises and Vue updates settle, without a timer. */
export async function settle(): Promise<void> {
  for (let i = 0; i < 10; i++) await Promise.resolve();
  await new Promise((resolve) => queueMicrotask(() => resolve(undefined)));
}
