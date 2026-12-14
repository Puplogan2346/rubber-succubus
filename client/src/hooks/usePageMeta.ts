import { useEffect, useLayoutEffect } from "react";
import { useLocation } from "wouter";
import { brand } from "@/config/site";

export interface PageMeta {
  title?: string;
  description?: string;
  noindex?: boolean;
}

const useIsomorphicLayoutEffect =
  typeof document !== "undefined" ? useLayoutEffect : useEffect;

/**
 * Normalizes a route pathname into an absolute canonical URL:
 * keeps "/" for root and strips trailing slashes on all other paths.
 */
export function buildCanonicalUrl(pathname: string, baseUrl: string = brand.url): string {
  const origin = baseUrl.trim().replace(/\/+$/, "");
  const cleanPath = pathname.split(/[?#]/, 1)[0] || "/";
  const withLeadingSlash = cleanPath.startsWith("/") ? cleanPath : `/${cleanPath}`;
  const collapsed = withLeadingSlash.replace(/^\/+/, "/");
  const normalized = collapsed.replace(/\/+$/, "") || "/";
  return `${origin}${normalized}`;
}

function upsertMeta(
  doc: Document,
  attr: "name" | "property",
  key: string,
  content: string
): void {
  let el = doc.querySelector<HTMLMetaElement>(`meta[${attr}="${key}"]`);
  if (!el) {
    el = doc.createElement("meta");
    el.setAttribute(attr, key);
    doc.head.appendChild(el);
  }
  el.setAttribute("content", content);
}

function upsertCanonical(doc: Document, href: string): void {
  let el = doc.querySelector<HTMLLinkElement>('link[rel="canonical"]');
  if (!el) {
    el = doc.createElement("link");
    el.setAttribute("rel", "canonical");
    doc.head.appendChild(el);
  }
  el.setAttribute("href", href);
}

/** Removes all <meta name="robots"> tags (case-insensitive) from the document. */
export function clearNoindexMeta(doc: Document = document): void {
  const metas = doc.querySelectorAll("meta[name]");
  for (let i = 0; i < metas.length; i++) {
    const meta = metas[i];
    if (meta.getAttribute("name")?.toLowerCase() === "robots") {
      meta.remove();
    }
  }
}

/**
 * Applies title, description, canonical, Open Graph / Twitter, and optional
 * robots noindex tags to `doc`, returning a cleanup callback that restores
 * defaults and strips noindex when leaving the route.
 */
export function applyPageMeta(
  doc: Document,
  location: string,
  { title, description, noindex = false }: PageMeta = {}
): () => void {
  const fullTitle = title ? `${title} — ${brand.name}` : brand.name;
  const resolvedDescription = description ?? brand.description;
  const canonicalUrl = buildCanonicalUrl(location);

  doc.title = fullTitle;
  upsertMeta(doc, "name", "description", resolvedDescription);
  upsertCanonical(doc, canonicalUrl);
  upsertMeta(doc, "property", "og:url", canonicalUrl);
  upsertMeta(doc, "property", "og:title", fullTitle);
  upsertMeta(doc, "property", "og:description", resolvedDescription);
  upsertMeta(doc, "name", "twitter:title", fullTitle);
  upsertMeta(doc, "name", "twitter:description", resolvedDescription);

  clearNoindexMeta(doc);
  if (noindex) {
    upsertMeta(doc, "name", "robots", "noindex");
  }

  return () => {
    const nextPathname = doc.defaultView?.location?.pathname || "/";
    const fallbackCanonical = buildCanonicalUrl(nextPathname);
    doc.title = brand.name;
    upsertMeta(doc, "name", "description", brand.description);
    upsertCanonical(doc, fallbackCanonical);
    upsertMeta(doc, "property", "og:url", fallbackCanonical);
    upsertMeta(doc, "property", "og:title", brand.name);
    upsertMeta(doc, "property", "og:description", brand.description);
    upsertMeta(doc, "name", "twitter:title", brand.name);
    upsertMeta(doc, "name", "twitter:description", brand.description);
    if (noindex) {
      clearNoindexMeta(doc);
    }
  };
}

/**
 * Keeps document title, meta description, canonical link, Open Graph /
 * Twitter tags, and optional robots noindex in sync across SPA route changes.
 * Non-JS crawlers still see the static defaults in client/index.html.
 */
export function usePageMeta({ title, description, noindex = false }: PageMeta = {}) {
  const [location] = useLocation();

  useIsomorphicLayoutEffect(() => {
    if (typeof document === "undefined") return;
    return applyPageMeta(document, location, { title, description, noindex });
  }, [title, description, noindex, location]);
}
