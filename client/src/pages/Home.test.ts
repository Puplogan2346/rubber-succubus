import { describe, it, expect } from "vitest";
import { DEFAULT_HOME_COPY, resolveHomeCopy } from "./Home";
import { home, orderedSocialLinks, primarySocials } from "@/config/site";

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
          heroSubtitle: "  San Francisco Rubber  ",
          aboutBody: ["  First paragraph  ", "   ", "Second paragraph"],
        })
      ).toEqual({
        heroSubtitle: "San Francisco Rubber",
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
});
