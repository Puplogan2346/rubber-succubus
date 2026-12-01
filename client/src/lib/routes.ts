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

export const routeImports: Record<string, () => Promise<unknown>> = {
  "/": () => import("@/pages/Home"),
  "/services": () => import("@/pages/Services"),
  "/gallery": () => import("@/pages/Gallery"),
  "/faq": () => import("@/pages/FAQ"),
  "/connect": () => import("@/pages/Connect"),
  "/custom-order": () => import("@/pages/CustomOrder"),
  "/events": () => import("@/pages/Events"),
  "/privacy": () => import("@/pages/Legal"),
  "/terms": () => import("@/pages/Legal"),
  "/2257": () => import("@/pages/Legal"),
};

const prefetched = new Set<string>();

/** Warm the code chunk for a route path; safe to call repeatedly. */
export function prefetchRoute(path: string) {
  const normalized = normalizePathname(path);
  const load = Object.prototype.hasOwnProperty.call(routeImports, normalized)
    ? routeImports[normalized]
    : undefined;
  if (!load || prefetched.has(normalized)) return;
  prefetched.add(normalized);
  load().catch(() => {
    // Fetch failed (offline, etc.) — allow a retry on the next hover.
    prefetched.delete(normalized);
  });
}
