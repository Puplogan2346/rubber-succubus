/**
 * Canonical schema, safety validators, and ID helpers for site-content.json.
 * Shared by config/site.ts, lib/githubContent.ts, pages/Admin.tsx, and unit tests.
 */

import { isValidEmail } from "@/lib/validation";

export const COMMISSIONS_STATUSES = ["open", "waitlist", "closed"] as const;
export type CommissionsStatus = (typeof COMMISSIONS_STATUSES)[number];

export interface BrandContent {
  name: string;
  handle: string;
  email: string;
  location: string;
  url: string;
  tagline: string;
  description: string;
  twitterUrl: string;
  responseTime: string;
}

export interface CommissionsContent {
  status: CommissionsStatus;
  note?: string;
}

export interface HomeContent {
  heroSubtitle?: string;
  heroTagline?: string;
  aboutHeading?: string;
  aboutBody?: string[];
}

export interface ServiceContent {
  id: string;
  title: string;
  audience?: string;
  checkoutTitle: string;
  description: string;
  checkoutDescription: string;
  price: string;
  checkoutPrice: string;
  emoji: string;
  includes: string[];
}

export interface FaqItemContent {
  id: string;
  question: string;
  answer: string;
}

export interface EventItemContent {
  title: string;
  date: string;
  time: string;
  location: string;
  description: string;
  link: string;
  live: boolean;
}

export interface GalleryItemContent {
  id: number;
  type: "photo" | "video";
  aspect: string;
  src?: string;
  alt?: string;
  caption?: string;
  href?: string;
}

export interface SocialLinkContent {
  name: string;
  handle: string;
  url: string;
  emoji: string;
  live: boolean;
  primary?: boolean;
  priority?: number;
}

export interface AnnouncementContent {
  message: string;
  targetDate?: string;
  linkText?: string;
  linkHref?: string;
}

export interface TestimonialContent {
  quote: string;
  attribution: string;
}

export interface VaultContent {
  url: string;
  label: string;
}

export interface WelcomeGiftContent {
  url: string;
  label: string;
  blurb: string;
}

export interface ThemedDayContent {
  day: string;
  theme: string;
}

export interface IntegrationsContent {
  formspreeFormId: string;
  mailchimpActionUrl: string;
  stripePaymentLinks: Record<string, string>;
  googleCalendarEmbedSrc: string;
  gaMeasurementId: string;
  plausibleDomain?: string;
}

export interface SiteContent {
  brand: BrandContent;
  commissions: CommissionsContent;
  home?: HomeContent;
  tickerWords: string[];
  services: ServiceContent[];
  faqItems: FaqItemContent[];
  upcomingEvents: EventItemContent[];
  galleryItems: GalleryItemContent[];
  socialLinks: SocialLinkContent[];
  announcement: AnnouncementContent;
  testimonials: TestimonialContent[];
  vault: VaultContent;
  welcomeGift: WelcomeGiftContent;
  themedDays: ThemedDayContent[];
  integrations: IntegrationsContent;
}

export type ValidationResult =
  | { ok: true; data: SiteContent }
  | { ok: false; errors: string[] };

const CONTROL_CHARS = /[\u0000-\u001f\u007f]/;
const FORMSPREE_ID_RE = /^[A-Za-z0-9_-]+$/;
const GA_MEASUREMENT_ID_RE = /^(?:G|GT|AW|DC)-[A-Z0-9]+$/i;
const PLAUSIBLE_DOMAIN_RE = /^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$/i;
const SERVICE_ID_RE = /^[A-Za-z0-9_-]+$/;

const ISO_DATE_RE =
  /^\d{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])(?:T(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d{1,3})?)?(?:Z|[+-](?:[01]\d|2[0-3]):?[0-5]\d)?)?$/;

const VALID_COMMISSIONS_STATUSES = new Set<string>(COMMISSIONS_STATUSES);

const REQUIRED_SECTIONS = [
  "brand",
  "commissions",
  "tickerWords",
  "services",
  "faqItems",
  "upcomingEvents",
  "galleryItems",
  "socialLinks",
  "announcement",
  "testimonials",
  "vault",
  "welcomeGift",
  "themedDays",
  "integrations",
] as const;

function isPlainObject(value: unknown): value is Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return false;
  }
  const proto = Object.getPrototypeOf(value);
  return proto === Object.prototype || proto === null;
}

function isPlaceholder(value: string): boolean {
  return value.trim().startsWith("YOUR_");
}

/**
 * Returns true only for valid absolute http: or https: URLs free of ASCII
 * control characters. Blocks javascript:, data:, vbscript:, file:, //, etc.
 */
export function isSafeHttpUrl(value: string): boolean {
  if (CONTROL_CHARS.test(value)) return false;
  const trimmed = value.trim();
  if (!trimmed || !/^https?:\/\//i.test(trimmed)) return false;
  try {
    const parsed = new URL(trimmed);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

/**
 * Returns true for either a safe http:/https: URL or a safe single-slash
 * internal route path (rejecting //, /\, whitespace, and control chars).
 */
export function isSafeHref(value: string): boolean {
  if (CONTROL_CHARS.test(value)) return false;
  const trimmed = value.trim();
  if (!trimmed) return false;
  if (trimmed.startsWith("/")) {
    return !trimmed.startsWith("//") && !trimmed.startsWith("/\\") && !/\s/.test(trimmed);
  }
  return isSafeHttpUrl(trimmed);
}

/**
 * Returns true only for a configured Formspree form ID (e.g. "xabcdefg"):
 * rejects control chars, empty values, "YOUR_" placeholders, full URLs,
 * path separators, whitespace, and query/fragment characters.
 */
export function isValidFormspreeFormId(value: string | undefined): boolean {
  if (typeof value !== "string" || CONTROL_CHARS.test(value)) return false;
  const trimmed = value.trim();
  if (!trimmed || isPlaceholder(trimmed)) return false;
  return FORMSPREE_ID_RE.test(trimmed);
}

/**
 * Returns true only for a configured Google Analytics / Google Tag ID
 * (e.g. "G-XXXXXXXXXX", "GT-...", "AW-...", "DC-..."): rejects control
 * chars, empty values, "YOUR_" placeholders, and arbitrary strings.
 */
export function isValidGaMeasurementId(value: string | undefined): boolean {
  if (typeof value !== "string" || CONTROL_CHARS.test(value)) return false;
  const trimmed = value.trim();
  if (!trimmed || isPlaceholder(trimmed)) return false;
  return GA_MEASUREMENT_ID_RE.test(trimmed);
}

/**
 * Returns true only for a configured Plausible Analytics domain hostname
 * (e.g. "rubbersuccubus.com"): rejects control chars, empty values, "YOUR_"
 * placeholders, URL schemes, paths, whitespace, and invalid hostnames.
 */
export function isValidPlausibleDomain(value: string | undefined): boolean {
  if (typeof value !== "string" || CONTROL_CHARS.test(value)) return false;
  const trimmed = value.trim();
  if (!trimmed || isPlaceholder(trimmed) || trimmed.length > 253) return false;
  return PLAUSIBLE_DOMAIN_RE.test(trimmed);
}

/**
 * Validates strict ISO-8601 date or date-time strings and rejects calendar
 * rollovers (e.g. 2026-02-30) and non-ISO strings that V8 Date.parse accepts.
 */
export function isValidIsoDate(value: string): boolean {
  if (CONTROL_CHARS.test(value)) return false;
  const trimmed = value.trim();
  if (!ISO_DATE_RE.test(trimmed)) return false;
  const [datePart] = trimmed.split("T");
  const [y, m, d] = datePart.split("-").map(Number);
  const check = new Date(Date.UTC(y, m - 1, d));
  if (
    check.getUTCFullYear() !== y ||
    check.getUTCMonth() !== m - 1 ||
    check.getUTCDate() !== d
  ) {
    return false;
  }
  return Number.isFinite(Date.parse(trimmed));
}

/**
 * Generates an iOS 14-compatible unique FAQ id guaranteed not to collide with
 * any existing id (even across delete/add sequences or same-millisecond calls).
 */
export function generateUniqueFaqId(existingIds: Iterable<string>): string {
  const used = new Set(existingIds);
  const base = `faq-${Date.now().toString(36)}`;
  if (!used.has(base)) return base;
  let suffix = 1;
  while (used.has(`${base}-${suffix}`)) {
    suffix += 1;
  }
  return `${base}-${suffix}`;
}

function checkString(
  obj: Record<string, unknown>,
  field: string,
  path: string,
  errors: string[],
  options: { nonEmpty?: boolean } = {}
): string | null {
  const val = obj[field];
  if (typeof val !== "string") {
    errors.push(`${path}.${field} must be a string.`);
    return null;
  }
  if (options.nonEmpty && val.trim().length === 0) {
    errors.push(`${path}.${field} cannot be empty.`);
  }
  return val;
}

function checkOptionalString(
  obj: Record<string, unknown>,
  field: string,
  path: string,
  errors: string[]
): string | undefined {
  const val = obj[field];
  if (val === undefined) return undefined;
  if (typeof val !== "string") {
    errors.push(`${path}.${field} must be a string.`);
    return undefined;
  }
  return val;
}

function checkStringArray(
  value: unknown,
  path: string,
  errors: string[]
): string[] | null {
  if (!Array.isArray(value)) {
    errors.push(`${path} must be an array.`);
    return null;
  }
  for (let i = 0; i < value.length; i++) {
    if (typeof value[i] !== "string") {
      errors.push(`${path}[${i}] must be a string.`);
    }
  }
  return value as string[];
}

/**
 * Runtime structural and safety validator for site-content.json.
 * Accumulates all human-readable errors so the Admin editor can block
 * malformed or unsafe saves before committing to GitHub.
 */
export function validateSiteContent(input: unknown): ValidationResult {
  if (!isPlainObject(input)) {
    return { ok: false, errors: ["Site content must be a JSON object."] };
  }

  const errors: string[] = [];

  for (const key of REQUIRED_SECTIONS) {
    if (input[key] === undefined) {
      errors.push(`Missing required section: ${key}.`);
    }
  }

  // brand
  if (input.brand !== undefined) {
    if (!isPlainObject(input.brand)) {
      errors.push("brand must be an object.");
    } else {
      const b = input.brand;
      checkString(b, "name", "brand", errors, { nonEmpty: true });
      checkString(b, "handle", "brand", errors);
      const email = checkString(b, "email", "brand", errors);
      if (
        email !== null &&
        (CONTROL_CHARS.test(email) ||
          /[?#]/.test(email) ||
          !/^[\x20-\x7E]+$/.test(email) ||
          !/^[\x21-\x7E]+$/.test(email.trim()) ||
          !isValidEmail(email))
      ) {
        errors.push("brand.email must be a valid email address.");
      }
      checkString(b, "location", "brand", errors);
      const url = checkString(b, "url", "brand", errors);
      if (url !== null && !isSafeHttpUrl(url)) {
        errors.push("brand.url must be a valid http(s) URL.");
      }
      checkString(b, "tagline", "brand", errors);
      checkString(b, "description", "brand", errors);
      const twitterUrl = checkString(b, "twitterUrl", "brand", errors);
      if (
        twitterUrl !== null &&
        (twitterUrl.trim() || CONTROL_CHARS.test(twitterUrl)) &&
        !isSafeHttpUrl(twitterUrl)
      ) {
        errors.push("brand.twitterUrl must be a valid http(s) URL.");
      }
      checkString(b, "responseTime", "brand", errors);
    }
  }

  // commissions
  if (input.commissions !== undefined) {
    if (!isPlainObject(input.commissions)) {
      errors.push("commissions must be an object.");
    } else {
      const c = input.commissions;
      if (typeof c.status !== "string" || !VALID_COMMISSIONS_STATUSES.has(c.status)) {
        errors.push(
          `commissions.status must be one of: ${COMMISSIONS_STATUSES.join(", ")}.`
        );
      }
      checkOptionalString(c, "note", "commissions", errors);
    }
  }

  // home (optional)
  if (input.home !== undefined) {
    if (!isPlainObject(input.home)) {
      errors.push("home must be an object.");
    } else {
      const h = input.home;
      checkOptionalString(h, "heroSubtitle", "home", errors);
      checkOptionalString(h, "heroTagline", "home", errors);
      checkOptionalString(h, "aboutHeading", "home", errors);
      if (h.aboutBody !== undefined) {
        checkStringArray(h.aboutBody, "home.aboutBody", errors);
      }
    }
  }

  // tickerWords
  if (input.tickerWords !== undefined) {
    checkStringArray(input.tickerWords, "tickerWords", errors);
  }

  // services
  if (input.services !== undefined) {
    if (!Array.isArray(input.services)) {
      errors.push("services must be an array.");
    } else if (input.services.length === 0) {
      errors.push("services must contain at least one service.");
    } else {
      const seenIds = new Set<string>();
      input.services.forEach((raw, i) => {
        const path = `services[${i}]`;
        if (!isPlainObject(raw)) {
          errors.push(`${path} must be an object.`);
          return;
        }
        const id = checkString(raw, "id", path, errors, { nonEmpty: true });
        if (id !== null && id.trim()) {
          const normalizedId = id.trim();
          if (CONTROL_CHARS.test(id) || !SERVICE_ID_RE.test(id)) {
            errors.push(`${path}.id must be a URL-safe slug (letters, numbers, hyphens, or underscores).`);
          }
          if (seenIds.has(normalizedId)) {
            errors.push(`Duplicate service id "${normalizedId}" at ${path}.`);
          }
          seenIds.add(normalizedId);
        }
        checkString(raw, "title", path, errors, { nonEmpty: true });
        checkOptionalString(raw, "audience", path, errors);
        checkString(raw, "checkoutTitle", path, errors);
        checkString(raw, "description", path, errors);
        checkString(raw, "checkoutDescription", path, errors);
        checkString(raw, "price", path, errors);
        checkString(raw, "checkoutPrice", path, errors);
        checkString(raw, "emoji", path, errors);
        checkStringArray(raw.includes, `${path}.includes`, errors);
      });
    }
  }

  // faqItems
  if (input.faqItems !== undefined) {
    if (!Array.isArray(input.faqItems)) {
      errors.push("faqItems must be an array.");
    } else {
      const seenFaqIds = new Set<string>();
      input.faqItems.forEach((raw, i) => {
        const path = `faqItems[${i}]`;
        if (!isPlainObject(raw)) {
          errors.push(`${path} must be an object.`);
          return;
        }
        const id = checkString(raw, "id", path, errors, { nonEmpty: true });
        if (id !== null && id.trim()) {
          const normalizedId = id.trim();
          if (seenFaqIds.has(normalizedId)) {
            errors.push(`Duplicate FAQ id "${normalizedId}" at ${path}.`);
          }
          seenFaqIds.add(normalizedId);
        }
        checkString(raw, "question", path, errors);
        checkString(raw, "answer", path, errors);
      });
    }
  }

  // upcomingEvents
  if (input.upcomingEvents !== undefined) {
    if (!Array.isArray(input.upcomingEvents)) {
      errors.push("upcomingEvents must be an array.");
    } else {
      input.upcomingEvents.forEach((raw, i) => {
        const path = `upcomingEvents[${i}]`;
        if (!isPlainObject(raw)) {
          errors.push(`${path} must be an object.`);
          return;
        }
        checkString(raw, "title", path, errors);
        checkString(raw, "date", path, errors);
        checkString(raw, "time", path, errors);
        checkString(raw, "location", path, errors);
        checkString(raw, "description", path, errors);
        const link = checkString(raw, "link", path, errors);
        if (link !== null) {
          const trimmed = link.trim();
          if (CONTROL_CHARS.test(link) || (trimmed && trimmed !== "#" && !isSafeHref(link))) {
            errors.push(`${path}.link must be a safe http(s) URL, internal path, or "#".`);
          }
        }
        if (typeof raw.live !== "boolean") {
          errors.push(`${path}.live must be a boolean.`);
        }
      });
    }
  }

  // galleryItems
  if (input.galleryItems !== undefined) {
    if (!Array.isArray(input.galleryItems)) {
      errors.push("galleryItems must be an array.");
    } else {
      const seenGalleryIds = new Set<number>();
      input.galleryItems.forEach((raw, i) => {
        const path = `galleryItems[${i}]`;
        if (!isPlainObject(raw)) {
          errors.push(`${path} must be an object.`);
          return;
        }
        if (typeof raw.id !== "number" || !Number.isFinite(raw.id)) {
          errors.push(`${path}.id must be a finite number.`);
        } else {
          if (seenGalleryIds.has(raw.id)) {
            errors.push(`Duplicate gallery id ${raw.id} at ${path}.`);
          }
          seenGalleryIds.add(raw.id);
        }
        if (raw.type !== "photo" && raw.type !== "video") {
          errors.push(`${path}.type must be "photo" or "video".`);
        }
        checkString(raw, "aspect", path, errors);
        const src = checkOptionalString(raw, "src", path, errors);
        if (src !== undefined && (src.trim() || CONTROL_CHARS.test(src)) && !isSafeHref(src)) {
          errors.push(`${path}.src must be a safe http(s) URL or internal path.`);
        }
        checkOptionalString(raw, "alt", path, errors);
        checkOptionalString(raw, "caption", path, errors);
        const href = checkOptionalString(raw, "href", path, errors);
        if (href !== undefined && (href.trim() || CONTROL_CHARS.test(href)) && !isSafeHref(href)) {
          errors.push(`${path}.href must be a safe http(s) URL or internal path.`);
        }
      });
    }
  }

  // socialLinks
  if (input.socialLinks !== undefined) {
    if (!Array.isArray(input.socialLinks)) {
      errors.push("socialLinks must be an array.");
    } else {
      input.socialLinks.forEach((raw, i) => {
        const path = `socialLinks[${i}]`;
        if (!isPlainObject(raw)) {
          errors.push(`${path} must be an object.`);
          return;
        }
        checkString(raw, "name", path, errors, { nonEmpty: true });
        checkString(raw, "handle", path, errors);
        const url = checkString(raw, "url", path, errors);
        const isLive = raw.live === true;
        if (url !== null) {
          const trimmed = url.trim();
          if (isLive) {
            if (!isSafeHttpUrl(url)) {
              errors.push(`${path}.url must be a valid http(s) URL when live is enabled.`);
            }
          } else if (CONTROL_CHARS.test(url) || (trimmed && trimmed !== "#" && !isSafeHttpUrl(url))) {
            errors.push(`${path}.url must be a valid http(s) URL or "#".`);
          }
        }
        checkString(raw, "emoji", path, errors);
        if (typeof raw.live !== "boolean") {
          errors.push(`${path}.live must be a boolean.`);
        }
        if (raw.primary !== undefined && typeof raw.primary !== "boolean") {
          errors.push(`${path}.primary must be a boolean.`);
        }
        if (
          raw.priority !== undefined &&
          (typeof raw.priority !== "number" || !Number.isFinite(raw.priority))
        ) {
          errors.push(`${path}.priority must be a finite number.`);
        }
      });
    }
  }

  // announcement
  if (input.announcement !== undefined) {
    if (!isPlainObject(input.announcement)) {
      errors.push("announcement must be an object.");
    } else {
      const a = input.announcement;
      checkString(a, "message", "announcement", errors);
      const targetDate = checkOptionalString(a, "targetDate", "announcement", errors);
      if (
        targetDate !== undefined &&
        (targetDate.trim() || CONTROL_CHARS.test(targetDate)) &&
        !isValidIsoDate(targetDate)
      ) {
        errors.push(
          "announcement.targetDate must be a valid ISO date (e.g. 2026-08-01T20:00:00-07:00)."
        );
      }
      checkOptionalString(a, "linkText", "announcement", errors);
      const linkHref = checkOptionalString(a, "linkHref", "announcement", errors);
      if (
        linkHref !== undefined &&
        (linkHref.trim() || CONTROL_CHARS.test(linkHref)) &&
        !isSafeHref(linkHref)
      ) {
        errors.push(
          "announcement.linkHref must be a safe http(s) URL or internal path starting with /."
        );
      }
    }
  }

  // testimonials
  if (input.testimonials !== undefined) {
    if (!Array.isArray(input.testimonials)) {
      errors.push("testimonials must be an array.");
    } else {
      input.testimonials.forEach((raw, i) => {
        const path = `testimonials[${i}]`;
        if (!isPlainObject(raw)) {
          errors.push(`${path} must be an object.`);
          return;
        }
        checkString(raw, "quote", path, errors);
        checkString(raw, "attribution", path, errors);
      });
    }
  }

  // vault
  if (input.vault !== undefined) {
    if (!isPlainObject(input.vault)) {
      errors.push("vault must be an object.");
    } else {
      const v = input.vault;
      const url = checkString(v, "url", "vault", errors);
      if (url !== null && (url.trim() || CONTROL_CHARS.test(url)) && !isSafeHttpUrl(url)) {
        errors.push("vault.url must be a valid http(s) URL.");
      }
      checkString(v, "label", "vault", errors);
    }
  }

  // welcomeGift
  if (input.welcomeGift !== undefined) {
    if (!isPlainObject(input.welcomeGift)) {
      errors.push("welcomeGift must be an object.");
    } else {
      const g = input.welcomeGift;
      const url = checkString(g, "url", "welcomeGift", errors);
      if (url !== null && (url.trim() || CONTROL_CHARS.test(url)) && !isSafeHref(url)) {
        errors.push("welcomeGift.url must be a safe http(s) URL or internal path.");
      }
      checkString(g, "label", "welcomeGift", errors);
      checkString(g, "blurb", "welcomeGift", errors);
    }
  }

  // themedDays
  if (input.themedDays !== undefined) {
    if (!Array.isArray(input.themedDays)) {
      errors.push("themedDays must be an array.");
    } else {
      input.themedDays.forEach((raw, i) => {
        const path = `themedDays[${i}]`;
        if (!isPlainObject(raw)) {
          errors.push(`${path} must be an object.`);
          return;
        }
        checkString(raw, "day", path, errors);
        checkString(raw, "theme", path, errors);
      });
    }
  }

  // integrations
  if (input.integrations !== undefined) {
    if (!isPlainObject(input.integrations)) {
      errors.push("integrations must be an object.");
    } else {
      const ig = input.integrations;
      const formspree = checkString(ig, "formspreeFormId", "integrations", errors);
      if (
        formspree !== null &&
        (CONTROL_CHARS.test(formspree) ||
          (formspree.trim() && !isPlaceholder(formspree) && !isValidFormspreeFormId(formspree)))
      ) {
        errors.push(
          'integrations.formspreeFormId must be a Formspree form ID (e.g. "xabcdefg"), not a full URL.'
        );
      }

      const gaId = checkString(ig, "gaMeasurementId", "integrations", errors);
      if (
        gaId !== null &&
        (CONTROL_CHARS.test(gaId) ||
          (gaId.trim() && !isPlaceholder(gaId) && !isValidGaMeasurementId(gaId)))
      ) {
        errors.push(
          'integrations.gaMeasurementId must be a valid GA4 measurement ID (e.g. "G-XXXXXXXXXX").'
        );
      }

      const plausibleDomain = checkOptionalString(ig, "plausibleDomain", "integrations", errors);
      if (
        plausibleDomain !== undefined &&
        (CONTROL_CHARS.test(plausibleDomain) ||
          (plausibleDomain.trim() &&
            !isPlaceholder(plausibleDomain) &&
            !isValidPlausibleDomain(plausibleDomain)))
      ) {
        errors.push(
          'integrations.plausibleDomain must be a valid domain hostname (e.g. "rubbersuccubus.com").'
        );
      }

      const mailchimp = checkString(ig, "mailchimpActionUrl", "integrations", errors);
      if (
        mailchimp !== null &&
        (CONTROL_CHARS.test(mailchimp) ||
          (mailchimp.trim() && !isPlaceholder(mailchimp) && !isSafeHttpUrl(mailchimp)))
      ) {
        errors.push("integrations.mailchimpActionUrl must be a valid http(s) URL.");
      }

      const cal = checkString(ig, "googleCalendarEmbedSrc", "integrations", errors);
      if (
        cal !== null &&
        (CONTROL_CHARS.test(cal) || (cal.trim() && !isPlaceholder(cal) && !isSafeHttpUrl(cal)))
      ) {
        errors.push("integrations.googleCalendarEmbedSrc must be a valid http(s) URL.");
      }

      if (!isPlainObject(ig.stripePaymentLinks)) {
        errors.push("integrations.stripePaymentLinks must be an object.");
      } else {
        for (const [key, val] of Object.entries(ig.stripePaymentLinks)) {
          if (typeof val !== "string") {
            errors.push(`integrations.stripePaymentLinks.${key} must be a string.`);
          } else if (
            CONTROL_CHARS.test(val) ||
            (val.trim() && !isPlaceholder(val) && !isSafeHttpUrl(val))
          ) {
            errors.push(
              `integrations.stripePaymentLinks.${key} must be a valid http(s) URL.`
            );
          }
        }
      }
    }
  }

  if (errors.length > 0) {
    return { ok: false, errors };
  }

  return { ok: true, data: input as unknown as SiteContent };
}
