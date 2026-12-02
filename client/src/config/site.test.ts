import { describe, it, expect } from "vitest";
import { Camera, Heart, Sparkles } from "lucide-react";
import {
  brand,
  findService,
  getOrderedSocialLinks,
  getPrimarySocials,
  getService,
  getServiceIcon,
  getSocialIcon,
  isConfigured,
  normalizeBrand,
  normalizeCommissions,
  orderedSocialLinks,
  type SocialLink,
} from "./site";

describe("site config helpers", () => {
  describe("normalizeBrand", () => {
    it("trims email, url, and twitterUrl while preserving other brand fields", () => {
      const normalized = normalizeBrand({
        name: "Rubber Succubus",
        handle: "@Rubber_Succubus",
        email: "  owner@example.com  ",
        location: "",
        url: "  https://rubbersuccubus.com/  ",
        tagline: "Obsidian silk",
        description: "Latex visuals",
        twitterUrl: "  https://x.com/rubber_succubus  ",
        responseTime: "24h",
      });
      expect(normalized.email).toBe("owner@example.com");
      expect(normalized.url).toBe("https://rubbersuccubus.com/");
      expect(normalized.twitterUrl).toBe("https://x.com/rubber_succubus");
      expect(normalized.name).toBe("Rubber Succubus");
      expect(normalized.handle).toBe("@Rubber_Succubus");
      expect(brand.email).toBe(brand.email.trim());
      expect(brand.url).toBe(brand.url.trim());
      expect(brand.twitterUrl).toBe(brand.twitterUrl.trim());
    });
  });

  describe("normalizeCommissions", () => {
    it("preserves valid statuses and trims optional note", () => {
      expect(normalizeCommissions({ status: "open" })).toEqual({ status: "open" });
      expect(normalizeCommissions({ status: "waitlist", note: "  Booking in June  " })).toEqual({
        status: "waitlist",
        note: "Booking in June",
      });
      expect(normalizeCommissions({ status: "closed", note: "On hiatus" })).toEqual({
        status: "closed",
        note: "On hiatus",
      });
    });

    it("omits empty or whitespace-only note", () => {
      expect(normalizeCommissions({ status: "waitlist", note: "   " })).toEqual({
        status: "waitlist",
      });
    });

    it("falls back to open for unknown, missing, or Object.prototype status keys", () => {
      expect(normalizeCommissions(undefined)).toEqual({ status: "open" });
      expect(normalizeCommissions({ status: "paused" })).toEqual({ status: "open" });
      expect(normalizeCommissions({ status: "toString" })).toEqual({ status: "open" });
      expect(normalizeCommissions({ status: "constructor" })).toEqual({ status: "open" });
      expect(normalizeCommissions({ status: "__proto__" })).toEqual({ status: "open" });
      expect(normalizeCommissions({ status: 123, note: "Still kept" })).toEqual({
        status: "open",
        note: "Still kept",
      });
    });
  });

  describe("getService and findService", () => {
    it("resolves known service ids exactly", () => {
      expect(getService("photography").id).toBe("photography");
      expect(getService("videography").id).toBe("videography");
      expect(getService("social-content").id).toBe("social-content");
      expect(getService("custom-order").id).toBe("custom-order");
    });

    it("falls back to custom-order for unknown or undefined ids", () => {
      expect(getService("unknown-id").id).toBe("custom-order");
      expect(getService(undefined).id).toBe("custom-order");
    });

    it("findService falls back to first entry when custom-order is absent and undefined on empty list", () => {
      const subset = [{ id: "photo" }, { id: "video" }];
      expect(findService(subset, "missing")).toEqual({ id: "photo" });
      expect(findService(subset, "video")).toEqual({ id: "video" });
      expect(findService([], "photo")).toBeUndefined();
    });
  });

  describe("isConfigured", () => {
    it("returns false for undefined, empty, whitespace, and YOUR_ placeholders", () => {
      expect(isConfigured(undefined)).toBe(false);
      expect(isConfigured("")).toBe(false);
      expect(isConfigured("   ")).toBe(false);
      expect(isConfigured("YOUR_FORMSPREE_FORM_ID")).toBe(false);
      expect(isConfigured("  YOUR_GA_ID  ")).toBe(false);
    });

    it("returns true for real non-placeholder values", () => {
      expect(isConfigured("xabcdefg")).toBe(true);
      expect(isConfigured("G-1234567890")).toBe(true);
      expect(isConfigured("https://onlyfans.com/rubber_succubus")).toBe(true);
    });
  });

  describe("orderedSocialLinks", () => {
    it("contains only live links sorted ascending by priority", () => {
      expect(orderedSocialLinks.length).toBeGreaterThan(0);
      expect(orderedSocialLinks.every((s) => s.live)).toBe(true);
      for (let i = 1; i < orderedSocialLinks.length; i++) {
        const prev = orderedSocialLinks[i - 1].priority ?? 99;
        const curr = orderedSocialLinks[i].priority ?? 99;
        expect(prev).toBeLessThanOrEqual(curr);
      }
    });

    it("getOrderedSocialLinks excludes unsafe/placeholder URLs, trims safe URLs, and sorts by priority", () => {
      const sample: SocialLink[] = [
        { name: "BadHash", handle: "@a", url: "#", emoji: "📷", live: true, priority: 1 },
        { name: "BadEmpty", handle: "@b", url: "", emoji: "📷", live: true, priority: 2 },
        { name: "BadJS", handle: "@c", url: "javascript:alert(1)", emoji: "⚠️", live: true, priority: 3 },
        { name: "BadRel", handle: "@d", url: "/connect", emoji: "🔗", live: true, priority: 4 },
        { name: "Dormant", handle: "@e", url: "https://example.com/dormant", emoji: "🖤", live: false, priority: 1 },
        { name: "Second", handle: "@f", url: "  https://x.com/second  ", emoji: "𝕏", live: true, priority: 5 },
        { name: "First", handle: "@g", url: "https://onlyfans.com/first", emoji: "🔞", live: true, priority: 2 },
      ];

      const ordered = getOrderedSocialLinks(sample);
      expect(ordered.map((s) => s.name)).toEqual(["First", "Second"]);
      expect(ordered[1].url).toBe("https://x.com/second");
    });

    it("getPrimarySocials filters unsafe primary entries while preserving synthetic Email entry", () => {
      const sample: SocialLink[] = [
        { name: "UnsafePrimary", handle: "@x", url: "javascript:alert(1)", emoji: "𝕏", live: true, primary: true, icon: Heart },
        { name: "HashPrimary", handle: "@h", url: "#", emoji: "📷", live: true, primary: true, icon: Heart },
        { name: "Twitter / X", handle: "@ok", url: "  https://x.com/rubber_succubus  ", emoji: "𝕏", live: true, primary: true, icon: Heart },
      ];

      const primary = getPrimarySocials(sample, "  owner@example.com  ");
      expect(primary.map((s) => s.name)).toEqual(["Twitter / X", "Email"]);
      expect(primary[0].url).toBe("https://x.com/rubber_succubus");
      expect(primary[1].url).toBe("mailto:owner@example.com");
      expect(primary[1].handle).toBe("owner@example.com");
    });
  });

  describe("own-property icon lookups", () => {
    it("resolves known icons and ignores Object.prototype keys", () => {
      expect(getServiceIcon("photography")).toBe(Camera);
      expect(getServiceIcon("unknown")).toBe(Sparkles);
      expect(getServiceIcon("toString")).toBe(Sparkles);
      expect(getServiceIcon("constructor")).toBe(Sparkles);
      expect(getServiceIcon("__proto__")).toBe(Sparkles);

      expect(getSocialIcon("Twitter / X")).toBe(Heart);
      expect(getSocialIcon("OnlyFans")).toBeUndefined();
      expect(getSocialIcon("toString")).toBeUndefined();
      expect(getSocialIcon("constructor")).toBeUndefined();
      expect(getSocialIcon("__proto__")).toBeUndefined();
    });
  });
});
