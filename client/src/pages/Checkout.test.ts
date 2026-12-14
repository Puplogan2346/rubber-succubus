import { describe, it, expect } from "vitest";
import {
  buildCheckoutMailtoDraft,
  buildPaymentRedirectUrl,
  getServicePaymentLink,
} from "./Checkout";

describe("Checkout helpers", () => {
  describe("getServicePaymentLink", () => {
    it("returns own-property payment link strings and undefined for missing keys", () => {
      const links = {
        photography: "https://buy.stripe.com/test_photo",
        videography: "https://pay.adultprocessor.example/vid",
      };

      expect(getServicePaymentLink(links, "photography")).toBe("https://buy.stripe.com/test_photo");
      expect(getServicePaymentLink(links, "videography")).toBe(
        "https://pay.adultprocessor.example/vid"
      );
      expect(getServicePaymentLink(links, "missing-service")).toBeUndefined();
      expect(getServicePaymentLink(undefined, "photography")).toBeUndefined();
    });

    it("ignores Object.prototype keys so buildPaymentRedirectUrl never throws", () => {
      const links = { photography: "https://buy.stripe.com/test_photo" };

      for (const protoKey of [
        "toString",
        "constructor",
        "__proto__",
        "valueOf",
        "hasOwnProperty",
      ]) {
        const result = getServicePaymentLink(links, protoKey);
        expect(result).toBeUndefined();
        expect(buildPaymentRedirectUrl(result, "fan@example.com")).toBeNull();
      }
    });
  });

  describe("buildPaymentRedirectUrl", () => {
    it("appends prefilled_email ONLY for exact buy.stripe.com hostname", () => {
      expect(
        buildPaymentRedirectUrl("https://buy.stripe.com/test_abc123", "  fan@example.com  ")
      ).toBe("https://buy.stripe.com/test_abc123?prefilled_email=fan%40example.com");

      expect(
        buildPaymentRedirectUrl("https://BUY.STRIPE.COM/test_abc123?ref=site", "fan@example.com")
      ).toBe("https://buy.stripe.com/test_abc123?ref=site&prefilled_email=fan%40example.com");
    });

    it("omits prefilled_email when email is missing or whitespace", () => {
      expect(buildPaymentRedirectUrl("https://buy.stripe.com/test_abc123")).toBe(
        "https://buy.stripe.com/test_abc123"
      );
      expect(buildPaymentRedirectUrl("https://buy.stripe.com/test_abc123", "   ")).toBe(
        "https://buy.stripe.com/test_abc123"
      );
    });

    it("does NOT append prefilled_email for spoofed Stripe domains or adult-friendly processors", () => {
      const nonStripeHosts = [
        "https://buy.stripe.com.evil.com/pay",
        "https://notbuy.stripe.com/pay",
        "https://stripe.com/pay",
        "https://onlyfans.com/rubber_succubus",
        "https://justfor.fans/rubber_succubus",
        "https://bill.ccbill.com/jpost/signup.cgi",
      ];

      for (const link of nonStripeHosts) {
        const result = buildPaymentRedirectUrl(link, "fan@example.com");
        expect(result).toBe(link);
        expect(result).not.toContain("prefilled_email");
      }
    });

    it("returns null for unconfigured placeholders, unsafe protocols, control chars, or invalid URLs", () => {
      const rejected = [
        undefined,
        "",
        "   ",
        "YOUR_STRIPE_PAYMENT_LINK_PHOTOGRAPHY",
        "javascript:alert(1)",
        "data:text/html,<script>",
        "ftp://example.com/pay",
        "https://buy.stripe.com/abc\r\n",
        "not a url",
      ];

      for (const link of rejected) {
        expect(buildPaymentRedirectUrl(link, "fan@example.com")).toBeNull();
      }
    });
  });

  describe("buildCheckoutMailtoDraft", () => {
    it("omits Project Details section when details are blank or whitespace", () => {
      const draft = buildCheckoutMailtoDraft({
        name: "  Jamie  ",
        email: "  jamie@example.com  ",
        serviceTitle: "Photography Session",
        details: "   ",
        recipientEmail: "owner@example.com",
      });

      expect(draft.subject).toBe("Booking Inquiry: Photography Session");
      expect(draft.body).toBe(
        "Name: Jamie\nEmail: jamie@example.com\nService: Photography Session"
      );
      expect(draft.body).not.toContain("Project Details:");
      expect(draft.copyText).toBe(
        `To: owner@example.com\nSubject: Booking Inquiry: Photography Session\n\n${draft.body}`
      );
    });

    it("includes trimmed Project Details when provided", () => {
      const draft = buildCheckoutMailtoDraft({
        name: "Jamie",
        email: "jamie@example.com",
        serviceTitle: "Videography Package",
        details: "  Heavy rubber clip in studio  ",
        recipientEmail: "owner@example.com",
      });

      expect(draft.body).toBe(
        "Name: Jamie\nEmail: jamie@example.com\nService: Videography Package\n\nProject Details:\nHeavy rubber clip in studio"
      );
      expect(draft.mailtoHref).toContain(encodeURIComponent("Heavy rubber clip in studio"));
    });
  });
});
