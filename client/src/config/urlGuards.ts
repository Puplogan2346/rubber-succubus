/**
 * Lightweight runtime URL and integration-ID safety guards shared by public
 * pages, components, and config/site.ts.
 *
 * Kept strictly free of schema/form-validation dependencies so the full
 * site-content.json validator stays isolated in the lazy Admin chunk.
 */

export const CONTROL_CHARS = /[\u0000-\u001f\u007f]/;
const FORMSPREE_ID_RE = /^[A-Za-z0-9_-]+$/;
const GA_MEASUREMENT_ID_RE = /^(?:G|GT|AW|DC)-[A-Z0-9]+$/i;
const PLAUSIBLE_DOMAIN_RE = /^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$/i;

export function isPlaceholder(value: string): boolean {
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
