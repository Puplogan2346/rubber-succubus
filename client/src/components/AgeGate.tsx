import { useState } from "react";
import { Button } from "@/components/ui/button";
import { m, useReducedMotion } from "framer-motion";
import { brand } from "@/config/site";
import { notifySuccess } from "@/lib/haptics";
import { prefetchRoute } from "@/lib/routes";

const STORAGE_KEY = "rs-age-verified";

// localStorage can throw in private browsing modes; treat that as unverified.
function readVerified(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) === "true";
  } catch {
    return false;
  }
}

interface AgeGateProps {
  /** Allow compliance routes (/privacy, /terms, /2257) to render without 18+ prompt. */
  bypass?: boolean;
  /** Mounted only after 18+ verification (e.g. Analytics). Never mounted on unverified bypass. */
  afterVerified?: React.ReactNode;
  children: React.ReactNode;
}

/**
 * App-level 18+ gate. Wraps the router so content routes — including deep
 * links — require confirmation before rendering, while compliance routes can
 * bypass directly. Verification persists across sessions via localStorage.
 */
export default function AgeGate({
  bypass = false,
  afterVerified,
  children,
}: AgeGateProps) {
  const [verified, setVerified] = useState(readVerified);
  const prefersReducedMotion = useReducedMotion();

  const handleEnter = () => {
    try {
      localStorage.setItem(STORAGE_KEY, "true");
    } catch {
      // Private mode: proceed for this session only.
    }
    notifySuccess();
    setVerified(true);
  };

  const warmCurrentRoute = () => {
    if (typeof window !== "undefined") {
      prefetchRoute(window.location.pathname);
    }
  };

  if (verified) {
    return (
      <>
        {afterVerified}
        {children}
      </>
    );
  }

  if (bypass) return <>{children}</>;

  const instant = Boolean(prefersReducedMotion);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="age-gate-title"
      aria-describedby="age-gate-description"
      className="min-h-svh w-full flex items-center justify-center bg-black relative z-[60] overflow-hidden pt-[calc(1.5rem+env(safe-area-inset-top))] pb-[calc(1.5rem+env(safe-area-inset-bottom))]"
    >
      {/* Shiny textured background */}
      <div aria-hidden="true" className="absolute inset-0 pointer-events-none">
        <div className="absolute inset-0 bg-gradient-to-b from-red-950/3 via-black to-black" />
        <div className="absolute inset-0 opacity-30" style={{
          backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noise'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.8' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noise)' opacity='0.05'/%3E%3C/svg%3E")`,
          backgroundSize: '256px 256px'
        }} />
        <div className="absolute inset-0 bg-gradient-to-br from-white/[0.015] via-transparent to-transparent" />
      </div>

      {/* Radial glow behind logo */}
      <div
        aria-hidden="true"
        className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-red-900/10 rounded-full blur-[120px] pointer-events-none"
      />

      <m.div
        initial={instant ? false : { opacity: 0, scale: 0.98 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={instant ? { duration: 0 } : { duration: 0.25, ease: "easeOut" }}
        className="relative z-10 w-full text-center px-5 max-w-md"
      >
        {/* Logo emblem */}
        <m.div
          initial={instant ? false : { opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={instant ? { duration: 0 } : { delay: 0.04, duration: 0.22 }}
          className="mb-8 flex justify-center"
        >
          <div
            aria-hidden="true"
            className="w-20 h-20 bg-gradient-to-br from-red-800 to-red-950 rounded-full flex items-center justify-center border border-red-700/60 shadow-lg shadow-red-900/30"
          >
            <span className="text-4xl font-serif italic text-red-200">R</span>
          </div>
        </m.div>

        <m.h1
          id="age-gate-title"
          initial={instant ? false : { opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={instant ? { duration: 0 } : { delay: 0.08, duration: 0.22 }}
          className="text-5xl md:text-6xl font-serif italic text-cream mb-3 tracking-tight"
        >
          {brand.name}
        </m.h1>

        <m.div
          initial={instant ? false : { scaleX: 0 }}
          animate={{ scaleX: 1 }}
          transition={instant ? { duration: 0 } : { delay: 0.12, duration: 0.25 }}
          className="h-px bg-gradient-to-r from-transparent via-red-700 to-transparent mb-6"
        />

        <m.p
          initial={instant ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={instant ? { duration: 0 } : { delay: 0.14, duration: 0.2 }}
          className="text-xs uppercase tracking-[0.3em] text-red-400 mb-8"
        >
          Adults only
        </m.p>

        <m.p
          id="age-gate-description"
          initial={instant ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={instant ? { duration: 0 } : { delay: 0.16, duration: 0.2 }}
          className="text-cream/70 text-sm leading-relaxed mb-10"
        >
          This site contains adult content. Enter only if you’re 18 or older.
        </m.p>

        <m.div
          initial={instant ? false : { opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={instant ? { duration: 0 } : { delay: 0.18, duration: 0.22 }}
          className="flex flex-col gap-3 justify-center sm:flex-row"
        >
          <Button
            onClick={handleEnter}
            onMouseEnter={warmCurrentRoute}
            onFocus={warmCurrentRoute}
            data-haptic="none"
            className="btn-sheen min-h-11 h-auto whitespace-normal bg-red-700 hover:bg-red-600 text-white px-5 py-3 text-sm font-semibold shadow-lg shadow-red-900/40 transition-all hover:shadow-red-800/50"
          >
            I’m 18 or older
          </Button>
          <Button
            variant="outline"
            onClick={() => (window.location.href = "https://www.google.com")}
            className="min-h-11 h-auto border-cream/30 text-cream/70 hover:border-cream/60 hover:text-cream px-5 py-3 text-sm transition-all"
          >
            Exit
          </Button>
        </m.div>
      </m.div>
    </div>
  );
}
