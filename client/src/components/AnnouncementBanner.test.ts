import { describe, it, expect } from "vitest";
import {
  parseAnnouncementLinkText,
  parseSafeAnnouncementHref,
  remainingParts,
} from "./AnnouncementBanner";

describe("AnnouncementBanner helpers", () => {
  describe("remainingParts", () => {
    const now = Date.UTC(2026, 7, 1, 12, 0, 0);

    it("returns null for invalid (NaN) dates", () => {
      expect(remainingParts(new Date("not-a-date"), now)).toBeNull();
      expect(remainingParts(new Date(Number.NaN), now)).toBeNull();
    });

    it("returns null for past dates and exact boundary", () => {
      expect(remainingParts(new Date(now - 1000), now)).toBeNull();
      expect(remainingParts(new Date(now), now)).toBeNull();
    });

    it("formats countdown under 24 hours as hours/minutes/seconds", () => {
      const target = new Date(now + 3_661_000); // 1h 1m 1s
      expect(remainingParts(target, now)).toBe("1h 1m 1s");
    });

    it("formats countdown of 24+ hours as days/hours/minutes", () => {
      const target = new Date(now + 2 * 86_400_000 + 3 * 3_600_000 + 4 * 60_000);
      expect(remainingParts(target, now)).toBe("2d 3h 4m");
    });
  });

  describe("parseSafeAnnouncementHref", () => {
    it("classifies valid internal routes", () => {
      expect(parseSafeAnnouncementHref("/")).toEqual({ kind: "internal", href: "/" });
      expect(parseSafeAnnouncementHref("/connect")).toEqual({
        kind: "internal",
        href: "/connect",
      });
      expect(parseSafeAnnouncementHref("  /checkout/photography?src=banner  ")).toEqual({
        kind: "internal",
        href: "/checkout/photography?src=banner",
      });
    });

    it("classifies valid external http(s) URLs", () => {
      expect(parseSafeAnnouncementHref("https://onlyfans.com/rubber_succubus")).toEqual({
        kind: "external",
        href: "https://onlyfans.com/rubber_succubus",
      });
      expect(parseSafeAnnouncementHref("http://example.com")).toEqual({
        kind: "external",
        href: "http://example.com/",
      });
      expect(parseSafeAnnouncementHref("  HTTPS://EXAMPLE.COM/x  ")).toEqual({
        kind: "external",
        href: "https://example.com/x",
      });
    });

    it("rejects protocol-relative paths, backslash tricks, whitespace, control chars, and unsafe protocols", () => {
      const rejected: (string | undefined)[] = [
        undefined,
        "",
        "   ",
        "//evil.com",
        "///evil.com",
        "/\\evil.com",
        "/connect now",
        "/foo\nbar",
        "\r\n/services",
        "/services\t",
        "https://ok.com\r\n",
        "\thttps://ok.com",
        "https:evil.com",
        "http:evil.com",
        "javascript:alert(1)",
        "  JaVaScRiPt:alert(1)",
        "data:text/html,<script>",
        "vbscript:msgbox(1)",
        "mailto:test@example.com",
        "httpfoo",
        "connect",
      ];

      for (const href of rejected) {
        expect(parseSafeAnnouncementHref(href)).toBeNull();
      }
    });
  });

  describe("parseAnnouncementLinkText", () => {
    it("returns null for missing, empty, or whitespace-only labels", () => {
      expect(parseAnnouncementLinkText(undefined)).toBeNull();
      expect(parseAnnouncementLinkText("")).toBeNull();
      expect(parseAnnouncementLinkText("   ")).toBeNull();
      expect(parseAnnouncementLinkText("\t\n  ")).toBeNull();
    });

    it("returns trimmed non-empty labels", () => {
      expect(parseAnnouncementLinkText("Book now")).toBe("Book now");
      expect(parseAnnouncementLinkText("  See services  ")).toBe("See services");
      expect(parseAnnouncementLinkText("!")).toBe("!");
      expect(parseAnnouncementLinkText(" Go ")).toBe("Go");
    });
  });
});
