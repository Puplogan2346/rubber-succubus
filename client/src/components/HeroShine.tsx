import { useEffect, useRef } from "react";
import { subscribePointerMotion } from "@/lib/pointerMotion";

/**
 * Specular highlight that follows the cursor across the hero, like light
 * moving over latex. Mounts as an overlay inside a `relative` container and
 * listens on that parent. Skipped for reduced-motion and touch-only devices.
 */
export default function HeroShine() {
  const wrapRef = useRef<HTMLDivElement>(null);
  const glowRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const wrap = wrapRef.current;
    const glow = glowRef.current;
    const parent = wrap?.parentElement;
    if (!wrap || !glow || !parent) return;

    let active = false;
    let raf = 0;
    let lastX = 0;
    let lastY = 0;
    let cachedRect: DOMRect | null = null;

    const cancelPending = () => {
      if (raf) {
        cancelAnimationFrame(raf);
        raf = 0;
      }
    };

    const invalidateRect = () => {
      cachedRect = null;
    };

    const onEnter = () => {
      cachedRect = parent.getBoundingClientRect();
      glow.style.willChange = "transform";
    };

    const onMove = (e: MouseEvent) => {
      lastX = e.clientX;
      lastY = e.clientY;
      if (raf) return;
      raf = requestAnimationFrame(() => {
        raf = 0;
        const rect = cachedRect ?? (cachedRect = parent.getBoundingClientRect());
        if (rect.width === 0 || rect.height === 0) return;
        if (!glow.style.willChange) glow.style.willChange = "transform";
        const tx = lastX - rect.left - 560;
        const ty = lastY - rect.top - 560;
        glow.style.transform = `translate3d(${tx}px, ${ty}px, 0)`;
        glow.style.opacity = "1";
      });
    };

    const onLeave = () => {
      cancelPending();
      invalidateRect();
      glow.style.opacity = "0";
      glow.style.willChange = "";
    };

    const attach = () => {
      if (active) return;
      active = true;
      parent.addEventListener("mouseenter", onEnter, { passive: true });
      parent.addEventListener("mousemove", onMove, { passive: true });
      parent.addEventListener("mouseleave", onLeave, { passive: true });
      window.addEventListener("scroll", invalidateRect, { passive: true });
      window.addEventListener("resize", invalidateRect, { passive: true });
    };

    const detach = () => {
      if (!active) return;
      active = false;
      parent.removeEventListener("mouseenter", onEnter);
      parent.removeEventListener("mousemove", onMove);
      parent.removeEventListener("mouseleave", onLeave);
      window.removeEventListener("scroll", invalidateRect);
      window.removeEventListener("resize", invalidateRect);
      cancelPending();
      invalidateRect();
      glow.style.opacity = "0";
      glow.style.willChange = "";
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
      ref={wrapRef}
      aria-hidden="true"
      className="absolute inset-0 overflow-hidden pointer-events-none z-[1]"
    >
      <div
        ref={glowRef}
        className="absolute top-0 left-0 w-[1120px] h-[1120px] opacity-0"
        style={{
          background:
            "radial-gradient(560px circle at center, rgba(255,236,220,0.08), rgba(193,0,31,0.05) 40%, transparent 70%)",
          transform: "translate3d(-1120px, -1120px, 0)",
        }}
      />
    </div>
  );
}
