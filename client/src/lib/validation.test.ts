import { describe, it, expect } from "vitest";
import { emailError, isValidEmail, requiredText } from "./validation";

describe("validation helpers", () => {
  describe("isValidEmail", () => {
    it("accepts valid emails including plus tags, subdomains, and surrounding whitespace", () => {
      expect(isValidEmail("user@example.com")).toBe(true);
      expect(isValidEmail("fan+rubber@sub.domain.co.uk")).toBe(true);
      expect(isValidEmail("  user@example.com  ")).toBe(true);
      expect(isValidEmail("\tuser@example.com\n")).toBe(true);
    });

    it("rejects malformed emails and internal whitespace", () => {
      expect(isValidEmail("")).toBe(false);
      expect(isValidEmail("   ")).toBe(false);
      expect(isValidEmail("user name@example.com")).toBe(false);
      expect(isValidEmail("missing-at.com")).toBe(false);
      expect(isValidEmail("user@nodot")).toBe(false);
      expect(isValidEmail("a@@example.com")).toBe(false);
      expect(isValidEmail("@example.com")).toBe(false);
      expect(isValidEmail("user@")).toBe(false);
    });
  });

  describe("emailError", () => {
    it("returns required message for empty or whitespace-only values", () => {
      expect(emailError("")).toBe("Email is required");
      expect(emailError("   \t\n  ")).toBe("Email is required");
    });

    it("returns invalid format message for malformed emails", () => {
      expect(emailError("bad@")).toBe("Please enter a valid email address");
      expect(emailError("not an email")).toBe("Please enter a valid email address");
    });

    it("returns undefined for valid emails including pasted whitespace", () => {
      expect(emailError("ok@example.com")).toBeUndefined();
      expect(emailError("  ok@example.com  ")).toBeUndefined();
    });
  });

  describe("requiredText", () => {
    it("requires non-whitespace text", () => {
      expect(requiredText("", "Name")).toBe("Name is required");
      expect(requiredText("   ", "Name")).toBe("Name is required");
    });

    it("enforces trimmed minimum length", () => {
      expect(requiredText(" a ", "Message", 2)).toBe("Message must be at least 2 characters");
      expect(requiredText(" ab ", "Message", 2)).toBeUndefined();
    });

    it("passes valid text with default minLength", () => {
      expect(requiredText("Rubber", "Name")).toBeUndefined();
    });
  });
});
