import { useCallback, useEffect, useRef, useState } from "react";
import { m, useMotionValue, useSpring } from "framer-motion";
import { subscribePointerMotion } from "@/lib/pointerMotion";
import { cn } from "@/lib/utils";

interface MagneticProps {
  children: React.ReactNode;
  className?: string;
  /** How strongly the element follows the cursor (0–1) */
  strength?: number;
  /** Hover scale, on top of the magnetic pull */
  scale?: number;
}

const IDLE_SCALE = { scale: 1 };
const INSTANT_TRANSITION = { duration: 0 };

/**
 * Wrapper that makes its child gently pull toward the cursor while hovered,
 * springing back on leave. Replaces the plain hover-scale wrappers around
 * CTA buttons. Disabled on touch devices and when prefers-reduced-motion: reduce is active.
 */
export default function Magnetic({
  children,
  className,
  strength = 0.18,
  scale = 1.03,
}: MagneticProps) {
  const ref = useRef<HTMLDivElement>(null);
  const raf = useRef(0);
  const enabledRef = useRef(false);
  const lastPosRef = useRef({ x: 0, y: 0 });
  const rectRef = useRef<DOMRect | null>(null);
  const invalidationAttachedRef = useRef(false);
  const [pointerEnabled, setPointerEnabled] = useState(false);
  const x = useMotionValue(0);
  const y = useMotionValue(0);
  const springX = useSpring(x, { stiffness: 260, damping: 18 });
  const springY = useSpring(y, { stiffness: 260, damping: 18 });

  const invalidateRect = useCallback(() => {
    rectRef.current = null;
  }, []);

  const attachInvalidation = useCallback(() => {
    if (invalidationAttachedRef.current) return;
    invalidationAttachedRef.current = true;
    window.addEventListener("scroll", invalidateRect, { passive: true });
    window.addEventListener("resize", invalidateRect, { passive: true });
  }, [invalidateRect]);

  const detachInvalidation = useCallback(() => {
    if (!invalidationAttachedRef.current) return;
    invalidationAttachedRef.current = false;
    window.removeEventListener("scroll", invalidateRect);
    window.removeEventListener("resize", invalidateRect);
  }, [invalidateRect]);

  useEffect(() => {
    const unsubscribe = subscribePointerMotion((enabled) => {
      enabledRef.current = enabled;
      setPointerEnabled(enabled);
      if (!enabled) {
        if (raf.current) {
          cancelAnimationFrame(raf.current);
          raf.current = 0;
        }
        detachInvalidation();
        rectRef.current = null;
        springX.stop();
        springY.stop();
        x.jump(0);
        y.jump(0);
        springX.jump(0);
        springY.jump(0);
      }
    });

    return () => {
      unsubscribe();
      if (raf.current) {
        cancelAnimationFrame(raf.current);
        raf.current = 0;
      }
      detachInvalidation();
      rectRef.current = null;
      springX.stop();
      springY.stop();
    };
  }, [x, y, springX, springY, detachInvalidation]);

  const onMouseEnter = () => {
    const el = ref.current;
    if (!el || !enabledRef.current) return;
    rectRef.current = el.getBoundingClientRect();
    attachInvalidation();
  };

  const onMouseMove = (e: React.MouseEvent) => {
    const el = ref.current;
    if (!el || !enabledRef.current) return;
    lastPosRef.current.x = e.clientX;
    lastPosRef.current.y = e.clientY;
    if (raf.current) return;
    raf.current = requestAnimationFrame(() => {
      raf.current = 0;
      const target = ref.current;
      if (!target || !enabledRef.current) return;
      let rect = rectRef.current;
      if (!rect) {
        rect = target.getBoundingClientRect();
        rectRef.current = rect;
        attachInvalidation();
      }
      if (rect.width === 0 || rect.height === 0) return;
      x.set((lastPosRef.current.x - (rect.left + rect.width / 2)) * strength);
      y.set((lastPosRef.current.y - (rect.top + rect.height / 2)) * strength);
    });
  };

  const onMouseLeave = () => {
    if (raf.current) {
      cancelAnimationFrame(raf.current);
      raf.current = 0;
    }
    detachInvalidation();
    rectRef.current = null;
    x.set(0);
    y.set(0);
  };

  return (
    <m.div
      ref={ref}
      className={cn(
        "motion-safe:active:scale-[0.97] motion-safe:transition-[scale] motion-safe:duration-150",
        className
      )}
      initial={false}
      style={pointerEnabled ? { x: springX, y: springY } : undefined}
      animate={IDLE_SCALE}
      whileHover={pointerEnabled ? { scale } : IDLE_SCALE}
      transition={pointerEnabled ? undefined : INSTANT_TRANSITION}
      onMouseEnter={onMouseEnter}
      onMouseMove={onMouseMove}
      onMouseLeave={onMouseLeave}
    >
      {children}
    </m.div>
  );
}
