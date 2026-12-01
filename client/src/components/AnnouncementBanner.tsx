import { useEffect, useState } from "react";
import { Link } from "wouter";
import { X, ArrowRight } from "lucide-react";
import { announcement } from "@/config/site";

const DISMISS_KEY = "rs-announcement-dismissed";
let dismissedMessageInMemory: string | null = null;

export type AnnouncementHref =
  | { kind: "internal"; href: string }
  | { kind: "external"; href: string };

/**
 * Format time remaining until `target`. Returns null if `target` is invalid
 * (NaN / non-finite) or already in the past.
 */
export function remainingParts(target: Date, now: number = Date.now()): string | null {
  const ms = target.getTime() - now;
  if (!Number.isFinite(ms) || ms <= 0) return null;
  const days = Math.floor(ms / 86_400_000);
  const hours = Math.floor((ms % 86_400_000) / 3_600_000);
  const minutes = Math.floor((ms % 3_600_000) / 60_000);
  const seconds = Math.floor((ms % 60_000) / 1000);
  if (days > 0) return `${days}d ${hours}h ${minutes}m`;
  return `${hours}h ${minutes}m ${seconds}s`;
}

/**
 * Validate an announcement href:
 * - Internal route: starts with a single "/" (rejects protocol-relative "//",
 *   backslash bypasses "/\\", whitespace, and ASCII control characters).
 * - External URL: strictly parses as "http:" or "https:".
 * Rejects javascript:, data:, vbscript:, mailto:, bare relative strings, etc.
 */
const CONTROL_CHARS = /[\u0000-\u001F\u007F]/;

export function parseSafeAnnouncementHref(
  raw: string | undefined
): AnnouncementHref | null {
  if (!raw || CONTROL_CHARS.test(raw)) return null;
  const trimmed = raw.trim();
  if (!trimmed) return null;

  if (trimmed.startsWith("/")) {
    if (trimmed.startsWith("//") || trimmed.startsWith("/\\") || /\s/.test(trimmed)) {
      return null;
    }
    return { kind: "internal", href: trimmed };
  }

  if (!/^https?:\/\//i.test(trimmed)) return null;

  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol === "http:" || parsed.protocol === "https:") {
      return { kind: "external", href: parsed.href };
    }
    return null;
  } catch {
    return null;
  }
}

/**
 * Normalize an announcement CTA link label. Returns null when empty or
 * whitespace-only so the banner never renders an unlabelled arrow-only link.
 */
export function parseAnnouncementLinkText(raw: string | undefined): string | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  return trimmed.length > 0 ? trimmed : null;
}

/**
 * Slim site-wide banner for drops, live sessions, or events, rendered below
 * the nav bar. Hidden unless `announcement.message` is set in site-content.json;
 * shows a live countdown while `announcement.targetDate` is valid and in the
 * future. Dismissal persists for the browser session, keyed by message text so
 * publishing a new announcement re-shows the banner.
 */
export default function AnnouncementBanner() {
  const message = announcement.message.trim();

  const [dismissed, setDismissed] = useState(() => {
    if (!message) return false;
    if (dismissedMessageInMemory === message) return true;
    try {
      return sessionStorage.getItem(DISMISS_KEY) === message;
    } catch {
      return false;
    }
  });

  const targetMs = announcement.targetDate ? Date.parse(announcement.targetDate) : NaN;
  const hasValidTarget = Number.isFinite(targetMs);
  const [countdown, setCountdown] = useState<string | null>(() =>
    hasValidTarget ? remainingParts(new Date(targetMs)) : null
  );

  useEffect(() => {
    if (!hasValidTarget || !message || dismissed) {
      setCountdown(null);
      return;
    }
    const target = new Date(targetMs);
    const initial = remainingParts(target);
    setCountdown(initial);
    if (initial === null) return;

    const timer = setInterval(() => {
      const parts = remainingParts(target);
      setCountdown(parts);
      // Countdown expired — nothing left to tick.
      if (parts === null) clearInterval(timer);
    }, 1000);
    return () => clearInterval(timer);
  }, [hasValidTarget, targetMs, message, dismissed]);

  if (!message || dismissed) return null;

  const handleDismiss = () => {
    dismissedMessageInMemory = message;
    try {
      sessionStorage.setItem(DISMISS_KEY, message);
    } catch {
      // Private mode: in-memory fallback keeps the banner hidden across SPA navigations.
    }
    setDismissed(true);
  };

  const safeLink = parseSafeAnnouncementHref(announcement.linkHref);
  const linkText = parseAnnouncementLinkText(announcement.linkText);
  const linkClass =
    "inline-flex min-h-11 min-w-11 items-center justify-center gap-1 text-red-300 hover:text-red-200 underline underline-offset-2 transition-colors";

  return (
    <div className="bg-red-950/80 backdrop-blur-sm border-b border-red-900/40 text-cream">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-0.5 flex flex-wrap items-center justify-center gap-x-3 gap-y-0.5 text-[11px] uppercase tracking-wider text-center">
        <span className="text-cream/90 py-1.5">{message}</span>
        {countdown && (
          <span className="text-red-300 font-semibold tabular-nums py-1.5">
            {countdown}
          </span>
        )}
        {safeLink && linkText && (
          safeLink.kind === "internal" ? (
            <Link href={safeLink.href} className={linkClass}>
              {linkText}
              <ArrowRight aria-hidden="true" className="w-3 h-3 shrink-0" />
            </Link>
          ) : (
            <a
              href={safeLink.href}
              target="_blank"
              rel="noopener noreferrer"
              className={linkClass}
            >
              {linkText}
              <ArrowRight aria-hidden="true" className="w-3 h-3 shrink-0" />
            </a>
          )
        )}
        <button
          type="button"
          onClick={handleDismiss}
          aria-label="Dismiss announcement"
          className="inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center text-cream/70 hover:text-cream transition-colors"
        >
          <X aria-hidden="true" className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
}
