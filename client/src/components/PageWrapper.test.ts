import { describe, it, expect, vi } from "vitest";
import { copyTextToClipboard, scrollStepToTop, type ClipboardEnv } from "./PageWrapper";

describe("PageWrapper shared helpers", () => {
  describe("scrollStepToTop", () => {
    it("uses instant scroll behavior when supported", () => {
      const scrollTo = vi.fn();
      scrollStepToTop({ scrollTo } as unknown as Pick<Window, "scrollTo">);
      expect(scrollTo).toHaveBeenCalledTimes(1);
      expect(scrollTo).toHaveBeenCalledWith({ top: 0, left: 0, behavior: "instant" });
    });

    it("falls back to numeric scrollTo(0, 0) on Safari 14 TypeError", () => {
      const scrollTo = vi.fn((arg: unknown) => {
        if (typeof arg === "object" && arg !== null) {
          throw new TypeError("Invalid ScrollBehavior");
        }
      });
      scrollStepToTop({ scrollTo } as unknown as Pick<Window, "scrollTo">);
      expect(scrollTo).toHaveBeenCalledTimes(2);
      expect(scrollTo).toHaveBeenNthCalledWith(1, { top: 0, left: 0, behavior: "instant" });
      expect(scrollTo).toHaveBeenNthCalledWith(2, 0, 0);
    });

    it("is a safe no-op when window is unavailable", () => {
      expect(() => scrollStepToTop(undefined)).not.toThrow();
    });
  });

  describe("copyTextToClipboard", () => {
    it("uses navigator.clipboard.writeText when available", async () => {
      const writeText = vi.fn().mockResolvedValue(undefined);
      const ok = await copyTextToClipboard("hello world", {
        clipboard: { writeText },
        doc: undefined,
      });
      expect(ok).toBe(true);
      expect(writeText).toHaveBeenCalledWith("hello world");
    });

    it("falls back to offscreen readonly textarea + execCommand when clipboard rejects", async () => {
      const writeText = vi.fn().mockRejectedValue(new Error("Permission denied"));
      const removed = vi.fn();
      const setAttribute = vi.fn();
      const focus = vi.fn();
      const select = vi.fn();
      const setSelectionRange = vi.fn();
      const appendChild = vi.fn();
      const execCommand = vi.fn().mockReturnValue(true);

      const created = {
        value: "",
        style: {} as Record<string, string>,
        setAttribute,
        focus,
        select,
        setSelectionRange,
        remove: removed,
      };

      const env: ClipboardEnv = {
        clipboard: { writeText },
        doc: {
          body: { appendChild },
          createElement: vi.fn().mockReturnValue(created),
          execCommand,
        },
      };

      const ok = await copyTextToClipboard("draft body", env);
      expect(ok).toBe(true);
      expect(created.value).toBe("draft body");
      expect(setAttribute).toHaveBeenCalledWith("readonly", "");
      expect(created.style.fontSize).toBe("16px");
      expect(created.style.position).toBe("fixed");
      expect(appendChild).toHaveBeenCalledWith(created);
      expect(focus).toHaveBeenCalledTimes(1);
      expect(select).toHaveBeenCalledTimes(1);
      expect(setSelectionRange).toHaveBeenCalledWith(0, "draft body".length);
      expect(execCommand).toHaveBeenCalledWith("copy");
      expect(removed).toHaveBeenCalledTimes(1);
    });

    it("falls back cleanly when clipboard is undefined and uses parentNode.removeChild if remove is absent", async () => {
      const removeChild = vi.fn();
      const created = {
        value: "",
        style: {} as Record<string, string>,
        setAttribute: vi.fn(),
        focus: vi.fn(),
        select: vi.fn(),
        parentNode: { removeChild },
      };

      const ok = await copyTextToClipboard("abc", {
        clipboard: undefined,
        doc: {
          body: { appendChild: vi.fn() },
          createElement: vi.fn().mockReturnValue(created),
          execCommand: vi.fn().mockReturnValue(true),
        },
      });

      expect(ok).toBe(true);
      expect(removeChild).toHaveBeenCalledWith(created);
    });

    it("returns false and still removes textarea in finally when execCommand throws or fails", async () => {
      const removed = vi.fn();
      const created = {
        value: "",
        style: {} as Record<string, string>,
        setAttribute: vi.fn(),
        focus: vi.fn(),
        select: vi.fn(),
        remove: removed,
      };

      const okThrow = await copyTextToClipboard("fail", {
        clipboard: { writeText: vi.fn().mockRejectedValue(new Error("denied")) },
        doc: {
          body: { appendChild: vi.fn() },
          createElement: vi.fn().mockReturnValue(created),
          execCommand: vi.fn(() => {
            throw new Error("execCommand unavailable");
          }),
        },
      });

      expect(okThrow).toBe(false);
      expect(removed).toHaveBeenCalledTimes(1);

      const okNoEnv = await copyTextToClipboard("fail", {
        clipboard: undefined,
        doc: undefined,
      });
      expect(okNoEnv).toBe(false);
    });
  });
});
