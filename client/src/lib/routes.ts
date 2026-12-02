/**
 * Route-chunk prefetching and shared pathname helpers. The import() calls
 * here resolve to the same modules App.tsx lazy-loads, so Vite emits a single
 * shared chunk per page — warming one on hover means the later navigation hits
 * the module cache and renders instantly.
 */

const AGE_GATE_EXEMPT_PATHS = new Set(["/privacy", "/terms", "/2257"]);

/**
 * Strip query/hash fragments and trailing slashes (preserving root "/")
 * so "/privacy/" and "/privacy" resolve identically.
 */
export function normalizePathname(path: string): string {
  const pathname = path.split(/[?#]/, 1)[0] ?? "";
  const trimmed = pathname.replace(/\/+$/, "");
  return trimmed || "/";
}

/**
 * Legal and compliance routes bypass the 18+ gate so platform reviewers,
 * payment processors, and regulators can inspect them directly from entry
 * (e.g. 28 C.F.R. § 75.8).
 */
export function isAgeGateExempt(path: string): boolean {
  return AGE_GATE_EXEMPT_PATHS.has(normalizePathname(path).toLowerCase());
}

const CHECKOUT_PREFIX = "/checkout/";
const CHECKOUT_ROUTE_KEY = "/checkout/:serviceId";

export const routeImports: Record<string, () => Promise<unknown>> = {
  "/": () => import("@/pages/Home"),
  "/services": () => import("@/pages/Services"),
  "/gallery": () => import("@/pages/Gallery"),
  "/faq": () => import("@/pages/FAQ"),
  "/connect": () => import("@/pages/Connect"),
  [CHECKOUT_ROUTE_KEY]: () => import("@/pages/Checkout"),
  "/custom-order": () => import("@/pages/CustomOrder"),
  "/events": () => import("@/pages/Events"),
  "/privacy": () => import("@/pages/Legal"),
  "/terms": () => import("@/pages/Legal"),
  "/2257": () => import("@/pages/Legal"),
};

/**
 * Resolve any route path (including dynamic `/checkout/:serviceId` links) to
 * its shared `routeImports` / deduplication key, or `undefined` if unknown.
 */
export function resolvePrefetchKey(path: string): string | undefined {
  const normalized = normalizePathname(path);
  if (Object.prototype.hasOwnProperty.call(routeImports, normalized)) {
    return normalized;
  }
  if (normalized.startsWith(CHECKOUT_PREFIX)) {
    const serviceId = normalized.slice(CHECKOUT_PREFIX.length);
    if (serviceId.length > 0 && !serviceId.includes("/")) {
      return CHECKOUT_ROUTE_KEY;
    }
  }
  return undefined;
}

const prefetched = new Set<string>();

/** Warm the code chunk for a route path; safe to call repeatedly. */
export function prefetchRoute(path: string) {
  const key = resolvePrefetchKey(path);
  if (!key || prefetched.has(key)) return;
  const load = routeImports[key];
  prefetched.add(key);
  load().catch(() => {
    // Fetch failed (offline, etc.) — allow a retry on the next hover.
    prefetched.delete(key);
  });
}
