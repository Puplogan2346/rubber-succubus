import { useLocation } from "wouter";
import { Capacitor } from "@capacitor/core";
import { brand } from "@/config/site";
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

export default function Footer({ hasBookingBar = false }: { hasBookingBar?: boolean }) {
  const [, navigate] = useLocation();

  return (
    <footer className="border-t border-red-900/20 bg-black/50">
      <div className={`max-w-6xl mx-auto px-4 pt-10 sm:px-6 md:pb-12 ${hasBookingBar ? "pb-[calc(5.25rem+env(safe-area-inset-bottom))]" : "pb-[calc(2.5rem+env(safe-area-inset-bottom))]"}`}>
        <div className="grid md:grid-cols-3 gap-8 mb-8">
          {/* Brand */}
          <div>
            <div className="flex items-center gap-3 mb-4">
              <div className="w-8 h-8 bg-gradient-to-br from-red-800 to-red-950 rounded-full flex items-center justify-center border border-red-700/60">
                <span className="text-sm font-serif italic text-red-200">R</span>
              </div>
              <span className="text-lg font-serif italic text-cream/90">{brand.name}</span>
            </div>
            <p className="text-sm text-cream/50 leading-relaxed">
              {brand.tagline}
            </p>
          </div>

          {/* Quick Links */}
          <div>
            <h4 className="text-sm uppercase tracking-widest text-red-400 mb-4 font-sans font-medium">
              Explore
            </h4>
            <div className="grid grid-cols-2 gap-2">
              {footerLinks.map((link) => (
                <button
                  key={link.path}
                  onClick={() => navigate(link.path)}
                  onMouseEnter={() => prefetchRoute(link.path)}
                  onFocus={() => prefetchRoute(link.path)}
                  className="text-left text-sm text-cream/70 hover:text-cream transition-colors py-2"
                >
                  {link.label}
                </button>
              ))}
            </div>
          </div>

          {/* Contact */}
          <div>
            <h4 className="text-sm uppercase tracking-widest text-red-400 mb-4 font-sans font-medium">
              Get in Touch
            </h4>
            <a
              href={`mailto:${brand.email}`}
              className="text-sm text-cream/70 hover:text-cream transition-colors block [overflow-wrap:anywhere] mb-2"
            >
              {brand.email}
            </a>
            <a
              href={brand.twitterUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="text-sm text-cream/70 hover:text-cream transition-colors block [overflow-wrap:anywhere]"
            >
              {brand.handle} on X
            </a>
          </div>
        </div>

        {/* Bottom bar */}
        <div className="border-t border-red-900/20 pt-6 flex flex-wrap flex-col sm:flex-row justify-between items-center gap-4">
          <p className="text-xs text-cream/40">
            &copy; {new Date().getFullYear()} {brand.name}. All rights reserved.
          </p>
          <div className="flex items-center gap-4 text-xs text-cream/60">
            {legalLinks.map((link) => (
              <button
                key={link.path}
                onClick={() => navigate(link.path)}
                className="hover:text-cream/60 transition-colors"
              >
                {link.label}
              </button>
            ))}
          </div>
          <p className="text-xs text-cream/60">
            Adults only (18+).
          </p>
          {/* Owner-only content editor; the link exists only inside the iPhone app. */}
          {Capacitor.isNativePlatform() && (
            <button
              onClick={() => navigate("/admin")}
              className="text-xs text-cream/60 hover:text-cream transition-colors"
            >
              Admin
            </button>
          )}
        </div>
      </div>
    </footer>
  );
}
