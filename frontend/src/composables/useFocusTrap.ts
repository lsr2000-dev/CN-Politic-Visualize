import { nextTick, onBeforeUnmount, watch, type Ref } from "vue";

const FOCUSABLE = [
  "a[href]",
  "button:not([disabled])",
  "input:not([disabled])",
  "select:not([disabled])",
  "textarea:not([disabled])",
  "[tabindex]:not([tabindex='-1'])",
].join(",");

/**
 * Modal dialog focus management for custom overlays: initial focus, Tab
 * containment and focus restoration on close. Native <dialog> panels use
 * showModal() and inherit the browser's equivalent behavior.
 */
export function useFocusTrap(
  active: Ref<boolean>,
  container: Ref<HTMLElement | null | undefined>,
) {
  let previous: HTMLElement | null = null;
  let armed = false;

  function focusable(root: HTMLElement): HTMLElement[] {
    return Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(
      (element) => element.offsetParent !== null || element.getClientRects().length > 0,
    );
  }

  function restore(): void {
    const target = previous;
    previous = null;
    if (target?.isConnected) target.focus({ preventScroll: true });
  }

  function onKeydown(event: KeyboardEvent): void {
    if (event.key !== "Tab") return;
    const root = container.value;
    if (!root) return;
    const items = focusable(root);
    if (!items.length) {
      event.preventDefault();
      root.focus({ preventScroll: true });
      return;
    }
    const first = items[0];
    const last = items[items.length - 1];
    const focused = document.activeElement;
    if (event.shiftKey) {
      if (focused === first || !root.contains(focused)) {
        event.preventDefault();
        last.focus();
      }
    } else if (focused === last || !root.contains(focused)) {
      event.preventDefault();
      first.focus();
    }
  }

  function bind(): void {
    document.addEventListener("keydown", onKeydown, true);
  }

  function unbind(): void {
    document.removeEventListener("keydown", onKeydown, true);
  }

  async function focusInitial(): Promise<void> {
    await nextTick();
    const root = container.value;
    if (!root) return;
    const preferred = root.querySelector<HTMLElement>("[data-autofocus]");
    const target = preferred ?? focusable(root)[0] ?? root;
    target.focus({ preventScroll: true });
  }

  watch(
    active,
    async (open, wasOpen) => {
      if (typeof document === "undefined") return;
      if (open && !wasOpen) {
        previous = document.activeElement instanceof HTMLElement ? document.activeElement : null;
        armed = true;
        bind();
        await focusInitial();
        return;
      }
      if (!open && wasOpen && armed) {
        armed = false;
        unbind();
        restore();
      }
    },
    { immediate: true, flush: "post" },
  );

  onBeforeUnmount(() => {
    if (!armed || typeof document === "undefined") return;
    armed = false;
    unbind();
    restore();
  });
}
