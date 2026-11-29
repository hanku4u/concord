// The live delivery client (`10` P23 to P31). One WebSocket per signed-in tab, on the same origin, with nothing in
// its URL (P23). Positions, applied event identifiers, and subscriptions live in memory only and are dropped when
// the connection is let go at session end (P9).
import { reactive } from "vue";

import { delay, now } from "./clock";

export const CLOSE_SESSION_ENDED = 4001;
export const CLOSE_SESSION_RENEWED = 4002;
export const CLOSE_RESYNC = 4003;
export const KNOWN_EVENT_VERSION = 1;

export type StreamKind = "channel" | "conversation" | "server" | "account";
export interface Stream {
  kind: StreamKind;
  id: string;
}

export interface EventFrame {
  type: "event";
  event_id: string;
  stream_kind: StreamKind;
  stream_id: string;
  stream_sequence: number;
  event_type: string;
  event_version: number;
  actor_account_id: string | null;
  subject: Record<string, string>;
  payload: Record<string, unknown>;
}

/** What a stream kind does with its events, its resync, and the loss of access (P26, P28, P29). */
export interface StreamHandlers {
  /** Apply one known event (P26). */
  apply(event: EventFrame): void | Promise<void>;
  /** Replace the stream's state from HTTP after a resync subscription (P28). */
  resync(stream: Stream): void | Promise<void>;
  /** Drop the stream's state and re-read the lists it affects (P29). */
  lost(stream: Stream): void | Promise<void>;
  /** A known event in a newer version than this host knows: re-read what it affects over HTTP (P30). */
  refetch?(event: EventFrame): void | Promise<void>;
}

/** Re-read the session after a transport loss or a renewal: `false` means it ended and P9 has run (P27). */
type SessionCheck = () => Promise<boolean>;

export const BACKOFF_MS = [1000, 2000, 4000, 8000, 16000, 30000]; // H9: bounded, jittered, never a tight loop
const APPLIED_LIMIT = 5000; // positions order a stream; the identifier set only needs recent history
const HEALTHY_MS = 60_000; // a connection that lasted this long after `hello` was working, events or not
const KNOWN_TYPES = new Set([
  "message.created", "message.edited", "message.deleted",
  "channel.created", "channel.renamed", "channel.deleted",
  "channel_access.granted", "channel_access.removed",
  "channel_access.creator_revoked", "channel_access.creator_restored",
  "server.created", "server.renamed", "server.deleted", "server.recovered",
  "membership.joined", "membership.left", "membership.removed",
  "role.appointed", "role.demoted", "role.instance_authority_changed",
  "conversation.created", "notice.acknowledged",
]);

const key = (stream: Stream): string => `${stream.kind}:${stream.id}`;

/** Streams the open view no longer has: P29's notice reads it. */
export const lostStreams = reactive(new Set<string>());

export function isLost(stream: Stream): boolean {
  return lostStreams.has(key(stream));
}

class Live {
  private socket: WebSocket | null = null;
  private wanted = new Map<string, Stream>(); // streams the host subscribes to (P24)
  private positions = new Map<string, number>(); // last sequence applied per stream (P25)
  private applied = new Set<string>(); // event identifiers already applied (RT-3)
  private resyncing = new Set<string>();
  private handlers: Partial<Record<StreamKind, StreamHandlers>> = {};
  private ended: () => void = () => {};
  private check: SessionCheck = async () => true;
  private attempt = 0;
  private cancelRetry: (() => void) | null = null;
  private warned = new Set<string>();
  private active = false;
  private queue: Promise<void> = Promise.resolve(); // frames and closes are handled one at a time, in order
  private helloAt: number | null = null;

  onSessionEnded(listener: () => void): void {
    this.ended = listener;
  }

  onSessionCheck(check: SessionCheck): void {
    this.check = check;
  }

  handle(kind: StreamKind, handlers: StreamHandlers): void {
    this.handlers[kind] = handlers;
  }

  get open(): boolean {
    return this.socket !== null;
  }

  positionOf(stream: Stream): number | undefined {
    return this.positions.get(key(stream));
  }

  connect(): void {
    this.active = true;
    if (this.socket) return;
    const scheme = window.location.protocol === "https:" ? "wss:" : "ws:";
    const socket = new WebSocket(`${scheme}//${window.location.host}/api/v1/events`); // same origin only (P1)
    // Frames and the close share one queue, so a close never interleaves with a frame's handling (a resync in
    // flight finishes first), and a frame still queued from a socket that has been let go is dropped.
    socket.addEventListener("message", (event: MessageEvent) => {
      this.enqueue(() => (this.socket === socket ? this.receive(String(event.data)) : undefined));
    });
    socket.addEventListener("close", (event: CloseEvent) => {
      if (this.socket !== socket) return; // a socket this tab already let go
      this.socket = null;
      this.enqueue(() => this.closed(event.code));
    });
    this.socket = socket;
  }

  /** At session end (P9): close without reconnecting and forget every position and subscription. */
  disconnect(): void {
    this.active = false;
    this.cancelRetry?.();
    this.cancelRetry = null;
    const socket = this.socket;
    this.socket = null;
    socket?.close(1000);
    this.wanted.clear();
    this.positions.clear();
    this.applied.clear();
    this.resyncing.clear();
    lostStreams.clear();
    this.attempt = 0;
  }

  /** Subscribe with `after` set to the stream's position when it has one (P24; M2a). */
  subscribe(stream: Stream): void {
    lostStreams.delete(key(stream));
    if (this.wanted.has(key(stream))) return; // already followed: `hello` resubscribes it after a reconnect
    this.wanted.set(key(stream), stream);
    this.sendSubscribe(stream, this.positions.get(key(stream)));
  }

  /** Stop following a stream; its position is kept, so a later subscribe replays what was missed. */
  unsubscribe(stream: Stream): void {
    if (this.wanted.delete(key(stream))) this.send({ type: "unsubscribe", stream });
  }

  /** Never let one failure stop the queue: every later frame must still be handled. */
  private enqueue(work: () => unknown): void {
    this.queue = this.queue.then(async () => { await work(); }).catch(() => undefined);
  }

  private send(frame: object): void {
    if (this.socket?.readyState === 1) this.socket.send(JSON.stringify(frame));
  }

  private sendSubscribe(stream: Stream, after: number | undefined): void {
    this.send(after === undefined ? { type: "subscribe", stream } : { type: "subscribe", stream, after });
  }

  private async receive(raw: string): Promise<void> {
    let frame: { type?: string; stream?: Stream; head?: number };
    try {
      frame = JSON.parse(raw);
    } catch {
      return;
    }
    if (!frame || typeof frame !== "object") return;
    switch (frame.type) {
      case "hello":
        this.helloAt = now();
        for (const stream of this.wanted.values()) this.sendSubscribe(stream, this.positions.get(key(stream)));
        return;
      case "subscribed":
        if (frame.stream && frame.head !== undefined && !this.positions.has(key(frame.stream))) {
          this.positions.set(key(frame.stream), frame.head); // live delivery starts after the head
        }
        if (frame.stream && this.resyncing.has(key(frame.stream))) {
          // Events for the stream wait in the frame queue until this read is merged (P28).
          await this.run(frame.stream, () => this.handlers[frame.stream!.kind]?.resync(frame.stream!), false);
          this.resyncing.delete(key(frame.stream));
        }
        return;
      case "replay_unavailable":
        if (frame.stream) this.resync(frame.stream);
        return;
      case "subscribe_refused":
      case "stream_ended":
        if (frame.stream) await this.lose(frame.stream);
        return;
      case "event":
        await this.apply(frame as unknown as EventFrame);
        return;
      default:
        return; // an unknown frame type is ignored (P30)
    }
  }

  /** P25: once per event identifier, in order, resyncing rather than skipping a gap. */
  private async apply(event: EventFrame): Promise<void> {
    const stream = { kind: event.stream_kind, id: event.stream_id };
    const position = this.positions.get(key(stream));
    if (this.applied.has(event.event_id) || (position !== undefined && event.stream_sequence <= position)) return;
    if (this.resyncing.has(key(stream))) return; // the resync's HTTP read covers it
    if (position !== undefined && event.stream_sequence > position + 1) {
      this.resync(stream);
      return;
    }
    this.positions.set(key(stream), event.stream_sequence);
    this.applied.add(event.event_id);
    if (this.applied.size > APPLIED_LIMIT) this.applied.delete(this.applied.values().next().value as string);
    this.attempt = 0; // events are flowing: the connection works, so the backoff starts over (H9)
    if (!KNOWN_TYPES.has(event.event_type)) {
      if (!this.warned.has(event.event_type)) {
        this.warned.add(event.event_type);
        console.info(`Concord: ignoring unknown event type ${event.event_type}`); // P30: once per type
      }
      return;
    }
    const handlers = this.handlers[stream.kind];
    if (event.event_version > KNOWN_EVENT_VERSION) {
      // P30: a newer shape of a known event is not applied; re-read what it affects over HTTP instead.
      await this.run(stream, () => (handlers?.refetch ? handlers.refetch(event) : handlers?.resync(stream)), true);
      return;
    }
    await this.run(stream, () => handlers?.apply(event), true);
  }

  /** Run a handler. A failed apply resyncs its stream rather than leave a gap; a failed resync waits for the next
   * trigger, so a persistent failure never loops. */
  private async run(stream: Stream, work: () => unknown, resyncOnFailure: boolean): Promise<void> {
    try {
      await work();
    } catch {
      if (resyncOnFailure && this.wanted.has(key(stream))) this.resync(stream);
    }
  }

  /** P28: subscribe without `after` first, so an event committed meanwhile arrives live, then read over HTTP. */
  private resync(stream: Stream): void {
    this.positions.delete(key(stream));
    this.resyncing.add(key(stream));
    this.sendSubscribe(stream, undefined);
  }

  private async lose(stream: Stream): Promise<void> {
    this.wanted.delete(key(stream));
    this.positions.delete(key(stream));
    this.resyncing.delete(key(stream));
    lostStreams.add(key(stream));
    await this.run(stream, () => this.handlers[stream.kind]?.lost(stream), false);
  }

  /** P27's close codes. */
  private async closed(code: number): Promise<void> {
    if (!this.active) return;
    // A connection that stayed up a while was working, even if it was quiet: start the backoff over (H9).
    if (this.helloAt !== null && now() - this.helloAt >= HEALTHY_MS) this.attempt = 0;
    this.helloAt = null;
    if (code === CLOSE_SESSION_ENDED) {
      this.ended(); // never reconnect after 4001
      return;
    }
    if (code === CLOSE_RESYNC) {
      for (const stream of this.wanted.values()) {
        this.positions.delete(key(stream));
        this.resyncing.add(key(stream));
      }
    } else {
      if (!(await this.check())) return; // the session ended: P9 has run
      if (code === CLOSE_SESSION_RENEWED) {
        this.connect();
        return;
      }
    }
    // A transport loss, a refused handshake, or a 4003: reconnect on the backoff. The step count resets once events
    // flow again or after a connection that stayed up (above), so one failing right after `hello` never loops (H9).
    const base = BACKOFF_MS[Math.min(this.attempt, BACKOFF_MS.length - 1)];
    this.attempt += 1;
    const wait = base / 2 + Math.random() * (base / 2); // jitter within the bound
    this.cancelRetry = delay(() => {
      this.cancelRetry = null;
      if (this.active) this.connect();
    }, wait);
  }
}

export const live = new Live();
