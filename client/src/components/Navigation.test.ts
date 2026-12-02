import { describe, it, expect } from "vitest";
import { COMMISSION_CHIP, getCommissionChip } from "./Navigation";

describe("Navigation helpers", () => {
  describe("getCommissionChip", () => {
    it("returns open chip with ping enabled for open status", () => {
      expect(getCommissionChip("open")).toEqual({
        chip: COMMISSION_CHIP.open,
        shouldPing: true,
      });
    });

    it("returns waitlist chip with ping enabled for waitlist status", () => {
      expect(getCommissionChip("waitlist")).toEqual({
        chip: COMMISSION_CHIP.waitlist,
        shouldPing: true,
      });
    });

    it("returns closed chip with ping disabled and WCAG AA red-400 text", () => {
      const result = getCommissionChip("closed");
      expect(result).toEqual({
        chip: COMMISSION_CHIP.closed,
        shouldPing: false,
      });
      expect(result.chip.text).toBe("text-red-400");
    });

    it("falls back safely to open chip for unknown and prototype keys", () => {
      for (const status of ["", "paused", "OPEN", "toString", "__proto__", "constructor"]) {
        expect(getCommissionChip(status)).toEqual({
          chip: COMMISSION_CHIP.open,
          shouldPing: true,
        });
      }
    });
  });
});
