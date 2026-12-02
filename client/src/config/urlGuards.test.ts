import { describe, it, expect } from "vitest";
import * as urlGuards from "./urlGuards";
import * as contentSchema from "./contentSchema";

describe("urlGuards leaf module and contentSchema re-export parity", () => {
  it("re-exports all 5 public guard functions from contentSchema with strict reference identity", () => {
    expect(contentSchema.isSafeHttpUrl).toBe(urlGuards.isSafeHttpUrl);
    expect(contentSchema.isSafeHref).toBe(urlGuards.isSafeHref);
    expect(contentSchema.isValidFormspreeFormId).toBe(urlGuards.isValidFormspreeFormId);
    expect(contentSchema.isValidGaMeasurementId).toBe(urlGuards.isValidGaMeasurementId);
    expect(contentSchema.isValidPlausibleDomain).toBe(urlGuards.isValidPlausibleDomain);
  });

  describe("CONTROL_CHARS and isPlaceholder", () => {
    it("detects ASCII control characters without matching printable ASCII", () => {
      expect(urlGuards.CONTROL_CHARS.test("\u0000")).toBe(true);
      expect(urlGuards.CONTROL_CHARS.test("\u001f")).toBe(true);
      expect(urlGuards.CONTROL_CHARS.test("\u007f")).toBe(true);
      expect(urlGuards.CONTROL_CHARS.test(" ~")).toBe(false);
    });

    it("identifies YOUR_ placeholders case-sensitively after trimming", () => {
      expect(urlGuards.isPlaceholder("YOUR_KEY")).toBe(true);
      expect(urlGuards.isPlaceholder("  YOUR_GA4_ID  ")).toBe(true);
      expect(urlGuards.isPlaceholder("your_key")).toBe(false);
      expect(urlGuards.isPlaceholder("G-123")).toBe(false);
    });
  });

  describe("isSafeHttpUrl", () => {
    it("accepts valid http(s) URLs including query params, fragments, and ports", () => {
      const valid = [
        "https://rubbersuccubus.com",
        "http://example.com/path?a=1#b",
        "  HTTPS://ONLYFANS.COM/rubber_succubus  ",
        "https://calendar.google.com/calendar/embed?src=abc%40group.calendar.google.com&ctz=UTC",
        "https://pay.example.com:8443/checkout",
      ];
      for (const value of valid) {
        expect(urlGuards.isSafeHttpUrl(value), value).toBe(true);
      }
    });

    it("rejects empty, relative, non-http(s), malformed, placeholder, and control-char URLs", () => {
      const invalid = [
        "",
        "   ",
        "/services",
        "//evil.com",
        "///evil.com",
        "/\\evil.com",
        "javascript:alert(1)",
        "JAVASCRIPT:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "vbscript:msgbox(1)",
        "file:///etc/passwd",
        "ftp://calendar.example.com",
        "mailto:owner@example.com",
        "https:evil.com",
        "http:evil.com",
        "https://",
        "YOUR_GOOGLE_CALENDAR_EMBED_SRC",
        "\u0000https://ok.com",
        "https://ok.com\u007f",
        "https://ok.com/bad\npath",
        "https://ok.com\r\n",
        "\r\nhttps://ok.com",
        "\thttps://ok.com",
        "https://ok.com\t",
      ];
      for (const value of invalid) {
        expect(urlGuards.isSafeHttpUrl(value), JSON.stringify(value)).toBe(false);
      }
    });
  });

  describe("isSafeHref", () => {
    it("accepts safe single-slash internal paths and valid http(s) URLs", () => {
      const valid = [
        "/",
        "/connect",
        "/gallery/shot-01.webp",
        "/checkout/photography?src=banner#top",
        "  /gallery  ",
        "https://onlyfans.com/rubber_succubus",
        "http://example.com/gift",
      ];
      for (const value of valid) {
        expect(urlGuards.isSafeHref(value), value).toBe(true);
      }
    });

    it("rejects empty, bare, protocol-relative, backslash, whitespace, control-char, and unsafe scheme hrefs", () => {
      const invalid = [
        "",
        "   ",
        "#",
        "connect",
        "//evil.com",
        "///evil.com",
        "/\\evil.com",
        "/has space",
        "/has\ttab",
        "/bad\nroute",
        "\r\n/services",
        "/services\u0000",
        "/services\u007f",
        "https://ok.com\r\n",
        "https:evil.com",
        "javascript:alert(1)",
        "data:text/html,hi",
        "vbscript:x",
        "YOUR_WELCOME_GIFT_URL",
      ];
      for (const value of invalid) {
        expect(urlGuards.isSafeHref(value), JSON.stringify(value)).toBe(false);
      }
    });
  });

  describe("isValidFormspreeFormId", () => {
    it("accepts clean Formspree IDs", () => {
      expect(urlGuards.isValidFormspreeFormId("xabcdefg")).toBe(true);
      expect(urlGuards.isValidFormspreeFormId("  my_form-01  ")).toBe(true);
      expect(urlGuards.isValidFormspreeFormId("A1_b2-C3")).toBe(true);
    });

    it("rejects undefined, empty, placeholders, URLs, path separators, query/fragments, and control chars", () => {
      const invalid: Array<string | undefined> = [
        undefined,
        "",
        "   ",
        "YOUR_FORMSPREE_FORM_ID",
        "  YOUR_ID  ",
        "https://formspree.io/f/xabcdefg",
        "../evil",
        "a/b",
        "xabc?x=1",
        "xabc#frag",
        "x abc",
        "xabcdefg\r\n",
        "\u0000xabcdefg",
        "xabcdefg\u007f",
      ];
      for (const value of invalid) {
        expect(urlGuards.isValidFormspreeFormId(value), JSON.stringify(value)).toBe(false);
      }
    });
  });

  describe("isValidGaMeasurementId", () => {
    it("accepts valid G-, GT-, AW-, and DC- tag IDs", () => {
      for (const value of [
        "G-TEST123456",
        "  g-abc123  ",
        "GT-XYZ999",
        "AW-123456789",
        "DC-998877",
      ]) {
        expect(urlGuards.isValidGaMeasurementId(value), value).toBe(true);
      }
    });

    it("rejects undefined, empty, placeholders, legacy/invalid prefixes, injection attempts, and control chars", () => {
      const invalid: Array<string | undefined> = [
        undefined,
        "",
        "   ",
        "YOUR_GA4_MEASUREMENT_ID",
        "UA-12345-1",
        "GTM-ABC123",
        "G-",
        "G-123_456",
        "not-a-ga-id<script>",
        "G-TEST123&evil=1",
        "G-TEST123\r\n",
        "\tG-TEST123",
      ];
      for (const value of invalid) {
        expect(urlGuards.isValidGaMeasurementId(value), JSON.stringify(value)).toBe(false);
      }
    });
  });

  describe("isValidPlausibleDomain", () => {
    it("accepts valid hostnames up to 253 characters", () => {
      const maxValidDomain = `${"a".repeat(61)}.${"b".repeat(61)}.${"c".repeat(61)}.${"d".repeat(61)}.co.uk`;
      expect(maxValidDomain.length).toBe(253);

      for (const value of [
        "rubbersuccubus.com",
        "  sub.rubbersuccubus.com  ",
        "a.co",
        "my-site-01.example.co.uk",
        "RUBBERSUCCUBUS.COM",
        maxValidDomain,
      ]) {
        expect(urlGuards.isValidPlausibleDomain(value), value).toBe(true);
      }
    });

    it("rejects undefined, placeholders, schemes, paths, ports, malformed labels, control chars, and >253 chars", () => {
      const labelTooLong = `${"a".repeat(64)}.com`;
      const domainTooLong = `${"a".repeat(63)}.${"b".repeat(63)}.${"c".repeat(63)}.${"d".repeat(58)}.com`;
      expect(domainTooLong.length).toBe(254);

      const invalid: Array<string | undefined> = [
        undefined,
        "",
        "   ",
        "YOUR_PLAUSIBLE_DOMAIN",
        "localhost",
        "rubbersuccubus",
        "https://rubbersuccubus.com",
        "rubbersuccubus.com/path",
        "rubbersuccubus.com:443",
        "-bad.com",
        "bad-.com",
        "bad..com",
        "bad.c",
        "bad domain.com",
        "rubbersuccubus.com\r\n",
        "\u0000rubbersuccubus.com",
        labelTooLong,
        domainTooLong,
      ];
      for (const value of invalid) {
        expect(urlGuards.isValidPlausibleDomain(value), JSON.stringify(value)).toBe(false);
      }
    });
  });
});
