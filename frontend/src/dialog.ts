// P34's dialog behaviour for the host's own dialogs: focus moves in on open, Tab stays inside, Escape closes, and focus
// returns to where it was on close. Confirmations that need no more than a yes or no use the browser's own confirm
// dialog: it is modal and the browser manages its focus (checked in T31's browser run once H6 is chosen).
import { nextTick, onUnmounted, watch, type Ref } from "vue";

const FOCUSABLE = 'button:not([disabled]), [href], input:not([disabled]), textarea:not([disabled]), select, ' +
  '[tabindex]:not([tabindex="-1"])';

export function useDialog(element: Ref<HTMLElement | null>, open: Ref<boolean>, close: () => void): void {
  let returnTo: HTMLElement | null = null;

  function onKey(event: KeyboardEvent): void {
    if (event.key === "Escape") {
      event.preventDefault();
      close();
      return;
    }
    if (event.key !== "Tab" || !element.value) return;
    const items = [...element.value.querySelectorAll<HTMLElement>(FOCUSABLE)];
    if (items.length === 0) return;
    const first = items[0];
    const last = items[items.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  watch(open, async (isOpen) => {
    if (isOpen) {
      returnTo = document.activeElement as HTMLElement | null;
      await nextTick();
      document.addEventListener("keydown", onKey); // Escape works wherever focus is
      element.value?.querySelector<HTMLElement>(FOCUSABLE)?.focus();
    } else {
      document.removeEventListener("keydown", onKey);
      returnTo?.focus();
      returnTo = null;
    }
  });
  onUnmounted(() => document.removeEventListener("keydown", onKey));
}
