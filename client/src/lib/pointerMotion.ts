/**
 * Subscribes to whether desktop hover motion effects should be active:
 * `(hover: hover)` AND NOT `(prefers-reduced-motion: reduce)`.
 *
 * Caches MediaQueryList instances and reacts to live OS/device changes
 * instead of allocating matchMedia objects on every mousemove event.
 */
export function subscribePointerMotion(
  onChange: (enabled: boolean) => void
): () => void {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    onChange(false);
    return () => {};
  }

  const hoverQuery = window.matchMedia("(hover: hover)");
  const reducedQuery = window.matchMedia("(prefers-reduced-motion: reduce)");

  const update = () => {
    onChange(hoverQuery.matches && !reducedQuery.matches);
  };

  update();

  // Safari 14.0+ supports addEventListener; fall back to addListener for legacy WebKit.
  const add = (mq: MediaQueryList) => {
    if (typeof mq.addEventListener === "function") {
      mq.addEventListener("change", update);
    } else {
      mq.addListener(update);
    }
  };
  const remove = (mq: MediaQueryList) => {
    if (typeof mq.removeEventListener === "function") {
      mq.removeEventListener("change", update);
    } else {
      mq.removeListener(update);
    }
  };

  add(hoverQuery);
  add(reducedQuery);
  return () => {
    remove(hoverQuery);
    remove(reducedQuery);
  };
}
