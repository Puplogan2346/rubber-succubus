import { useEffect, useRef } from "react";
import { subscribePointerMotion } from "@/lib/pointerMotion";

/**
 * Specular highlight that follows the cursor across the hero, like light
 * moving over latex. Mounts as an overlay inside a `relative` container and
 * listens on that parent. Skipped for reduced-motion and touch-only devices.
 */
export default function HeroShine() {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    const parent = el?.parentElement;
    if (!el || !parent) return;

    let active = false;
    let raf = 0;
    let lastX = 0;
    let lastY = 0;

    const cancelPending = () => {
      if (raf) {
        cancelAnimationFrame(raf);
        raf = 0;
      }
    };

    const onMove = (e: MouseEvent) => {
      lastX = e.clientX;
      lastY = e.clientY;
      if (raf) return;
      raf = requestAnimationFrame(() => {
        raf = 0;
        const rect = parent.getBoundingClientRect();
        if (rect.width === 0 || rect.height === 0) return;
        const x = ((lastX - rect.left) / rect.width) * 100;
        const y = ((lastY - rect.top) / rect.height) * 100;
        el.style.background = `radial-gradient(560px circle at ${x}% ${y}%, rgba(255,236,220,0.08), rgba(193,0,31,0.05) 40%, transparent 70%)`;
      });
    };

    const onLeave = () => {
      cancelPending();
      el.style.background = "transparent";
    };

    const attach = () => {
      if (active) return;
      active = true;
      parent.addEventListener("mousemove", onMove, { passive: true });
      parent.addEventListener("mouseleave", onLeave, { passive: true });
    };

    const detach = () => {
      if (!active) return;
      active = false;
      parent.removeEventListener("mousemove", onMove);
      parent.removeEventListener("mouseleave", onLeave);
      cancelPending();
      el.style.background = "transparent";
    };

    const unsubscribe = subscribePointerMotion((enabled) => {
      if (enabled) attach();
      else detach();
    });

    return () => {
      unsubscribe();
      detach();
    };
  }, []);

  return <div ref={ref} aria-hidden="true" className="absolute inset-0 pointer-events-none z-[1]" />;
}
