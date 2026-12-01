import { useEffect, useRef } from "react";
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
  onMouseMove: userOnMouseMove,
  onMouseLeave: userOnMouseLeave,
  ...rest
}: TiltCardProps) {
  const ref = useRef<HTMLElement | null>(null);
  const raf = useRef(0);
  const enabledRef = useRef(false);

  useEffect(() => {
    const unsubscribe = subscribePointerMotion((enabled) => {
      enabledRef.current = enabled;
      if (!enabled) {
        if (raf.current) {
          cancelAnimationFrame(raf.current);
          raf.current = 0;
        }
        if (ref.current) ref.current.style.transform = "";
      }
    });

    return () => {
      unsubscribe();
      if (raf.current) {
        cancelAnimationFrame(raf.current);
        raf.current = 0;
      }
    };
  }, []);

  const handleMouseMove = (e: React.MouseEvent<HTMLElement>) => {
    userOnMouseMove?.(e);
    const el = ref.current;
    if (!el || !enabledRef.current) return;
    const { clientX, clientY } = e;
    if (raf.current) cancelAnimationFrame(raf.current);
    raf.current = requestAnimationFrame(() => {
      raf.current = 0;
      const rect = el.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) return;
      const px = (clientX - rect.left) / rect.width;
      const py = (clientY - rect.top) / rect.height;
      el.style.transform = `perspective(800px) rotateX(${((0.5 - py) * maxTilt).toFixed(2)}deg) rotateY(${((px - 0.5) * maxTilt).toFixed(2)}deg)`;
      el.style.setProperty("--shine-x", `${(px * 100).toFixed(1)}%`);
      el.style.setProperty("--shine-y", `${(py * 100).toFixed(1)}%`);
    });
  };

  const handleMouseLeave = (e: React.MouseEvent<HTMLElement>) => {
    userOnMouseLeave?.(e);
    if (raf.current) {
      cancelAnimationFrame(raf.current);
      raf.current = 0;
    }
    const el = ref.current;
    if (el) el.style.transform = "";
  };

  const Comp = as as React.ElementType;
  return (
    <Comp
      ref={ref}
      {...rest}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
      className={cn("tilt-card tilt-shine relative", className)}
    >
      {children}
    </Comp>
  );
}
