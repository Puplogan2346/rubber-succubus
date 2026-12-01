import { useEffect, useRef } from "react";
import { subscribePointerMotion } from "@/lib/pointerMotion";

/**
 * Soft garnet glow that trails the pointer across the whole site, echoing
 * the hero's specular shine. Desktop pointers only; skipped entirely for
 * touch devices and reduced-motion users.
 */
export default function CursorGlow() {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;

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
        el.style.opacity = "1";
        // 200 = half the glow's 400px size, centering it on the cursor
        el.style.transform = `translate3d(${lastX - 200}px, ${lastY - 200}px, 0)`;
      });
    };

    const onLeave = () => {
      cancelPending();
      el.style.opacity = "0";
    };

    const attach = () => {
      if (active) return;
      active = true;
      window.addEventListener("mousemove", onMove, { passive: true });
      document.documentElement.addEventListener("mouseleave", onLeave, { passive: true });
    };

    const detach = () => {
      if (!active) return;
      active = false;
      window.removeEventListener("mousemove", onMove);
      document.documentElement.removeEventListener("mouseleave", onLeave);
      cancelPending();
      el.style.opacity = "0";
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

  return (
    <div
      ref={ref}
      aria-hidden="true"
      className="fixed top-0 left-0 w-[400px] h-[400px] rounded-full pointer-events-none z-20 opacity-0 transition-opacity duration-500"
      style={{
        background:
          "radial-gradient(circle, rgba(193,0,31,0.06), rgba(193,0,31,0.025) 40%, transparent 70%)",
      }}
    />
  );
}
