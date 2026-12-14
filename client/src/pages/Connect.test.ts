import { describe, it, expect } from "vitest";
import {
  buildContactMailtoDraft,
  getSocialGridCols,
  hasValidWelcomeGiftUrl,
  shouldAutoResetNewsletter,
} from "./Connect";
import { orderedSocialLinks } from "@/config/site";

describe("Connect helpers", () => {
  describe("getSocialGridCols", () => {
    it("returns balanced 2-column grid for 4 or fewer links", () => {
      for (const count of [0, 1, 2, 3, 4]) {
        expect(getSocialGridCols(count)).toBe("grid-cols-1 sm:grid-cols-2");
      }
      expect(getSocialGridCols(orderedSocialLinks.length)).toBe("grid-cols-1 sm:grid-cols-2");
    });

    it("expands to 3-column desktop grid when 5 or more links are live", () => {
      for (const count of [5, 6, 9]) {
        expect(getSocialGridCols(count)).toBe("grid-cols-1 sm:grid-cols-2 md:grid-cols-3");
      }
    });
  });

  describe("buildContactMailtoDraft", () => {
    it("trims all fields, URI-encodes special characters, and builds paste-ready copyText", () => {
      const draft = buildContactMailtoDraft({
        name: "  Alex  ",
        email: "  alex@example.com  ",
        subject: "  Rubber & Latex? #1  ",
        message: "  Hello 100% ready\nSecond line  ",
        recipientEmail: "owner@example.com",
        brandName: "Rubber Succubus",
      });

      expect(draft.to).toBe("owner@example.com");
      expect(draft.subject).toBe("Rubber & Latex? #1");
      expect(draft.body).toBe("Name: Alex\nEmail: alex@example.com\n\nHello 100% ready\nSecond line");
      expect(draft.mailtoHref).toBe(
        `mailto:owner@example.com?subject=${encodeURIComponent("Rubber & Latex? #1")}&body=${encodeURIComponent(draft.body)}`
      );
      expect(draft.copyText).toBe(
        `To: owner@example.com\nSubject: Rubber & Latex? #1\n\n${draft.body}`
      );
    });

    it("falls back to branded subject when subject is blank or whitespace", () => {
      const draft = buildContactMailtoDraft({
        name: "Alex",
        email: "alex@example.com",
        subject: "   ",
        message: "Looking to book a latex shoot.",
        recipientEmail: "owner@example.com",
        brandName: "Rubber Succubus",
      });

      expect(draft.subject).toBe("Inquiry from Rubber Succubus site");
    });
  });

  describe("shouldAutoResetNewsletter", () => {
    it("returns false when welcomeGift.url is a valid safe external or internal URL", () => {
      for (const safeUrl of [
        "https://example.com/gift",
        "http://example.com/gift",
        "/vault",
        "  /gallery  ",
      ]) {
        expect(hasValidWelcomeGiftUrl(safeUrl)).toBe(true);
        expect(shouldAutoResetNewsletter(safeUrl)).toBe(false);
      }
    });

    it("returns true when welcomeGift.url is empty, whitespace, undefined, invalid, or unsafe", () => {
      for (const invalidOrUnsafe of [
        undefined,
        "",
        "   ",
        "#",
        "javascript:alert(1)",
        "data:text/html,hi",
        "//evil.example",
        "/\\evil.example",
        "not-a-url",
        "YOUR_WELCOME_GIFT_URL",
      ]) {
        expect(hasValidWelcomeGiftUrl(invalidOrUnsafe)).toBe(false);
        expect(shouldAutoResetNewsletter(invalidOrUnsafe)).toBe(true);
      }
    });
  });
});
