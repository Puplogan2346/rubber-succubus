import { describe, it, expect } from "vitest";
import { initGoogleAnalytics, initPlausibleAnalytics, trackPageView } from "./Analytics";

interface MockScriptElement {
  tagName: string;
  async: boolean;
  defer: boolean;
  src: string;
  attrs: Record<string, string>;
  setAttribute(name: string, value: string): void;
}

function createMockAnalyticsEnv(href = "https://rubbersuccubus.com/services") {
  const scripts: MockScriptElement[] = [];
  const doc = {
    createElement(tag: string): MockScriptElement {
      const el: MockScriptElement = {
        tagName: tag.toLowerCase(),
        async: false,
        defer: false,
        src: "",
        attrs: {},
        setAttribute(name: string, value: string) {
          el.attrs[name] = value;
        },
      };
      return el;
    },
    querySelector(selector: string): MockScriptElement | null {
      if (selector === 'script[data-plausible-analytics="true"]') {
        return scripts.find((s) => s.attrs["data-plausible-analytics"] === "true") ?? null;
      }
      return null;
    },
    head: {
      appendChild(el: MockScriptElement) {
        scripts.push(el);
        return el;
      },
    },
  };

  const win: {
    location: { href: string };
    dataLayer?: unknown[];
    gtag?: (...args: unknown[]) => void;
  } = {
    location: { href },
  };

  return {
    scripts,
    doc: doc as unknown as Document,
    win: win as unknown as Window,
    rawWin: win,
  };
}

describe("Analytics GA4 helpers", () => {
  it("refuses placeholder, empty, malformed, and control-char GA measurement IDs without injecting scripts", () => {
    const invalidIds = [
      undefined,
      "",
      "   ",
      "YOUR_GA4_MEASUREMENT_ID",
      "not-a-ga-id<script>",
      "UA-123456-1",
      "G-TEST123&evil=1",
      "G-TEST123\r\n",
    ];

    for (const badId of invalidIds) {
      const env = createMockAnalyticsEnv();
      expect(initGoogleAnalytics(badId, env.doc, env.win)).toBe(false);
      expect(env.scripts).toHaveLength(0);
      expect(env.rawWin.gtag).toBeUndefined();
      expect(env.rawWin.dataLayer).toBeUndefined();
      expect(trackPageView(badId, "/", env.win)).toBe(false);
    }
  });

  it("injects exactly one async gtag.js script and initializes dataLayer/gtag once for valid IDs", () => {
    const env = createMockAnalyticsEnv("https://rubbersuccubus.com/");

    expect(initGoogleAnalytics("  G-TEST123456  ", env.doc, env.win)).toBe(true);
    expect(env.scripts).toHaveLength(1);
    expect(env.scripts[0]).toMatchObject({
      tagName: "script",
      async: true,
      src: "https://www.googletagmanager.com/gtag/js?id=G-TEST123456",
    });
    expect(typeof env.rawWin.gtag).toBe("function");
    expect(Array.isArray(env.rawWin.dataLayer)).toBe(true);
    expect(env.rawWin.dataLayer).toHaveLength(2);
    expect(Array.from(env.rawWin.dataLayer![0] as ArrayLike<unknown>)[0]).toBe("js");
    expect(Array.from(env.rawWin.dataLayer![1] as ArrayLike<unknown>)).toEqual([
      "config",
      "G-TEST123456",
      { send_page_view: false },
    ]);

    // Calling initGoogleAnalytics again must NOT inject a duplicate <script>
    expect(initGoogleAnalytics("G-TEST123456", env.doc, env.win)).toBe(false);
    expect(env.scripts).toHaveLength(1);
  });

  it("dispatches page_view events with page_path and page_location when initialized", () => {
    const env = createMockAnalyticsEnv("https://rubbersuccubus.com/gallery?utm_source=x");

    // Before init, trackPageView safely no-ops
    expect(trackPageView("G-TEST123456", "/gallery", env.win)).toBe(false);

    expect(initGoogleAnalytics("G-TEST123456", env.doc, env.win)).toBe(true);
    expect(trackPageView("G-TEST123456", "/gallery", env.win)).toBe(true);

    const lastCall = Array.from(
      env.rawWin.dataLayer![env.rawWin.dataLayer!.length - 1] as ArrayLike<unknown>
    );
    expect(lastCall).toEqual([
      "event",
      "page_view",
      {
        page_path: "/gallery",
        page_location: "https://rubbersuccubus.com/gallery?utm_source=x",
      },
    ]);
  });
});

describe("Analytics Plausible helpers", () => {
  it("rejects empty, placeholder, URL-with-scheme, path, and control-char Plausible domains", () => {
    const invalidDomains = [
      undefined,
      "",
      "   ",
      "YOUR_PLAUSIBLE_DOMAIN",
      "https://rubbersuccubus.com",
      "rubbersuccubus.com/path",
      "localhost",
      "bad domain.com",
      "rubbersuccubus.com\r\n",
    ];

    for (const bad of invalidDomains) {
      const env = createMockAnalyticsEnv();
      expect(initPlausibleAnalytics(bad, env.doc)).toBe(false);
      expect(env.scripts).toHaveLength(0);
    }
  });

  it("injects exactly one deferred Plausible script for valid domains and deduplicates repeats", () => {
    const env = createMockAnalyticsEnv();

    expect(initPlausibleAnalytics("  rubbersuccubus.com  ", env.doc)).toBe(true);
    expect(env.scripts).toHaveLength(1);
    expect(env.scripts[0]).toMatchObject({
      tagName: "script",
      defer: true,
      src: "https://plausible.io/js/script.js",
      attrs: {
        "data-domain": "rubbersuccubus.com",
        "data-plausible-analytics": "true",
      },
    });

    expect(initPlausibleAnalytics("rubbersuccubus.com", env.doc)).toBe(false);
    expect(env.scripts).toHaveLength(1);
  });
});
