import { describe, it, expect } from "vitest";
import { DEFAULT_HOME_COPY, resolveHomeCopy, shouldMountWelcomeGift } from "./Home";
import { home, orderedSocialLinks, primarySocials, welcomeGift } from "@/config/site";

describe("Home helpers and site-content funnel parity", () => {
  describe("resolveHomeCopy", () => {
    it("returns exact default strings when override is undefined or empty", () => {
      expect(resolveHomeCopy(undefined)).toEqual({
        heroSubtitle: DEFAULT_HOME_COPY.heroSubtitle,
        heroTagline: DEFAULT_HOME_COPY.heroTagline,
        aboutHeading: DEFAULT_HOME_COPY.aboutHeading,
        aboutBody: [...DEFAULT_HOME_COPY.aboutBody],
      });
      expect(resolveHomeCopy({})).toEqual({
        heroSubtitle: DEFAULT_HOME_COPY.heroSubtitle,
        heroTagline: DEFAULT_HOME_COPY.heroTagline,
        aboutHeading: DEFAULT_HOME_COPY.aboutHeading,
        aboutBody: [...DEFAULT_HOME_COPY.aboutBody],
      });
    });

    it("falls back to defaults for whitespace-only overrides and empty aboutBody", () => {
      expect(
        resolveHomeCopy({
          heroSubtitle: "   ",
          heroTagline: "\n\t",
          aboutHeading: " ",
          aboutBody: ["", "   "],
        })
      ).toEqual({
        heroSubtitle: DEFAULT_HOME_COPY.heroSubtitle,
        heroTagline: DEFAULT_HOME_COPY.heroTagline,
        aboutHeading: DEFAULT_HOME_COPY.aboutHeading,
        aboutBody: [...DEFAULT_HOME_COPY.aboutBody],
      });
    });

    it("supports partial and full trimmed overrides", () => {
      expect(
        resolveHomeCopy({
          heroSubtitle: "  Heavy Rubber Studio  ",
          aboutBody: ["  First paragraph  ", "   ", "Second paragraph"],
        })
      ).toEqual({
        heroSubtitle: "Heavy Rubber Studio",
        heroTagline: DEFAULT_HOME_COPY.heroTagline,
        aboutHeading: DEFAULT_HOME_COPY.aboutHeading,
        aboutBody: ["First paragraph", "Second paragraph"],
      });
    });

    it("matches live site-content.json home copy verbatim with defaults", () => {
      expect(resolveHomeCopy(home)).toEqual({
        heroSubtitle: DEFAULT_HOME_COPY.heroSubtitle,
        heroTagline: DEFAULT_HOME_COPY.heroTagline,
        aboutHeading: DEFAULT_HOME_COPY.aboutHeading,
        aboutBody: [...DEFAULT_HOME_COPY.aboutBody],
      });
    });
  });

  describe("social link funnel ordering", () => {
    it("orders live platforms with paid creator platforms first and Linktree fourth", () => {
      expect(orderedSocialLinks.map((s) => s.name)).toEqual([
        "OnlyFans",
        "JustFor.Fans",
        "Twitter / X",
        "Linktree",
      ]);
      expect(orderedSocialLinks.map((s) => s.priority)).toEqual([1, 2, 3, 4]);
    });

    it("preserves primarySocials nav icon links unchanged", () => {
      expect(primarySocials.map((s) => s.name)).toEqual(["Twitter / X", "Email"]);
    });
  });

  describe("shouldMountWelcomeGift", () => {
    it("mounts WelcomeGift for safe external http(s) URLs and safe internal single-slash paths", () => {
      expect(shouldMountWelcomeGift("https://example.com/welcome-gift")).toBe(true);
      expect(shouldMountWelcomeGift("http://example.com/gift")).toBe(true);
      expect(shouldMountWelcomeGift("/gallery")).toBe(true);
      expect(shouldMountWelcomeGift("  https://example.com/gift  ")).toBe(true);
      expect(shouldMountWelcomeGift("  /gallery  ")).toBe(true);
    });

    it("skips WelcomeGift for empty, malformed, unsafe-scheme, protocol-relative, and control-char URLs", () => {
      for (const value of [
        undefined,
        "",
        "   ",
        "#",
        "javascript:alert(1)",
        "//evil.com",
        "/\\evil.com",
        "\r\nhttps://ok.com",
        "/gallery\t",
      ]) {
        expect(shouldMountWelcomeGift(value), JSON.stringify(value)).toBe(false);
      }
      expect(shouldMountWelcomeGift(welcomeGift.url)).toBe(false);
    });
  });
});
