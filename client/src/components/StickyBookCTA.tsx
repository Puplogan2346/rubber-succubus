import { useEffect, useState } from "react";
import { Link } from "wouter";
import { ArrowRight } from "lucide-react";
import { AnimatePresence, m } from "framer-motion";
import { prefetchRoute } from "@/lib/routes";

/**
 * Mobile-only booking bar that slides in after the visitor scrolls past the
 * hero. Mounted on browse pages (Home, Gallery) — the funnel pages already
 * have their own CTAs.
 */
export default function StickyBookCTA() {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const onScroll = () => setVisible(window.scrollY > 600);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <AnimatePresence>
      {visible && (
        <m.div
          initial={{ y: 80, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          exit={{ y: 80, opacity: 0 }}
          transition={{ duration: 0.25 }}
          className="md:hidden fixed bottom-0 left-0 right-0 z-30 p-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] bg-black/90 backdrop-blur-md border-t border-red-900/30"
        >
          <Link
            href="/services"
            data-haptic="medium"
            onMouseEnter={() => prefetchRoute("/services")}
            onFocus={() => prefetchRoute("/services")}
            className="w-full min-h-11 btn-sheen bg-red-700 hover:bg-red-600 text-white py-3 px-4 rounded-sm uppercase tracking-wider font-semibold text-sm flex items-center justify-center gap-2 transition-colors"
          >
            See services
            <ArrowRight aria-hidden="true" className="w-4 h-4" />
          </Link>
        </m.div>
      )}
    </AnimatePresence>
  );
}
