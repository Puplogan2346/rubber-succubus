import { describe, it, expect } from "vitest";
import {
  GEAR_STYLES,
  buildCustomOrderFormspreePayload,
  buildCustomOrderMailtoDraft,
  composeCustomOrderBrief,
} from "./CustomOrder";

describe("CustomOrder helpers", () => {
  it("exposes all 8 gay-rubber / latex gear & style chips", () => {
    expect(GEAR_STYLES).toEqual([
      "Catsuit",
      "Hood / Mask",
      "Heavy Rubber",
      "Shine / Oil",
      "Harness / Gear",
      "Encasement",
      "Solo",
      "Collab",
    ]);
  });

  describe("composeCustomOrderBrief", () => {
    it("includes gearStyles and trimmed boundaries when provided", () => {
      const body = composeCustomOrderBrief({
        formatLabel: "Video",
        vibes: ["Shiny", "Dark"],
        gearStyles: ["Catsuit", "Hood / Mask", "Shine / Oil"],
        boundaries: "  No face shown  ",
        budget: "$250–$500",
        timeline: "Within a month",
        brief: "  Glossy rubber catsuit reveal in studio lighting.  ",
        name: "  Alex  ",
        email: "  alex@example.com  ",
      });

      expect(body).toBe(
        [
          "Format: Video",
          "Vibe: Shiny, Dark",
          "Gear & Style: Catsuit, Hood / Mask, Shine / Oil",
          "Budget: $250–$500",
          "Timeline: Within a month",
          "Boundaries / Hard Limits: No face shown",
          "",
          "The brief:",
          "Glossy rubber catsuit reveal in studio lighting.",
          "",
          "Name: Alex",
          "Email: alex@example.com",
        ].join("\n")
      );
    });

    it("falls back cleanly when vibes, gearStyles, and boundaries are omitted", () => {
      const body = composeCustomOrderBrief({
        formatLabel: "Photo Set",
        vibes: [],
        gearStyles: [],
        boundaries: "   ",
        budget: "Let's talk",
        timeline: "No rush",
        brief: "Classic black latex portrait set.",
        name: "Sam",
        email: "sam@example.com",
      });

      expect(body).toContain("Vibe: (open to your take)");
      expect(body).toContain("Gear & Style: (none specified)");
      expect(body).not.toContain("Boundaries / Hard Limits:");
    });
  });

  describe("buildCustomOrderFormspreePayload", () => {
    it("emits trimmed structured fields plus composed message", () => {
      const input = {
        formatLabel: "Photo Set",
        vibes: ["Shiny", "Dominant"],
        gearStyles: ["Heavy Rubber", "Harness / Gear"],
        boundaries: "  Keep anonymous  ",
        budget: "$500+",
        timeline: "Within 2 weeks",
        brief: "  Heavy rubber gear portraits.  ",
        name: "  Jordan  ",
        email: "  jordan@example.com  ",
      };

      const payload = buildCustomOrderFormspreePayload(input);
      expect(payload).toEqual({
        name: "Jordan",
        email: "jordan@example.com",
        subject: "Custom Order Brief: Photo Set",
        format: "Photo Set",
        vibes: "Shiny, Dominant",
        gearStyles: "Heavy Rubber, Harness / Gear",
        boundaries: "Keep anonymous",
        budget: "$500+",
        timeline: "Within 2 weeks",
        message: composeCustomOrderBrief(input),
      });
    });
  });

  describe("buildCustomOrderMailtoDraft", () => {
    it("produces URI-encoded mailtoHref and paste-ready copyText", () => {
      const draft = buildCustomOrderMailtoDraft({
        formatLabel: "Video",
        vibes: ["Dark"],
        gearStyles: ["Encasement", "Solo"],
        boundaries: "Private delivery only",
        budget: "$250–$500",
        timeline: "No rush",
        brief: "Full encasement slow shine clip.",
        name: "Casey",
        email: "casey@example.com",
        recipientEmail: "owner@example.com",
      });

      expect(draft.to).toBe("owner@example.com");
      expect(draft.subject).toBe("Custom Order Brief: Video");
      expect(draft.mailtoHref).toBe(
        `mailto:owner@example.com?subject=${encodeURIComponent("Custom Order Brief: Video")}&body=${encodeURIComponent(draft.body)}`
      );
      expect(draft.copyText).toBe(
        `To: owner@example.com\nSubject: Custom Order Brief: Video\n\n${draft.body}`
      );
    });
  });
});
