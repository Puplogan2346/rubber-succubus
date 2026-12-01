import { useEffect, useRef, useState } from "react";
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
  const [pointerEnabled, setPointerEnabled] = useState(false);
  const x = useMotionValue(0);
  const y = useMotionValue(0);
  const springX = useSpring(x, { stiffness: 260, damping: 18 });
  const springY = useSpring(y, { stiffness: 260, damping: 18 });

  useEffect(() => {
    const unsubscribe = subscribePointerMotion((enabled) => {
      enabledRef.current = enabled;
      setPointerEnabled(enabled);
      if (!enabled) {
        if (raf.current) {
          cancelAnimationFrame(raf.current);
          raf.current = 0;
        }
        x.set(0);
        y.set(0);
      }
    });

    return () => {
      unsubscribe();
      if (raf.current) {
        cancelAnimationFrame(raf.current);
        raf.current = 0;
      }
      springX.stop();
      springY.stop();
    };
  }, [x, y, springX, springY]);

  const onMouseMove = (e: React.MouseEvent) => {
    const el = ref.current;
    if (!el || !enabledRef.current) return;
    const { clientX, clientY } = e;
    if (raf.current) cancelAnimationFrame(raf.current);
    raf.current = requestAnimationFrame(() => {
      raf.current = 0;
      const rect = el.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) return;
      x.set((clientX - (rect.left + rect.width / 2)) * strength);
      y.set((clientY - (rect.top + rect.height / 2)) * strength);
    });
  };

  const onMouseLeave = () => {
    if (raf.current) {
      cancelAnimationFrame(raf.current);
      raf.current = 0;
    }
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
      style={pointerEnabled ? { x: springX, y: springY } : undefined}
      whileHover={pointerEnabled ? { scale } : undefined}
      onMouseMove={onMouseMove}
      onMouseLeave={onMouseLeave}
    >
      {children}
    </m.div>
  );
}
