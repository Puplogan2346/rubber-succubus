import { describe, it, expect, vi, beforeEach } from "vitest";
import { isAgeGateExempt, normalizePathname, routeImports } from "./routes";

describe("routes helpers", () => {
  describe("normalizePathname", () => {
    it("preserves root and strips trailing slashes, query strings, and hashes", () => {
      expect(normalizePathname("/")).toBe("/");
      expect(normalizePathname("///")).toBe("/");
      expect(normalizePathname("/privacy")).toBe("/privacy");
      expect(normalizePathname("/privacy/")).toBe("/privacy");
      expect(normalizePathname("/privacy///")).toBe("/privacy");
      expect(normalizePathname("/privacy/?a=1#section")).toBe("/privacy");
      expect(normalizePathname("/services#top")).toBe("/services");
    });
  });

  describe("isAgeGateExempt", () => {
    it("exempts /privacy, /terms, and /2257 regardless of trailing slash or casing", () => {
      expect(isAgeGateExempt("/privacy")).toBe(true);
      expect(isAgeGateExempt("/privacy/")).toBe(true);
      expect(isAgeGateExempt("/PRIVACY/")).toBe(true);
      expect(isAgeGateExempt("/privacy/?utm_source=x")).toBe(true);
      expect(isAgeGateExempt("/terms")).toBe(true);
      expect(isAgeGateExempt("/terms/")).toBe(true);
      expect(isAgeGateExempt("/TERMS/")).toBe(true);
      expect(isAgeGateExempt("/2257")).toBe(true);
      expect(isAgeGateExempt("/2257/")).toBe(true);
    });

    it("does not exempt non-compliance routes or prefix lookalikes", () => {
      expect(isAgeGateExempt("/")).toBe(false);
      expect(isAgeGateExempt("/services")).toBe(false);
      expect(isAgeGateExempt("/admin")).toBe(false);
      expect(isAgeGateExempt("/privacy/extra")).toBe(false);
      expect(isAgeGateExempt("/22570")).toBe(false);
      expect(isAgeGateExempt("/terms-of-service")).toBe(false);
    });
  });

  describe("prefetchRoute", () => {
    beforeEach(() => {
      vi.resetModules();
    });

    it("registers /privacy, /terms, and /2257 loaders resolving to the Legal page module", async () => {
      for (const path of ["/privacy", "/terms", "/2257"]) {
        expect(typeof routeImports[path]).toBe("function");
        const mod = (await routeImports[path]()) as { default?: unknown };
        expect(typeof mod.default).toBe("function");
      }
    });

    it("prefetches normalized legal routes once and ignores unregistered paths", async () => {
      const fresh = await import("./routes");
      const privacySpy = vi.spyOn(fresh.routeImports, "/privacy").mockResolvedValue({});
      const termsSpy = vi.spyOn(fresh.routeImports, "/terms").mockResolvedValue({});
      const complianceSpy = vi.spyOn(fresh.routeImports, "/2257").mockResolvedValue({});

      fresh.prefetchRoute("/privacy/");
      fresh.prefetchRoute("/privacy?ref=footer");
      fresh.prefetchRoute("/terms#top");
      fresh.prefetchRoute("/2257/");
      fresh.prefetchRoute("/nonexistent");

      expect(privacySpy).toHaveBeenCalledTimes(1);
      expect(termsSpy).toHaveBeenCalledTimes(1);
      expect(complianceSpy).toHaveBeenCalledTimes(1);
    });

    it("allows retry if a legal route prefetch rejects", async () => {
      const fresh = await import("./routes");
      const spy = vi
        .spyOn(fresh.routeImports, "/privacy")
        .mockRejectedValueOnce(new Error("offline"))
        .mockResolvedValueOnce({});

      fresh.prefetchRoute("/privacy");
      await Promise.resolve();
      await Promise.resolve();

      fresh.prefetchRoute("/privacy");
      expect(spy).toHaveBeenCalledTimes(2);
    });

    it("ignores Object.prototype keys like toString, constructor, and __proto__ without throwing", async () => {
      const fresh = await import("./routes");
      for (const protoKey of [
        "toString",
        "constructor",
        "__proto__",
        "valueOf",
        "hasOwnProperty",
      ]) {
        expect(() => fresh.prefetchRoute(protoKey)).not.toThrow();
      }
    });
  });
});
