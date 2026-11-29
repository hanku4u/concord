// The host clock and timer, injectable for tests (`10` "Testing": timers and the clock are injected). `now()` is
// reactive: a view that reads it re-renders when `refresh()` runs, which `at()` does at a scheduled instant, so a
// time-bound control (the edit window, P17) disappears at its deadline without waiting for other changes.
import { ref } from "vue";

let source: () => number = () => Date.now();
let schedule: (callback: () => void, delayMs: number) => () => void = (callback, delayMs) => {
  const handle = setTimeout(callback, delayMs);
  return () => clearTimeout(handle);
};
const tick = ref(0);

export function now(): number {
  void tick.value; // the reactive dependency
  return source();
}

export function setClock(next: () => number): void {
  source = next;
  refresh();
}

export function setScheduler(next: (callback: () => void, delayMs: number) => () => void): void {
  schedule = next;
}

export function refresh(): void {
  tick.value++;
}

/** Run `callback` after `delayMs` on the injectable timer; returns a cancel function. */
export function delay(callback: () => void, delayMs: number): () => void {
  return schedule(callback, delayMs);
}

/** Re-render time-bound views at `instantMs`; returns a cancel function. */
export function at(instantMs: number): () => void {
  return schedule(refresh, Math.max(0, instantMs - source()));
}
