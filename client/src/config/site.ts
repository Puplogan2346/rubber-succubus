/**
 * Central site configuration — the single file to edit for content changes.
 *
 * Everything the site displays lives here: brand identity, services and
 * pricing, FAQ, events, gallery placeholders, social links, and third-party
 * integration endpoints. Pages import from this file; they contain layout
 * only.
 *
 * The raw content (all the text, prices, links, toggles) lives in
 * ./site-content.json so it can also be edited from the iPhone app's admin
 * screen; this file re-exports it with types and re-attaches things JSON
 * can't hold (Lucide icon components). Edit either file — the JSON for
 * content, this file for icons/types/helpers.
 *
 * Integration values that still look like placeholders ("YOUR_...") keep the
 * site in fallback mode: forms degrade to mailto: links and the calendar
 * shows a "coming soon" card. Paste real IDs/URLs into site-content.json to
 * go live.
 */

import { Camera, Film, Heart, Mail, Smartphone, Sparkles } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import content from "./site-content.json";
import { isSafeHttpUrl } from "./urlGuards";
import type { BrandContent, CommissionsStatus, HomeContent, SiteContent } from "./contentSchema";

export type { CommissionsStatus, HomeContent };

const rawContent = content as unknown as SiteContent;

/** Repo path of the JSON content file — used by the in-app admin editor. */
export const CONTENT_PATH = "client/src/config/site-content.json";

// ─── BRAND ────────────────────────────────────────────────────────────────────

/** Trims leading/trailing whitespace on brand URLs and email for safe runtime hrefs. */
export function normalizeBrand(rawBrand: BrandContent): BrandContent {
  return {
    ...rawBrand,
    email: rawBrand.email.trim(),
    url: rawBrand.url.trim(),
    twitterUrl: rawBrand.twitterUrl.trim(),
  };
}

export const brand: BrandContent = normalizeBrand(rawContent.brand);

// ─── HOME COPY (OPTIONAL OVERRIDES) ───────────────────────────────────────────

export const home: HomeContent | undefined = rawContent.home;

// ─── COMMISSIONS STATUS ───────────────────────────────────────────────────────
// Shown as a live-status chip in the navigation and adapts the Services CTAs.
// "open" → green dot + "Commissions open"; "waitlist" → amber; "closed" → red.

const VALID_COMMISSION_STATUSES: Readonly<Record<CommissionsStatus, true>> = {
  open: true,
  waitlist: true,
  closed: true,
};

/** Safely normalizes commissions status (falling back to "open") and preserves optional note. */
export function normalizeCommissions(
  raw: { status?: unknown; note?: unknown } | undefined
): { status: CommissionsStatus; note?: string } {
  const status: CommissionsStatus =
    typeof raw?.status === "string" &&
    Object.prototype.hasOwnProperty.call(VALID_COMMISSION_STATUSES, raw.status)
      ? (raw.status as CommissionsStatus)
      : "open";
  const note =
    typeof raw?.note === "string" && raw.note.trim().length > 0
      ? raw.note.trim()
      : undefined;
  return note !== undefined ? { status, note } : { status };
}

export const commissions: { status: CommissionsStatus; note?: string } =
  normalizeCommissions(rawContent.commissions);

// ─── EDITORIAL TICKER ─────────────────────────────────────────────────────────
// Words for the slow-scrolling marquee strip on the Home page.

export const tickerWords: string[] = rawContent.tickerWords;

// ─── SERVICES ─────────────────────────────────────────────────────────────────

export interface Service {
  id: string;
  /** Card title on the Services page */
  title: string;
  /** Optional eyebrow distinguishing fan-facing vs. creator-to-creator offers */
  audience?: string;
  /** Summary title on the Checkout page */
  checkoutTitle: string;
  /** Longer copy for the Services page card */
  description: string;
  /** Short copy for the Checkout summary */
  checkoutDescription: string;
  /** Price shown on the Services page */
  price: string;
  /** Price shown on the Checkout summary */
  checkoutPrice: string;
  icon: LucideIcon;
  emoji: string;
  includes: string[];
}

/** Icons are React components, so they stay here rather than in the JSON. */
const SERVICE_ICONS: Record<string, LucideIcon> = {
  photography: Camera,
  videography: Film,
  "social-content": Smartphone,
  "custom-order": Sparkles,
};

/** iOS 14-safe own-property lookup so prototype keys like "toString" never match. */
export function getServiceIcon(id: string): LucideIcon {
  return Object.prototype.hasOwnProperty.call(SERVICE_ICONS, id)
    ? SERVICE_ICONS[id]
    : Sparkles;
}

export const services: Service[] = rawContent.services.map((s) => ({
  ...s,
  icon: getServiceIcon(s.id),
}));

/** Pure service lookup helper: exact id -> "custom-order" -> first entry. */
export function findService<T extends { id: string }>(
  list: readonly T[],
  id: string | undefined
): T | undefined {
  return (
    list.find((s) => s.id === id) ??
    list.find((s) => s.id === "custom-order") ??
    list[0]
  );
}

/** Look up a service by id, falling back to custom-order, then the first configured service. */
export function getService(id: string | undefined): Service {
  const found = findService(services, id);
  if (!found) {
    throw new Error("site-content.json must define at least one service.");
  }
  return found;
}

// ─── FAQ ──────────────────────────────────────────────────────────────────────

export interface FaqItem {
  id: string;
  question: string;
  answer: string;
}

export const faqItems: FaqItem[] = rawContent.faqItems;

// ─── EVENTS ───────────────────────────────────────────────────────────────────

export interface EventItem {
  title: string;
  date: string;
  time: string;
  location: string;
  description: string;
  link: string;
  live: boolean;
}

export const upcomingEvents: EventItem[] = rawContent.upcomingEvents;

// ─── GALLERY ──────────────────────────────────────────────────────────────────
// To show real work: drop an image into client/public/gallery/ and set `src`
// on an entry (e.g. src: "/gallery/my-shot.webp") plus a short `alt`
// description. Entries without `src` stay hidden. For video
// items, `src` is a poster/thumbnail image and `href` links out to wherever
// the clip is hosted.

export interface GalleryItem {
  id: number;
  type: "photo" | "video";
  /** Tailwind aspect-ratio class controlling the masonry tile shape */
  aspect: string;
  /** Image path under client/public, e.g. "/gallery/shot-01.webp" */
  src?: string;
  /** Short description of the image for screen readers */
  alt?: string;
  /** Optional caption shown in the hover overlay */
  caption?: string;
  /** Video items only: external link to watch the clip */
  href?: string;
}

export const galleryItems: GalleryItem[] = rawContent.galleryItems.map((g) => ({
  ...g,
  type: g.type as GalleryItem["type"],
}));

// ─── SOCIAL LINKS ─────────────────────────────────────────────────────────────

export interface SocialLink {
  name: string;
  handle: string;
  url: string;
  /** Emoji shown on the Connect page grid */
  emoji: string;
  /** False hides the entry from the public site */
  live: boolean;
  /** Lucide icon for entries surfaced in the nav/footer icon row */
  icon?: LucideIcon;
  /** True surfaces the entry in the navigation bar icon row */
  primary?: boolean;
  /**
   * Funnel position — lower shows higher on the Connect grid. Creator-funnel
   * research: paid platform first, alt/free platforms in the middle, tip
   * jar/wishlist last (nice-to-have revenue, not the core funnel).
   */
  priority?: number;
}

/** Icons for the nav/footer icon row, keyed by social name. */
const SOCIAL_ICONS: Record<string, LucideIcon> = {
  "Twitter / X": Heart,
};

/** iOS 14-safe own-property lookup so prototype keys like "constructor" never match. */
export function getSocialIcon(name: string): LucideIcon | undefined {
  return Object.prototype.hasOwnProperty.call(SOCIAL_ICONS, name)
    ? SOCIAL_ICONS[name]
    : undefined;
}

export const socialLinks: SocialLink[] = rawContent.socialLinks.map((s) => ({
  ...s,
  icon: getSocialIcon(s.name),
}));

/**
 * Filters published social links to live entries with valid http(s) URLs,
 * normalizing whitespace and sorting ascending by funnel priority.
 */
export function getOrderedSocialLinks(list: readonly SocialLink[]): SocialLink[] {
  return list
    .filter((s) => s.live && isSafeHttpUrl(s.url))
    .map((s) => ({ ...s, url: s.url.trim() }))
    .sort((a, b) => (a.priority ?? 99) - (b.priority ?? 99));
}

/**
 * Builds the navigation and mobile-menu icon row from live primary social links
 * with safe http(s) URLs, followed by the synthetic Email mailto entry.
 */
export function getPrimarySocials(list: readonly SocialLink[], email: string): SocialLink[] {
  const trimmedEmail = email.trim();
  return [
    ...list
      .filter((s) => s.live && s.primary && isSafeHttpUrl(s.url))
      .map((s) => ({ ...s, url: s.url.trim() })),
    {
      name: "Email",
      handle: trimmedEmail,
      url: `mailto:${trimmedEmail}`,
      emoji: "✉️",
      live: true,
      icon: Mail,
    },
  ];
}

/**
 * The Connect grid shows published links in priority order.
 */
export const orderedSocialLinks: SocialLink[] = getOrderedSocialLinks(socialLinks);

/** Links shown as icons in the navigation bar and mobile menu. */
export const primarySocials: SocialLink[] = getPrimarySocials(socialLinks, brand.email);

// ─── ANNOUNCEMENT BANNER ──────────────────────────────────────────────────────
// Set `message` to show a slim banner under the navigation on every page —
// e.g. a content drop, live session, or event. Leave it "" to hide the banner.
// Add `targetDate` (ISO string, e.g. "2026-08-01T20:00:00Z") for a live
// countdown next to the message; it disappears once the date passes.

export interface Announcement {
  message: string;
  targetDate?: string;
  linkText?: string;
  /** Internal route ("/connect") or external URL */
  linkHref?: string;
}

export const announcement: Announcement = rawContent.announcement;

// ─── TESTIMONIALS ─────────────────────────────────────────────────────────────
// Anonymous fan/client reviews shown on the Home page. The section stays
// hidden until at least one entry exists.
// Example: { quote: "Worth every penny — the attention to detail is unreal.", attribution: "Custom order client" }

export interface Testimonial {
  quote: string;
  attribution: string;
}

export const testimonials: Testimonial[] = rawContent.testimonials;

// ─── THE VAULT (exclusive content teaser) ─────────────────────────────────────
// Set `url` to your paid-content page (OnlyFans etc.) to show a teaser section
// of blurred locked tiles on the Home page. Leave "" to hide it entirely.

export const vault: { url: string; label: string } = rawContent.vault;

// ─── WELCOME GIFT (email-capture funnel) ──────────────────────────────────────
// The most-cited creator conversion tactic: a free teaser unlocked by joining
// the mailing list. Set `url` to wherever the gift lives (unlisted Drive/
// Dropbox folder, hidden gallery page, Mega link...) to show the signup
// section on Home and the unlock in the Connect newsletter. "" hides it all.

export const welcomeGift: { url: string; label: string; blurb: string } = rawContent.welcomeGift;

// ─── THEMED DAYS ──────────────────────────────────────────────────────────────
// Weekly content themes shown as chips on the Events page, e.g.
// { day: "Friday", theme: "Rubber Friday" }. Empty array hides the strip.

export interface ThemedDay {
  day: string;
  theme: string;
}

export const themedDays: ThemedDay[] = rawContent.themedDays;

// ─── INTEGRATIONS ─────────────────────────────────────────────────────────────
// Replace the "YOUR_..." placeholders in site-content.json with real values to
// activate each integration. Until then the site falls back to mailto: links /
// placeholder cards. Setup instructions live in the README.
//
// ADULT-CONTENT COMPLIANCE WARNING:
// - Stripe (and PayPal) prohibit adult / sexually explicit content under their
//   Restricted Businesses policies and can freeze funds or terminate accounts.
//   The `stripePaymentLinks` JSON key is preserved for backwards compatibility
//   and accepts any hosted checkout URL from an adult-friendly processor or
//   creator platform (e.g., CCBill, Epoch, Segpay, Paxum, OnlyFans/JustFor.Fans
//   custom tips, or manual invoicing).
// - Mailchimp's Acceptable Use Policy restricts sexually explicit content;
//   use an adult-tolerant email provider (e.g., self-hosted Listmonk or
//   Buttondown with SFW teasers) and keep email copy SFW.

export const integrations: {
  /** formspree.io form ID, e.g. "xabcdefg" */
  formspreeFormId: string;
  /**
   * Embedded newsletter form action URL.
   * WARNING: Mailchimp's AUP restricts adult content — prefer an adult-tolerant
   * provider and add its origin to connect-src/form-action in netlify.toml.
   */
  mailchimpActionUrl: string;
  /**
   * Hosted payment/checkout URLs, one per service id (key kept as
   * `stripePaymentLinks` for backwards compatibility).
   * WARNING: Stripe prohibits adult content — use an adult-friendly processor
   * or creator platform link instead.
   */
  stripePaymentLinks: Record<string, string>;
  /** Google Calendar embed src URL (Settings → Integrate calendar) */
  googleCalendarEmbedSrc: string;
  /**
   * Google Analytics 4 measurement ID (e.g. "G-XXXXXXXXXX"). Once set, the
   * site tracks page views so you can see which platform sends visitors —
   * tag your bio links with ?utm_source=twitter / telegram / linktree etc.
   */
  gaMeasurementId: string;
  /**
   * Optional cookieless Plausible Analytics domain (e.g. "rubbersuccubus.com").
   * Privacy-first alternative to GA4 that avoids cookies and ad-blocker loss.
   */
  plausibleDomain?: string;
} = rawContent.integrations;

/** True once a placeholder value has been replaced with a real one. */
export function isConfigured(value: string | undefined): boolean {
  const trimmed = value?.trim();
  return !!trimmed && !trimmed.startsWith("YOUR_");
}
