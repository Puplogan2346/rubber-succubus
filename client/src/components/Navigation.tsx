import { useEffect, useRef, useState } from "react";
import { useLocation } from "wouter";
import { Menu, X } from "lucide-react";
import { m, AnimatePresence } from "framer-motion";
import { brand, commissions, primarySocials } from "@/config/site";
import { prefetchRoute } from "@/lib/routes";
import AnnouncementBanner from "./AnnouncementBanner";
import ScrollProgress from "./ScrollProgress";

const navSocials = primarySocials.filter((social) => social.icon);

const COMMISSION_CHIP = {
  open: { label: "Commissions open", dot: "bg-emerald-400", text: "text-emerald-300/80" },
  waitlist: { label: "Waitlist only", dot: "bg-amber-400", text: "text-amber-300/80" },
  closed: { label: "Commissions closed", dot: "bg-red-500", text: "text-red-400/80" },
} as const;

const navItems = [
  { label: "Services", path: "/services" },
  { label: "Gallery", path: "/gallery" },
  { label: "FAQ", path: "/faq" },
  { label: "Events", path: "/events" },
  { label: "Connect", path: "/connect" },
];

export default function Navigation() {
  const [location, navigate] = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  const handleNavigation = (path: string) => {
    navigate(path);
  };

  // While the mobile menu is open: close on Escape or desktop resize, lock body scroll, and
  // move focus into the menu; focus returns to the toggle on close.
  useEffect(() => {
    if (!mobileOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMobileOpen(false);
    };
    const desktop = window.matchMedia("(min-width: 48rem)");
    const handleViewportChange = (event: MediaQueryListEvent) => {
      if (event.matches) setMobileOpen(false);
    };
    document.addEventListener("keydown", handleKeyDown);
    desktop.addEventListener("change", handleViewportChange);

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    menuRef.current?.querySelector<HTMLElement>("button, a")?.focus();

    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      desktop.removeEventListener("change", handleViewportChange);
      document.body.style.overflow = previousOverflow;
      toggleRef.current?.focus();
    };
  }, [mobileOpen]);

  return (
    <>
      <nav className="sticky top-0 z-50 bg-black/90 backdrop-blur-md border-b border-red-900/20 pt-[env(safe-area-inset-top)]">
        <div className="max-w-6xl mx-auto flex min-h-16 items-center justify-between gap-3 px-4 py-2 sm:px-6">
          {/* Logo */}
          <button
            onClick={() => handleNavigation("/")}
            onMouseEnter={() => prefetchRoute("/")}
            onFocus={() => prefetchRoute("/")}
            className="group flex min-h-11 min-w-0 items-center gap-2.5"
          >
            <div className="w-9 h-9 shrink-0 bg-gradient-to-br from-red-800 to-red-950 rounded-full flex items-center justify-center border border-red-700/60 group-hover:border-red-500 transition-colors">
              <span className="text-lg font-serif italic text-red-200">R</span>
            </div>
            <span className="text-lg text-left leading-tight font-serif italic text-cream/90 sm:text-xl group-hover:text-cream transition-colors">
              {brand.name}
            </span>
          </button>

          {/* Commissions status */}
          <div
            className={`hidden lg:flex items-center gap-2 text-[10px] uppercase tracking-widest ${COMMISSION_CHIP[commissions.status].text}`}
          >
            <span className="relative flex w-2 h-2">
              <span
                className={`animate-ping absolute inline-flex h-full w-full rounded-full opacity-60 ${COMMISSION_CHIP[commissions.status].dot}`}
              />
              <span
                className={`relative inline-flex rounded-full w-2 h-2 ${COMMISSION_CHIP[commissions.status].dot}`}
              />
            </span>
            {COMMISSION_CHIP[commissions.status].label}
          </div>

          {/* Desktop Nav */}
          <div className="hidden md:flex items-center gap-1">
            {navItems.map((item) => (
              <button
                key={item.path}
                onClick={() => handleNavigation(item.path)}
                onMouseEnter={() => prefetchRoute(item.path)}
                onFocus={() => prefetchRoute(item.path)}
                className={`nav-link px-4 py-2 rounded-sm transition-all ${
                  location === item.path
                    ? "text-red-400 bg-red-950/30"
                    : "hover:bg-red-950/20"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          {/* Desktop Social Links */}
          <div className="hidden md:flex items-center gap-3">
            {navSocials.map((social) => {
              const IconComponent = social.icon!;
              return (
                <a
                  key={social.name}
                  href={social.url}
                  target={social.name !== "Email" ? "_blank" : undefined}
                  rel={social.name !== "Email" ? "noopener noreferrer" : undefined}
                  title={social.name}
                  className="p-2 text-cream/60 hover:text-red-400 transition-colors duration-300 social-icon"
                >
                  <IconComponent className="w-5 h-5" />
                </a>
              );
            })}
          </div>

          {/* Mobile Menu Toggle */}
          <button
            ref={toggleRef}
            onClick={() => setMobileOpen(!mobileOpen)}
            className="md:hidden flex size-11 shrink-0 items-center justify-center rounded hover:bg-red-950/30 transition-colors"
            aria-label="Toggle menu"
            aria-expanded={mobileOpen}
            aria-controls="mobile-menu"
          >
            {mobileOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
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
            className="fixed inset-0 z-40 overflow-y-auto overscroll-contain bg-black/98 px-4 pt-[calc(4rem+env(safe-area-inset-top))] pb-[calc(1.5rem+env(safe-area-inset-bottom))] sm:px-6 md:hidden"
          >
            <div className="flex flex-col gap-2 max-w-sm mx-auto mt-4">
              {navItems.map((item, i) => (
                <m.button
                  key={item.path}
                  initial={{ opacity: 0, x: -20 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.05 }}
                  onClick={() => {
                    handleNavigation(item.path);
                    setMobileOpen(false);
                  }}
                  onFocus={() => prefetchRoute(item.path)}
                  className={`text-left text-2xl font-serif italic py-4 px-4 border-b border-red-900/20 transition-colors ${
                    location === item.path
                      ? "text-red-400"
                      : "text-cream/80 hover:text-cream hover:bg-red-950/20"
                  }`}
                >
                  {item.label}
                </m.button>
              ))}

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
                        title={social.name}
                        className="p-3 text-cream/60 hover:text-red-400 hover:bg-red-950/30 rounded transition-colors duration-300 social-icon"
                      >
                        <IconComponent className="w-6 h-6" />
                      </a>
                    );
                  })}
                </div>
              </m.div>

              {/* Mobile CTA */}
              <m.button
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: (navItems.length + 1) * 0.05 }}
                onClick={() => {
                  handleNavigation("/");
                  setMobileOpen(false);
                }}
                className="mt-6 text-sm uppercase tracking-widest text-cream/40 hover:text-cream/60 transition-colors"
              >
                ← Home
              </m.button>
            </div>
          </m.div>
        )}
      </AnimatePresence>
    </>
  );
}
