// The live connection (`10` P23, P27). Stage 1 opens the one socket per signed-in tab and runs the session-end
// handler on 4001; subscriptions, replay, resync, and reconnection are stage 3's.
export const CLOSE_SESSION_ENDED = 4001;

type Listener = () => void;

class Live {
  private socket: WebSocket | null = null;
  private ended: Listener = () => {};

  onSessionEnded(listener: Listener): void {
    this.ended = listener;
  }

  get open(): boolean {
    return this.socket !== null;
  }

  connect(): void {
    if (this.socket) return;
    const scheme = window.location.protocol === "https:" ? "wss:" : "ws:";
    const socket = new WebSocket(`${scheme}//${window.location.host}/api/v1/events`); // same origin only (P1)
    socket.addEventListener("close", (event) => {
      if (this.socket !== socket) return; // a socket this tab already let go
      this.socket = null;
      if (event.code === CLOSE_SESSION_ENDED) this.ended(); // never reconnect after 4001 (P27)
    });
    this.socket = socket;
  }

  disconnect(): void {
    const socket = this.socket;
    this.socket = null;
    socket?.close(1000);
  }
}

export const live = new Live();
