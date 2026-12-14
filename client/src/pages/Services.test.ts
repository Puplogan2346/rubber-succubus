import { describe, it, expect } from "vitest";
import { getServiceCta } from "./Services";

describe("Services getServiceCta", () => {
  const standardService = { id: "photography", title: "Photography" };
  const customService = { id: "custom-order", title: "Custom Orders" };

  it("returns standard open labels for open commissions", () => {
    expect(getServiceCta("open", standardService)).toEqual({
      label: "Get a quote",
      ariaLabel: "Get a quote for Photography",
    });
    expect(getServiceCta("open", customService)).toEqual({
      label: "Tell me your idea",
      ariaLabel: "Tell me about your custom order",
    });
  });

  it("adapts CTA labels to waitlist across all services", () => {
    expect(getServiceCta("waitlist", standardService)).toEqual({
      label: "Join waitlist",
      ariaLabel: "Join waitlist for Photography",
    });
    expect(getServiceCta("waitlist", customService)).toEqual({
      label: "Join waitlist",
      ariaLabel: "Join waitlist for Custom Orders",
    });
  });

  it("adapts CTA labels for closed commissions across all services", () => {
    expect(getServiceCta("closed", standardService)).toEqual({
      label: "Inquire for future openings",
      ariaLabel: "Inquire for future openings for Photography",
    });
    expect(getServiceCta("closed", customService)).toEqual({
      label: "Inquire for future openings",
      ariaLabel: "Inquire for future openings for Custom Orders",
    });
  });
});
