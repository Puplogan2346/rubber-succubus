import { useEffect } from "react";
import { useLocation } from "wouter";
import { integrations } from "@/config/site";
import { isValidGaMeasurementId, isValidPlausibleDomain } from "@/config/contentSchema";

declare global {
  interface Window {
    dataLayer?: unknown[];
    gtag?: (...args: unknown[]) => void;
  }
}

/**
 * Injects the GA4 gtag.js script and initializes `window.gtag` once when given
 * a strictly valid GA measurement ID. Returns true only when initialized.
 */
export function initGoogleAnalytics(
  measurementId: string | undefined,
  doc: Document = document,
  win: Window = window
): boolean {
  if (!isValidGaMeasurementId(measurementId) || !measurementId) return false;
  if (win.gtag) return false;

  const id = measurementId.trim();
  const script = doc.createElement("script");
  script.async = true;
  script.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(id)}`;
  doc.head.appendChild(script);

  win.dataLayer = win.dataLayer || [];
  win.gtag = function gtag() {
    // GA expects the arguments object itself, not a spread array.
    // eslint-disable-next-line prefer-rest-params
    win.dataLayer!.push(arguments);
  };
  win.gtag("js", new Date());
  // Manual page_view events below cover SPA navigation.
  win.gtag("config", id, { send_page_view: false });
  return true;
}

/**
 * Injects the cookieless Plausible Analytics script once when given a strictly
 * valid domain hostname (e.g. "rubbersuccubus.com"). Returns true only when
 * newly injected.
 */
export function initPlausibleAnalytics(
  domain: string | undefined,
  doc: Document = document
): boolean {
  if (!isValidPlausibleDomain(domain) || !domain) return false;
  const trimmed = domain.trim();
  const existing = doc.querySelector('script[data-plausible-analytics="true"]');
  if (existing) return false;

  const script = doc.createElement("script");
  script.defer = true;
  script.setAttribute("data-domain", trimmed);
  script.setAttribute("data-plausible-analytics", "true");
  script.src = "https://plausible.io/js/script.js";
  doc.head.appendChild(script);
  return true;
}

/** Dispatches a GA4 SPA `page_view` event when a valid measurement ID and gtag exist. */
export function trackPageView(
  measurementId: string | undefined,
  path: string,
  win: Window = window
): boolean {
  if (!isValidGaMeasurementId(measurementId)) return false;
  if (typeof win.gtag !== "function") return false;
  win.gtag("event", "page_view", {
    page_path: path,
    page_location: win.location.href,
  });
  return true;
}

/**
 * Analytics (optional GA4 and/or cookieless Plausible), loaded only once valid
 * identifiers are set in site-content.json and mounted inside AgeGate after 18+
 * confirmation. Tracks SPA route changes so you can see which platform/post
 * drives visitors (use UTM-tagged bio links, e.g. ?utm_source=recon). No-op
 * while unconfigured or malformed.
 */
export default function Analytics() {
  const [location] = useLocation();
  const rawId = integrations.gaMeasurementId;
  const gaEnabled = isValidGaMeasurementId(rawId);
  const rawPlausibleDomain = integrations.plausibleDomain;
  const plausibleEnabled = isValidPlausibleDomain(rawPlausibleDomain);

  useEffect(() => {
    if (!gaEnabled) return;
    initGoogleAnalytics(rawId);
  }, [gaEnabled, rawId]);

  useEffect(() => {
    if (!gaEnabled) return;
    trackPageView(rawId, location);
  }, [location, gaEnabled, rawId]);

  useEffect(() => {
    if (!plausibleEnabled) return;
    initPlausibleAnalytics(rawPlausibleDomain);
  }, [plausibleEnabled, rawPlausibleDomain]);

  return null;
}
