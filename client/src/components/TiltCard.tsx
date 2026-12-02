import { useCallback, useEffect, useRef } from "react";
import { cn } from "@/lib/utils";
import { subscribePointerMotion } from "@/lib/pointerMotion";

interface TiltCardProps extends React.HTMLAttributes<HTMLElement> {
  /** Render as a div (default) or an interactive element */
  as?: "div" | "button" | "a";
  /** Max rotation in degrees at the card edges */
  maxTilt?: number;
  type?: "button" | "submit";
  href?: string;
  target?: string;
  rel?: string;
}

/**
 * Card that tilts toward the cursor with a specular highlight tracking the
 * pointer — light rolling over latex. Pairs with the `.tilt-card` /
 * `.tilt-shine` styles in index.css. No-op for touch-only devices and
 * reduced-motion users (handlers bail before touching styles).
 */
export default function TiltCard({
  as = "div",
  maxTilt = 5,
  className,
  children,
  onMouseEnter: userOnMouseEnter,
  onMouseMove: userOnMouseMove,
  onMouseLeave: userOnMouseLeave,
  ...rest
}: TiltCardProps) {
  const ref = useRef<HTMLElement | null>(null);
  const raf = useRef(0);
  const enabledRef = useRef(false);
  const lastPosRef = useRef({ x: 0, y: 0 });
  const rectRef = useRef<DOMRect | null>(null);
  const invalidationAttachedRef = useRef(false);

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
      if (!enabled) {
        if (raf.current) {
          cancelAnimationFrame(raf.current);
          raf.current = 0;
        }
        detachInvalidation();
        rectRef.current = null;
        if (ref.current) ref.current.style.transform = "";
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
    };
  }, [detachInvalidation]);

  const handleMouseEnter = (e: React.MouseEvent<HTMLElement>) => {
    userOnMouseEnter?.(e);
    const el = ref.current;
    if (!el || !enabledRef.current) return;
    rectRef.current = el.getBoundingClientRect();
    attachInvalidation();
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLElement>) => {
    userOnMouseMove?.(e);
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
      const px = (lastPosRef.current.x - rect.left) / rect.width;
      const py = (lastPosRef.current.y - rect.top) / rect.height;
      target.style.transform = `perspective(800px) rotateX(${((0.5 - py) * maxTilt).toFixed(2)}deg) rotateY(${((px - 0.5) * maxTilt).toFixed(2)}deg)`;
      target.style.setProperty("--shine-x", `${(px * 100).toFixed(1)}%`);
      target.style.setProperty("--shine-y", `${(py * 100).toFixed(1)}%`);
    });
  };

  const handleMouseLeave = (e: React.MouseEvent<HTMLElement>) => {
    userOnMouseLeave?.(e);
    if (raf.current) {
      cancelAnimationFrame(raf.current);
      raf.current = 0;
    }
    detachInvalidation();
    rectRef.current = null;
    const el = ref.current;
    if (el) el.style.transform = "";
  };

  const Comp = as as React.ElementType;
  return (
    <Comp
      ref={ref}
      {...rest}
      onMouseEnter={handleMouseEnter}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
      className={cn("tilt-card tilt-shine relative", className)}
    >
      {children}
    </Comp>
  );
}
