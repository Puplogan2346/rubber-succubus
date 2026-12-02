import { describe, it, expect, vi, beforeEach } from "vitest";
import { isAgeGateExempt, normalizePathname, resolvePrefetchKey, routeImports } from "./routes";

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

    it("registers /checkout/:serviceId loader resolving to the Checkout page module", async () => {
      expect(typeof routeImports["/checkout/:serviceId"]).toBe("function");
      const mod = (await routeImports["/checkout/:serviceId"]()) as { default?: unknown };
      expect(typeof mod.default).toBe("function");
    });

    it("deduplicates /checkout/:serviceId prefetches across distinct service IDs", async () => {
      const fresh = await import("./routes");
      const checkoutSpy = vi
        .spyOn(fresh.routeImports, "/checkout/:serviceId")
        .mockResolvedValue({});

      fresh.prefetchRoute("/checkout/photography");
      fresh.prefetchRoute("/checkout/videography/");
      fresh.prefetchRoute("/checkout/social-content?ref=services#cta");

      expect(checkoutSpy).toHaveBeenCalledTimes(1);
    });

    it("retries /checkout/:serviceId prefetch after a failed load", async () => {
      const fresh = await import("./routes");
      const checkoutSpy = vi
        .spyOn(fresh.routeImports, "/checkout/:serviceId")
        .mockRejectedValueOnce(new Error("offline"))
        .mockResolvedValueOnce({});

      fresh.prefetchRoute("/checkout/photography");
      await Promise.resolve();
      await Promise.resolve();

      fresh.prefetchRoute("/checkout/videography");
      expect(checkoutSpy).toHaveBeenCalledTimes(2);
    });

    it("does not prefetch bare /checkout, nested /checkout/a/b, or prefix lookalikes", async () => {
      const fresh = await import("./routes");
      const checkoutSpy = vi
        .spyOn(fresh.routeImports, "/checkout/:serviceId")
        .mockResolvedValue({});

      fresh.prefetchRoute("/checkout");
      fresh.prefetchRoute("/checkout/");
      fresh.prefetchRoute("/checkout/a/b");
      fresh.prefetchRoute("/checkout-other");

      expect(checkoutSpy).toHaveBeenCalledTimes(0);
    });
  });

  describe("resolvePrefetchKey", () => {
    it("maps single-segment /checkout/:serviceId variants to the shared route key", () => {
      expect(resolvePrefetchKey("/checkout/photography")).toBe("/checkout/:serviceId");
      expect(resolvePrefetchKey("/checkout/photography/")).toBe("/checkout/:serviceId");
      expect(resolvePrefetchKey("/checkout/photography//")).toBe("/checkout/:serviceId");
      expect(resolvePrefetchKey("/checkout/custom-order?ref=card#form")).toBe(
        "/checkout/:serviceId"
      );
      expect(resolvePrefetchKey("/services/")).toBe("/services");
    });

    it("returns undefined for bare /checkout, multi-segment checkout paths, unknown routes, and prototype keys", () => {
      expect(resolvePrefetchKey("/checkout")).toBeUndefined();
      expect(resolvePrefetchKey("/checkout/")).toBeUndefined();
      expect(resolvePrefetchKey("/checkout/a/b")).toBeUndefined();
      expect(resolvePrefetchKey("/checkout-extra")).toBeUndefined();
      expect(resolvePrefetchKey("/unknown")).toBeUndefined();
      expect(resolvePrefetchKey("/admin")).toBeUndefined();
      expect(resolvePrefetchKey("toString")).toBeUndefined();
      expect(resolvePrefetchKey("__proto__")).toBeUndefined();
    });
  });
});
