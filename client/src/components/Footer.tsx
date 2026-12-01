import { Link } from "wouter";
import { Capacitor } from "@capacitor/core";
import { brand } from "@/config/site";
import { isSafeHttpUrl } from "@/config/contentSchema";
import { prefetchRoute } from "@/lib/routes";

const footerLinks = [
  { label: "Services", path: "/services" },
  { label: "Gallery", path: "/gallery" },
  { label: "FAQ", path: "/faq" },
  { label: "Events", path: "/events" },
  { label: "Connect", path: "/connect" },
];

const legalLinks = [
  { label: "Privacy", path: "/privacy" },
  { label: "Terms", path: "/terms" },
  { label: "2257", path: "/2257" },
];

const safeTwitterUrl = isSafeHttpUrl(brand.twitterUrl) ? brand.twitterUrl.trim() : null;

export default function Footer({ hasBookingBar = false }: { hasBookingBar?: boolean }) {
  return (
    <footer className="mt-auto relative z-[1] border-t border-red-900/20 bg-black/50">
      <div className={`max-w-6xl mx-auto px-4 pt-10 sm:px-6 md:pb-12 ${hasBookingBar ? "pb-[calc(5.25rem+env(safe-area-inset-bottom))]" : "pb-[calc(2.5rem+env(safe-area-inset-bottom))]"}`}>
        <div className="grid md:grid-cols-3 gap-8 mb-8">
          {/* Brand */}
          <div>
            <div className="flex items-center gap-3 mb-4">
              <div
                aria-hidden="true"
                className="w-8 h-8 bg-gradient-to-br from-red-800 to-red-950 rounded-full flex items-center justify-center border border-red-700/60"
              >
                <span className="text-sm font-serif italic text-red-200">R</span>
              </div>
              <span className="text-lg font-serif italic text-cream/90">{brand.name}</span>
            </div>
            <p className="text-sm text-cream/60 leading-relaxed">
              {brand.tagline}
            </p>
          </div>

          {/* Quick Links */}
          <div>
            <h2 className="text-sm uppercase tracking-widest text-red-400 mb-4 font-sans font-medium">
              Explore
            </h2>
            <div className="grid grid-cols-2 gap-x-2 gap-y-0.5">
              {footerLinks.map((link) => (
                <Link
                  key={link.path}
                  href={link.path}
                  onMouseEnter={() => prefetchRoute(link.path)}
                  onFocus={() => prefetchRoute(link.path)}
                  className="inline-flex min-h-11 items-center text-left text-sm text-cream/70 hover:text-cream transition-colors py-2"
                >
                  {link.label}
                </Link>
              ))}
            </div>
          </div>

          {/* Contact */}
          <div>
            <h2 className="text-sm uppercase tracking-widest text-red-400 mb-4 font-sans font-medium">
              Get in Touch
            </h2>
            <div className="flex flex-col items-start">
              <a
                href={`mailto:${brand.email}`}
                className="flex min-h-11 max-w-full items-center py-2 text-sm text-cream/70 hover:text-cream transition-colors [overflow-wrap:anywhere]"
              >
                {brand.email}
              </a>
              {safeTwitterUrl && (
                <a
                  href={safeTwitterUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex min-h-11 max-w-full items-center py-2 text-sm text-cream/70 hover:text-cream transition-colors [overflow-wrap:anywhere]"
                >
                  {brand.handle} on X
                </a>
              )}
            </div>
          </div>
        </div>

        {/* Bottom bar */}
        <div className="border-t border-red-900/20 pt-6 flex flex-wrap flex-col sm:flex-row justify-between items-center gap-4">
          <p className="text-xs text-cream/60">
            &copy; {new Date().getFullYear()} {brand.name}. All rights reserved.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-1 text-xs text-cream/65">
            {legalLinks.map((link) => (
              <Link
                key={link.path}
                href={link.path}
                onMouseEnter={() => prefetchRoute(link.path)}
                onFocus={() => prefetchRoute(link.path)}
                className="inline-flex min-h-11 min-w-11 items-center justify-center px-2.5 py-2 hover:text-cream transition-colors"
              >
                {link.label}
              </Link>
            ))}
          </div>
          <p className="text-xs text-cream/60">
            Adults only (18+).
          </p>
          {/* Owner-only content editor; the link exists only inside the iPhone app. */}
          {Capacitor.isNativePlatform() && (
            <Link
              href="/admin"
              className="inline-flex min-h-11 min-w-11 items-center justify-center px-2.5 py-2 text-xs text-cream/65 hover:text-cream transition-colors"
            >
              Admin
            </Link>
          )}
        </div>
      </div>
    </footer>
  );
}
