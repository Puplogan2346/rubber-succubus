import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation } from "wouter";
import { Menu, X } from "lucide-react";
import { m, AnimatePresence } from "framer-motion";
import { brand, commissions, primarySocials } from "@/config/site";
import { normalizePathname, prefetchRoute } from "@/lib/routes";
import AnnouncementBanner from "./AnnouncementBanner";
import ScrollProgress from "./ScrollProgress";

const navSocials = primarySocials.filter((social) => social.icon);

export const COMMISSION_CHIP = {
  open: { label: "Commissions open", dot: "bg-emerald-400", text: "text-emerald-300/80" },
  waitlist: { label: "Waitlist only", dot: "bg-amber-400", text: "text-amber-300/80" },
  closed: { label: "Commissions closed", dot: "bg-red-500", text: "text-red-400" },
} as const;

export function getCommissionChip(status: string) {
  const chip = Object.prototype.hasOwnProperty.call(COMMISSION_CHIP, status)
    ? COMMISSION_CHIP[status as keyof typeof COMMISSION_CHIP]
    : COMMISSION_CHIP.open;
  return { chip, shouldPing: status !== "closed" };
}

const navItems = [
  { label: "Services", path: "/services" },
  { label: "Gallery", path: "/gallery" },
  { label: "FAQ", path: "/faq" },
  { label: "Events", path: "/events" },
  { label: "Connect", path: "/connect" },
];

const FOCUSABLE_SELECTOR =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export default function Navigation() {
  const [location] = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [navHeight, setNavHeight] = useState<number | null>(null);
  const navRef = useRef<HTMLElement>(null);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  const currentPath = normalizePathname(location);
  const { chip, shouldPing } = getCommissionChip(commissions.status);

  const measureNavHeight = useCallback(() => {
    const navEl = navRef.current;
    if (!navEl) return;
    const h = Math.ceil(navEl.getBoundingClientRect().height);
    if (h > 0) setNavHeight((prev) => (prev === h ? prev : h));
  }, []);

  // Track sticky <nav> height (including AnnouncementBanner when visible) so
  // #mobile-menu always clears the bar cleanly with zero overlap.
  useEffect(() => {
    const navEl = navRef.current;
    if (!navEl) return;

    measureNavHeight();

    let ro: ResizeObserver | undefined;
    if (typeof ResizeObserver !== "undefined") {
      ro = new ResizeObserver(measureNavHeight);
      ro.observe(navEl);
    }
    window.addEventListener("resize", measureNavHeight, { passive: true });
    window.addEventListener("orientationchange", measureNavHeight, { passive: true });

    return () => {
      ro?.disconnect();
      window.removeEventListener("resize", measureNavHeight);
      window.removeEventListener("orientationchange", measureNavHeight);
    };
  }, [measureNavHeight]);

  // Close the drawer on route change (e.g., browser Back/Forward).
  useEffect(() => {
    setMobileOpen(false);
  }, [location]);

  // While the mobile menu is open: trap Tab focus strictly inside #mobile-menu,
  // close on Escape or desktop resize, lock body scroll, and restore focus to the
  // toggle on close when it remains visible.
  useEffect(() => {
    if (!mobileOpen) return;

    const getFocusables = (): HTMLElement[] => {
      const container = menuRef.current;
      if (!container) return [];
      return Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR)).filter(
        (el) => el.tabIndex !== -1 && el.getClientRects().length > 0
      );
    };

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        setMobileOpen(false);
        return;
      }
      if (e.key === "Tab") {
        const focusables = getFocusables();
        if (focusables.length === 0) {
          e.preventDefault();
          return;
        }
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        const active = document.activeElement as HTMLElement | null;

        if (!active || !menuRef.current?.contains(active)) {
          e.preventDefault();
          (e.shiftKey ? last : first).focus({ preventScroll: true });
          return;
        }
        if (e.shiftKey && active === first) {
          e.preventDefault();
          last.focus({ preventScroll: true });
        } else if (!e.shiftKey && active === last) {
          e.preventDefault();
          first.focus({ preventScroll: true });
        }
      }
    };

    const desktop = window.matchMedia("(min-width: 48rem)");
    const handleViewportChange = (event: MediaQueryListEvent) => {
      if (event.matches) setMobileOpen(false);
    };

    document.addEventListener("keydown", handleKeyDown);
    if (desktop.addEventListener) {
      desktop.addEventListener("change", handleViewportChange);
    } else {
      desktop.addListener(handleViewportChange);
    }

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    getFocusables()[0]?.focus({ preventScroll: true });

    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      if (desktop.removeEventListener) {
        desktop.removeEventListener("change", handleViewportChange);
      } else {
        desktop.removeListener(handleViewportChange);
      }
      document.body.style.overflow = previousOverflow;
      const toggle = toggleRef.current;
      if (toggle && toggle.isConnected && getComputedStyle(toggle).display !== "none") {
        toggle.focus({ preventScroll: true });
      }
    };
  }, [mobileOpen]);

  return (
    <>
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-[calc(0.75rem+env(safe-area-inset-top))] focus:left-4 focus:z-[60] focus:inline-flex focus:min-h-11 focus:items-center focus:rounded-sm focus:border focus:border-red-700/70 focus:bg-black focus:px-4 focus:py-2 focus:text-xs focus:font-semibold focus:uppercase focus:tracking-widest focus:text-cream focus:shadow-lg focus:outline-none focus:ring-2 focus:ring-red-500"
      >
        Skip to content
      </a>

      <nav
        ref={navRef}
        aria-label="Primary"
        className="sticky top-0 z-50 bg-black/90 backdrop-blur-md border-b border-red-900/20 pt-[env(safe-area-inset-top)]"
      >
        <div className="max-w-6xl mx-auto flex min-h-16 items-center justify-between gap-3 px-4 py-2 sm:px-6">
          {/* Logo */}
          <Link
            href="/"
            aria-current={currentPath === "/" ? "page" : undefined}
            onClick={() => setMobileOpen(false)}
            onMouseEnter={() => prefetchRoute("/")}
            onFocus={() => prefetchRoute("/")}
            className="group flex min-h-11 min-w-0 items-center gap-2.5"
          >
            <div
              aria-hidden="true"
              className="w-9 h-9 shrink-0 bg-gradient-to-br from-red-800 to-red-950 rounded-full flex items-center justify-center border border-red-700/60 group-hover:border-red-500 transition-colors"
            >
              <span className="text-lg font-serif italic text-red-200">R</span>
            </div>
            <span className="text-lg text-left leading-tight font-serif italic text-cream/90 sm:text-xl group-hover:text-cream transition-colors">
              {brand.name}
            </span>
          </Link>

          {/* Commissions status */}
          <div
            className={`hidden lg:flex items-center gap-2 text-[10px] uppercase tracking-widest ${chip.text}`}
          >
            <span aria-hidden="true" className="relative flex w-2 h-2">
              {shouldPing && (
                <span
                  className={`motion-safe:animate-ping absolute inline-flex h-full w-full rounded-full opacity-60 ${chip.dot}`}
                />
              )}
              <span className={`relative inline-flex rounded-full w-2 h-2 ${chip.dot}`} />
            </span>
            <span>{chip.label}</span>
          </div>

          {/* Desktop Nav */}
          <div className="hidden md:flex items-center gap-1">
            {navItems.map((item) => {
              const active = currentPath === item.path;
              return (
                <Link
                  key={item.path}
                  href={item.path}
                  aria-current={active ? "page" : undefined}
                  onMouseEnter={() => prefetchRoute(item.path)}
                  onFocus={() => prefetchRoute(item.path)}
                  className={`nav-link inline-flex min-h-11 min-w-11 items-center justify-center px-3 lg:px-4 py-2 rounded-sm transition-all ${
                    active ? "text-red-400 bg-red-950/30" : "hover:bg-red-950/20"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </div>

          {/* Desktop Social Links */}
          <div className="hidden md:flex items-center gap-1">
            {navSocials.map((social) => {
              const IconComponent = social.icon!;
              return (
                <a
                  key={social.name}
                  href={social.url}
                  target={social.name !== "Email" ? "_blank" : undefined}
                  rel={social.name !== "Email" ? "noopener noreferrer" : undefined}
                  aria-label={social.name}
                  title={social.name}
                  className="inline-flex min-h-11 min-w-11 items-center justify-center text-cream/60 hover:text-red-400 transition-colors duration-300 social-icon"
                >
                  <IconComponent aria-hidden="true" className="w-5 h-5" />
                </a>
              );
            })}
          </div>

          {/* Mobile Menu Toggle */}
          <button
            ref={toggleRef}
            type="button"
            onClick={() => {
              measureNavHeight();
              setMobileOpen((open) => !open);
            }}
            className="md:hidden flex size-11 shrink-0 items-center justify-center rounded hover:bg-red-950/30 transition-colors"
            aria-label="Toggle menu"
            aria-expanded={mobileOpen}
            aria-controls="mobile-menu"
          >
            {mobileOpen ? (
              <X aria-hidden="true" className="w-6 h-6" />
            ) : (
              <Menu aria-hidden="true" className="w-6 h-6" />
            )}
          </button>
        </div>
        <AnnouncementBanner />
        <ScrollProgress />
      </nav>

      {/* Mobile Menu Overlay */}
      <AnimatePresence>
        {mobileOpen && (
          <m.div
            ref={menuRef}
            id="mobile-menu"
            role="dialog"
            aria-modal="true"
            aria-label="Site menu"
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.2 }}
            style={navHeight !== null ? { paddingTop: `${navHeight}px` } : undefined}
            className="fixed inset-0 z-40 overflow-y-auto overscroll-contain bg-black/98 px-4 pt-[calc(4rem+env(safe-area-inset-top))] pb-[calc(1.5rem+env(safe-area-inset-bottom))] sm:px-6 md:hidden"
          >
            <div className="flex flex-col gap-2 max-w-sm mx-auto mt-4">
              {/* Mobile Commissions Status Chip */}
              <div
                className={`mb-2 inline-flex w-fit items-center gap-2 rounded-sm border border-red-900/30 bg-black/60 px-3 py-1.5 text-[11px] uppercase tracking-widest ${chip.text}`}
              >
                <span aria-hidden="true" className="relative flex w-2 h-2">
                  {shouldPing && (
                    <span
                      className={`motion-safe:animate-ping absolute inline-flex h-full w-full rounded-full opacity-60 ${chip.dot}`}
                    />
                  )}
                  <span className={`relative inline-flex rounded-full w-2 h-2 ${chip.dot}`} />
                </span>
                <span>{chip.label}</span>
              </div>

              {navItems.map((item, i) => {
                const active = currentPath === item.path;
                return (
                  <m.div
                    key={item.path}
                    initial={{ opacity: 0, x: -20 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: i * 0.05 }}
                  >
                    <Link
                      href={item.path}
                      aria-current={active ? "page" : undefined}
                      onClick={() => setMobileOpen(false)}
                      onMouseEnter={() => prefetchRoute(item.path)}
                      onFocus={() => prefetchRoute(item.path)}
                      className={`flex min-h-11 w-full items-center text-left text-2xl font-serif italic py-4 px-4 border-b border-red-900/20 transition-colors ${
                        active
                          ? "text-red-400"
                          : "text-cream/80 hover:text-cream hover:bg-red-950/20"
                      }`}
                    >
                      {item.label}
                    </Link>
                  </m.div>
                );
              })}

              {/* Mobile Social Links */}
              <m.div
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: navItems.length * 0.05 }}
                className="mt-8 pt-6 border-t border-red-900/20"
              >
                <p className="text-xs uppercase tracking-widest text-red-400 mb-4">
                  Follow
                </p>
                <div className="flex gap-4">
                  {navSocials.map((social) => {
                    const IconComponent = social.icon!;
                    return (
                      <a
                        key={social.name}
                        href={social.url}
                        target={social.name !== "Email" ? "_blank" : undefined}
                        rel={social.name !== "Email" ? "noopener noreferrer" : undefined}
                        aria-label={social.name}
                        title={social.name}
                        className="inline-flex min-h-11 min-w-11 items-center justify-center p-3 text-cream/60 hover:text-red-400 hover:bg-red-950/30 rounded transition-colors duration-300 social-icon"
                      >
                        <IconComponent aria-hidden="true" className="w-6 h-6" />
                      </a>
                    );
                  })}
                </div>
              </m.div>

              {/* Mobile CTA */}
              <m.div
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: (navItems.length + 1) * 0.05 }}
                className="mt-4"
              >
                <Link
                  href="/"
                  aria-current={currentPath === "/" ? "page" : undefined}
                  onClick={() => setMobileOpen(false)}
                  onMouseEnter={() => prefetchRoute("/")}
                  onFocus={() => prefetchRoute("/")}
                  className="inline-flex min-h-11 w-full items-center justify-center px-4 py-2 text-sm uppercase tracking-widest text-cream/65 hover:text-cream transition-colors"
                >
                  ← Home
                </Link>
              </m.div>
            </div>
          </m.div>
        )}
      </AnimatePresence>
    </>
  );
}
