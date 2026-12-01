import { describe, it, expect, vi, afterEach } from "vitest";
import rawSiteContent from "./site-content.json";
import {
  generateUniqueFaqId,
  isSafeHref,
  isSafeHttpUrl,
  isValidFormspreeFormId,
  isValidGaMeasurementId,
  isValidIsoDate,
  validateSiteContent,
  type SiteContent,
} from "./contentSchema";

function cloneValid(): SiteContent {
  return JSON.parse(JSON.stringify(rawSiteContent)) as SiteContent;
}

describe("contentSchema", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  describe("URL and date safety helpers", () => {
    it("isSafeHttpUrl allows http(s) and blocks unsafe protocols and control chars", () => {
      expect(isSafeHttpUrl("https://rubbersuccubus.com")).toBe(true);
      expect(isSafeHttpUrl("http://example.com/path?a=1#b")).toBe(true);
      expect(isSafeHttpUrl("  HTTPS://ONLYFANS.COM/rubber_succubus  ")).toBe(true);

      expect(isSafeHttpUrl("")).toBe(false);
      expect(isSafeHttpUrl("/services")).toBe(false);
      expect(isSafeHttpUrl("//evil.com")).toBe(false);
      expect(isSafeHttpUrl("javascript:alert(1)")).toBe(false);
      expect(isSafeHttpUrl("JAVASCRIPT:alert(1)")).toBe(false);
      expect(isSafeHttpUrl("data:text/html,<script>")).toBe(false);
      expect(isSafeHttpUrl("vbscript:msgbox(1)")).toBe(false);
      expect(isSafeHttpUrl("file:///etc/passwd")).toBe(false);
      expect(isSafeHttpUrl("https://example.com/bad\npath")).toBe(false);
      expect(isSafeHttpUrl("https://ok.com\r\n")).toBe(false);
      expect(isSafeHttpUrl("\r\nhttps://ok.com")).toBe(false);
      expect(isSafeHttpUrl("\thttps://ok.com")).toBe(false);
      expect(isSafeHttpUrl("https://ok.com\t")).toBe(false);
      expect(isSafeHttpUrl("https:evil.com")).toBe(false);
      expect(isSafeHttpUrl("http:evil.com")).toBe(false);
    });

    it("isSafeHref allows safe internal routes and http(s) URLs only", () => {
      expect(isSafeHref("/")).toBe(true);
      expect(isSafeHref("/connect")).toBe(true);
      expect(isSafeHref("/gallery/shot-01.webp")).toBe(true);
      expect(isSafeHref("/checkout/photography?src=banner")).toBe(true);
      expect(isSafeHref("https://onlyfans.com/rubber_succubus")).toBe(true);

      expect(isSafeHref("")).toBe(false);
      expect(isSafeHref("   ")).toBe(false);
      expect(isSafeHref("//evil.com")).toBe(false);
      expect(isSafeHref("///evil.com")).toBe(false);
      expect(isSafeHref("/\\evil.com")).toBe(false);
      expect(isSafeHref("/has space")).toBe(false);
      expect(isSafeHref("/bad\nroute")).toBe(false);
      expect(isSafeHref("\r\n/services")).toBe(false);
      expect(isSafeHref("/services\t")).toBe(false);
      expect(isSafeHref("https://ok.com\r\n")).toBe(false);
      expect(isSafeHref("https:evil.com")).toBe(false);
      expect(isSafeHref("javascript:alert(1)")).toBe(false);
      expect(isSafeHref("data:text/html,hi")).toBe(false);
      expect(isSafeHref("connect")).toBe(false);
    });

    it("isValidIsoDate accepts valid ISO dates/times and rejects traps and rollovers", () => {
      expect(isValidIsoDate("2026-08-01")).toBe(true);
      expect(isValidIsoDate("2026-08-01T20:00:00-07:00")).toBe(true);
      expect(isValidIsoDate("2026-08-01T20:00:00Z")).toBe(true);
      expect(isValidIsoDate("2026-08-01T20:00:00")).toBe(true);
      expect(isValidIsoDate("2026-08-01T20:00")).toBe(true);
      expect(isValidIsoDate("2024-02-29")).toBe(true);

      expect(isValidIsoDate("not-a-date")).toBe(false);
      expect(isValidIsoDate("hello 1")).toBe(false);
      expect(isValidIsoDate("2026-02-30")).toBe(false);
      expect(isValidIsoDate("2025-02-29")).toBe(false);
      expect(isValidIsoDate("2026-13-01")).toBe(false);
      expect(isValidIsoDate("")).toBe(false);
    });

    it("isValidFormspreeFormId accepts clean IDs and rejects placeholders, full URLs, traversal, and control chars", () => {
      expect(isValidFormspreeFormId("xabcdefg")).toBe(true);
      expect(isValidFormspreeFormId("  my_form-01  ")).toBe(true);

      expect(isValidFormspreeFormId(undefined)).toBe(false);
      expect(isValidFormspreeFormId("")).toBe(false);
      expect(isValidFormspreeFormId("   ")).toBe(false);
      expect(isValidFormspreeFormId("YOUR_FORMSPREE_FORM_ID")).toBe(false);
      expect(isValidFormspreeFormId("https://formspree.io/f/xabcdefg")).toBe(false);
      expect(isValidFormspreeFormId("../evil")).toBe(false);
      expect(isValidFormspreeFormId("xabc?x=1")).toBe(false);
      expect(isValidFormspreeFormId("xabc#frag")).toBe(false);
      expect(isValidFormspreeFormId("x abc")).toBe(false);
      expect(isValidFormspreeFormId("xabcdefg\r\n")).toBe(false);
    });

    it("isValidGaMeasurementId accepts valid GA/GTag IDs and rejects placeholders, scripts, and control chars", () => {
      expect(isValidGaMeasurementId("G-TEST123456")).toBe(true);
      expect(isValidGaMeasurementId("  g-abc123  ")).toBe(true);
      expect(isValidGaMeasurementId("GT-XYZ999")).toBe(true);
      expect(isValidGaMeasurementId("AW-123456789")).toBe(true);
      expect(isValidGaMeasurementId("DC-998877")).toBe(true);

      expect(isValidGaMeasurementId(undefined)).toBe(false);
      expect(isValidGaMeasurementId("")).toBe(false);
      expect(isValidGaMeasurementId("   ")).toBe(false);
      expect(isValidGaMeasurementId("YOUR_GA4_MEASUREMENT_ID")).toBe(false);
      expect(isValidGaMeasurementId("UA-12345-1")).toBe(false);
      expect(isValidGaMeasurementId("not-a-ga-id<script>")).toBe(false);
      expect(isValidGaMeasurementId("G-TEST123&evil=1")).toBe(false);
      expect(isValidGaMeasurementId("G-TEST123\r\n")).toBe(false);
    });
  });

  describe("generateUniqueFaqId", () => {
    it("generates a non-empty faq- slug and never collides within the same millisecond", () => {
      vi.spyOn(Date, "now").mockReturnValue(1_700_000_000_000);
      const ids = ["pricing", "turnaround"];

      const first = generateUniqueFaqId(ids);
      expect(first).toMatch(/^faq-[a-z0-9]+$/);
      expect(ids).not.toContain(first);

      const second = generateUniqueFaqId([...ids, first]);
      expect(second).toBe(`${first}-1`);

      const third = generateUniqueFaqId([...ids, first, second]);
      expect(third).toBe(`${first}-2`);
    });

    it("never collides after deleting an item and adding another", () => {
      const existing = ["faq-1", "faq-3"];
      const next = generateUniqueFaqId(existing);
      expect(existing).not.toContain(next);
    });
  });

  describe("validateSiteContent", () => {
    it("accepts the real site-content.json without errors", () => {
      const res = validateSiteContent(rawSiteContent);
      expect(res.ok).toBe(true);
    });

    it("rejects non-object and non-plain object roots (Date, Map, RegExp)", () => {
      for (const bad of [null, undefined, [], "text", 123, true, new Date(), new Map(), /rx/]) {
        const res = validateSiteContent(bad);
        expect(res.ok).toBe(false);
        if (!res.ok) {
          expect(res.errors[0]).toContain("JSON object");
        }
      }
    });

    it("rejects non-plain nested objects like home: new Date() or new Map() while accepting Object.create(null)", () => {
      for (const nonPlain of [new Date(), new Map(), /abc/]) {
        const bad = cloneValid() as unknown as Record<string, unknown>;
        bad.home = nonPlain;
        const res = validateSiteContent(bad);
        expect(res.ok).toBe(false);
        if (!res.ok) {
          expect(res.errors.some((e) => e.includes("home must be an object"))).toBe(true);
        }
      }

      const nullProto = Object.assign(Object.create(null), cloneValid());
      expect(validateSiteContent(nullProto).ok).toBe(true);
    });

    it("reports missing required top-level keys", () => {
      const res = validateSiteContent({});
      expect(res.ok).toBe(false);
      if (!res.ok) {
        expect(res.errors.some((e) => e.includes("brand"))).toBe(true);
        expect(res.errors.some((e) => e.includes("services"))).toBe(true);
        expect(res.errors.some((e) => e.includes("integrations"))).toBe(true);
      }
    });

    it("validates commissions.status and optional commissions.note", () => {
      for (const status of ["open", "waitlist", "closed"] as const) {
        const c = cloneValid();
        c.commissions = { status, note: "Booking again in June" };
        expect(validateSiteContent(c).ok).toBe(true);
      }

      const badStatus = cloneValid() as unknown as Record<string, unknown>;
      badStatus.commissions = { status: "paused", note: 42 };
      const res = validateSiteContent(badStatus);
      expect(res.ok).toBe(false);
      if (!res.ok) {
        expect(res.errors.some((e) => e.includes("commissions.status"))).toBe(true);
        expect(res.errors.some((e) => e.includes("commissions.note"))).toBe(true);
      }
    });

    it("validates optional home section", () => {
      const valid = cloneValid();
      valid.home = {
        heroSubtitle: "San Francisco",
        heroTagline: "Custom latex visuals",
        aboutHeading: "About",
        aboutBody: ["First paragraph", "Second paragraph"],
      };
      expect(validateSiteContent(valid).ok).toBe(true);

      const badHome = cloneValid() as unknown as Record<string, unknown>;
      badHome.home = { heroSubtitle: 123, aboutBody: ["ok", 99] };
      const res = validateSiteContent(badHome);
      expect(res.ok).toBe(false);
      if (!res.ok) {
        expect(res.errors.some((e) => e.includes("home.heroSubtitle"))).toBe(true);
        expect(res.errors.some((e) => e.includes("home.aboutBody[1]"))).toBe(true);
      }
    });

    it("validates services non-empty and unique IDs", () => {
      const emptyServices = cloneValid();
      emptyServices.services = [];
      expect(validateSiteContent(emptyServices).ok).toBe(false);

      const dupService = cloneValid();
      dupService.services.push({ ...dupService.services[0] });
      const res = validateSiteContent(dupService);
      expect(res.ok).toBe(false);
      if (!res.ok) {
        expect(res.errors.some((e) => e.includes("Duplicate service id"))).toBe(true);
      }
    });

    it("rejects duplicate or empty FAQ IDs", () => {
      const dupFaq = cloneValid();
      dupFaq.faqItems.push({
        id: dupFaq.faqItems[0].id,
        question: "Another?",
        answer: "Yes.",
      });
      const dupRes = validateSiteContent(dupFaq);
      expect(dupRes.ok).toBe(false);
      if (!dupRes.ok) {
        expect(dupRes.errors.some((e) => e.includes("Duplicate FAQ id"))).toBe(true);
      }

      const emptyFaqId = cloneValid();
      emptyFaqId.faqItems[0].id = "   ";
      expect(validateSiteContent(emptyFaqId).ok).toBe(false);
    });

    it("blocks unsafe URLs across every URL/href field while permitting placeholders and empty optionals", () => {
      const bad = cloneValid();
      bad.brand.url = "javascript:alert(1)";
      bad.brand.twitterUrl = "data:text/html,x";
      bad.announcement.linkHref = "//evil.com";
      bad.vault.url = "vbscript:x";
      bad.welcomeGift.url = "/\\evil.com";
      bad.socialLinks[0].url = "JAVASCRIPT:alert(1)";
      bad.upcomingEvents[0].link = "javascript:void(0)";
      bad.galleryItems[0].src = "data:image/svg+xml,<svg/>";
      bad.galleryItems[0].href = "javascript:alert(1)";
      bad.integrations.mailchimpActionUrl = "javascript:alert(1)";
      bad.integrations.googleCalendarEmbedSrc = "ftp://calendar.example.com";
      bad.integrations.stripePaymentLinks.photography = "data:text/html,pay";

      const res = validateSiteContent(bad);
      expect(res.ok).toBe(false);
      if (!res.ok) {
        expect(res.errors.some((e) => e.includes("brand.url"))).toBe(true);
        expect(res.errors.some((e) => e.includes("brand.twitterUrl"))).toBe(true);
        expect(res.errors.some((e) => e.includes("announcement.linkHref"))).toBe(true);
        expect(res.errors.some((e) => e.includes("vault.url"))).toBe(true);
        expect(res.errors.some((e) => e.includes("welcomeGift.url"))).toBe(true);
        expect(res.errors.some((e) => e.includes("socialLinks[0].url"))).toBe(true);
        expect(res.errors.some((e) => e.includes("upcomingEvents[0].link"))).toBe(true);
        expect(res.errors.some((e) => e.includes("galleryItems[0].src"))).toBe(true);
        expect(res.errors.some((e) => e.includes("galleryItems[0].href"))).toBe(true);
        expect(res.errors.some((e) => e.includes("integrations.mailchimpActionUrl"))).toBe(true);
        expect(res.errors.some((e) => e.includes("integrations.googleCalendarEmbedSrc"))).toBe(true);
        expect(
          res.errors.some((e) => e.includes("integrations.stripePaymentLinks.photography"))
        ).toBe(true);
      }
    });

    it("validates announcement.targetDate ISO format", () => {
      const ok = cloneValid();
      ok.announcement = {
        message: "New rubber set dropping",
        targetDate: "2026-08-01T20:00:00-07:00",
        linkText: "Explore",
        linkHref: "/connect",
      };
      expect(validateSiteContent(ok).ok).toBe(true);

      const badDate = cloneValid();
      badDate.announcement = {
        message: "Drop",
        targetDate: "2026-02-30",
      };
      const res = validateSiteContent(badDate);
      expect(res.ok).toBe(false);
      if (!res.ok) {
        expect(res.errors.some((e) => e.includes("announcement.targetDate"))).toBe(true);
      }
    });

    it("rejects leading/trailing control characters and malformed https: URLs in validateSiteContent", () => {
      const bad = cloneValid();
      bad.brand.url = "https://rubbersuccubus.com\r\n";
      bad.brand.twitterUrl = "\thttps://x.com/rubber_succubus";
      bad.announcement.linkHref = "\r\n/services";
      bad.socialLinks[0].url = "https://onlyfans.com/rubber_succubus\r\n";
      bad.upcomingEvents[0].link = "/events\t";
      bad.vault.url = "https:evil.com";
      bad.welcomeGift.url = "\r\n";

      const res = validateSiteContent(bad);
      expect(res.ok).toBe(false);
      if (!res.ok) {
        expect(res.errors.some((e) => e.includes("brand.url"))).toBe(true);
        expect(res.errors.some((e) => e.includes("brand.twitterUrl"))).toBe(true);
        expect(res.errors.some((e) => e.includes("announcement.linkHref"))).toBe(true);
        expect(res.errors.some((e) => e.includes("socialLinks[0].url"))).toBe(true);
        expect(res.errors.some((e) => e.includes("upcomingEvents[0].link"))).toBe(true);
        expect(res.errors.some((e) => e.includes("vault.url"))).toBe(true);
        expect(res.errors.some((e) => e.includes("welcomeGift.url"))).toBe(true);
      }
    });

    it("requires live socialLinks to have valid http(s) URLs while allowing '#' or '' when live is false", () => {
      const badHash = cloneValid();
      const igIdx = badHash.socialLinks.findIndex((s) => s.url === "#");
      expect(igIdx).toBeGreaterThanOrEqual(0);
      badHash.socialLinks[igIdx].live = true;
      const hashRes = validateSiteContent(badHash);
      expect(hashRes.ok).toBe(false);
      if (!hashRes.ok) {
        expect(
          hashRes.errors.some(
            (e) => e.includes(`socialLinks[${igIdx}].url`) && e.includes("live is enabled")
          )
        ).toBe(true);
      }

      const badEmpty = cloneValid();
      badEmpty.socialLinks[0].live = true;
      badEmpty.socialLinks[0].url = "";
      expect(validateSiteContent(badEmpty).ok).toBe(false);

      const goodLive = cloneValid();
      goodLive.socialLinks[igIdx].live = true;
      goodLive.socialLinks[igIdx].url = "https://instagram.com/rubber_succubus";
      expect(validateSiteContent(goodLive).ok).toBe(true);

      const dormantEmpty = cloneValid();
      dormantEmpty.socialLinks[igIdx].live = false;
      dormantEmpty.socialLinks[igIdx].url = "";
      expect(validateSiteContent(dormantEmpty).ok).toBe(true);
    });

    it("validates integrations.formspreeFormId, integrations.gaMeasurementId, brand.email, and services[i].id", () => {
      const ok = cloneValid();
      ok.integrations.formspreeFormId = "xabcdefg";
      ok.integrations.gaMeasurementId = "G-1234567890";
      ok.services[0].id = "custom_shoot-2";
      expect(validateSiteContent(ok).ok).toBe(true);

      const okEmpty = cloneValid();
      okEmpty.integrations.formspreeFormId = "";
      okEmpty.integrations.gaMeasurementId = "";
      expect(validateSiteContent(okEmpty).ok).toBe(true);

      const bad = cloneValid();
      bad.integrations.formspreeFormId = "https://formspree.io/f/xabcdefg";
      bad.integrations.gaMeasurementId = "not-a-ga-id<script>";
      bad.services[0].id = "photo/../../admin";
      bad.brand.email = "user@example.com?subject=phish";
      const res = validateSiteContent(bad);
      expect(res.ok).toBe(false);
      if (!res.ok) {
        expect(res.errors.some((e) => e.includes("integrations.formspreeFormId"))).toBe(true);
        expect(res.errors.some((e) => e.includes("integrations.gaMeasurementId"))).toBe(true);
        expect(res.errors.some((e) => e.includes("services[0].id"))).toBe(true);
        expect(res.errors.some((e) => e.includes("brand.email"))).toBe(true);
      }

      for (const badEmail of [
        "\r\nuser@example.com\r\n",
        "user\u0000@example.com",
        "user@example.com#frag",
        "owner\u200b@example.com",
        "\ufeffowner@example.com",
        "owner@example.com\ufeff",
        "\u00a0owner@example.com",
      ]) {
        const emailCase = cloneValid();
        emailCase.brand.email = badEmail;
        const emailRes = validateSiteContent(emailCase);
        expect(emailRes.ok).toBe(false);
        if (!emailRes.ok) {
          expect(emailRes.errors.some((e) => e.includes("brand.email"))).toBe(true);
        }
      }

      const paddedAsciiEmail = cloneValid();
      paddedAsciiEmail.brand.email = "  owner@example.com  ";
      expect(validateSiteContent(paddedAsciiEmail).ok).toBe(true);

      const badPlaceholderCtrl = cloneValid();
      badPlaceholderCtrl.integrations.formspreeFormId = "YOUR_ID\r\n";
      badPlaceholderCtrl.integrations.gaMeasurementId = "YOUR_GA\n";
      const ctrlRes = validateSiteContent(badPlaceholderCtrl);
      expect(ctrlRes.ok).toBe(false);
    });

    it("validates optional service.audience and integrations.plausibleDomain", () => {
      const ok = cloneValid();
      ok.services[0].audience = "For Fans & Creators";
      ok.integrations.plausibleDomain = "rubbersuccubus.com";
      expect(validateSiteContent(ok).ok).toBe(true);

      const okEmpty = cloneValid();
      delete okEmpty.services[0].audience;
      okEmpty.integrations.plausibleDomain = "";
      expect(validateSiteContent(okEmpty).ok).toBe(true);

      const bad = cloneValid();
      (bad.services[0] as unknown as Record<string, unknown>).audience = 42;
      bad.integrations.plausibleDomain = "https://rubbersuccubus.com/bad";
      const res = validateSiteContent(bad);
      expect(res.ok).toBe(false);
      if (!res.ok) {
        expect(res.errors.some((e) => e.includes("services[0].audience"))).toBe(true);
        expect(res.errors.some((e) => e.includes("integrations.plausibleDomain"))).toBe(true);
      }
    });
  });
});
