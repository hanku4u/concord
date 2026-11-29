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
type Handler = (request: Recorded) => Answer;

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
  closed = false;
  private listeners: Record<string, ((event: { code: number }) => void)[]> = {};

  constructor(url: string) {
    this.url = url;
    StubSocket.instances.push(this);
  }

  addEventListener(type: string, listener: (event: { code: number }) => void): void {
    (this.listeners[type] ??= []).push(listener);
  }

  close(): void {
    this.closed = true;
  }

  /** The server closes the socket with `code`. */
  serverClose(code: number): void {
    this.closed = true;
    for (const listener of this.listeners.close ?? []) listener({ code });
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
    const answer = handler(recorded);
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
