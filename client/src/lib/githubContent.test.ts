import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import rawSiteContent from "@/config/site-content.json";
import type { SiteContent } from "@/config/contentSchema";

const prefGet = vi.fn();
const prefSet = vi.fn();
const prefRemove = vi.fn();

vi.mock("@capacitor/preferences", () => ({
  Preferences: {
    get: (...args: unknown[]) => prefGet(...args),
    set: (...args: unknown[]) => prefSet(...args),
    remove: (...args: unknown[]) => prefRemove(...args),
  },
}));

import {
  GitHubError,
  REPO,
  clearToken,
  decodeBase64,
  encodeBase64,
  fetchContent,
  getToken,
  githubErrorHint,
  isValidGitHubToken,
  saveContent,
  setToken,
} from "./githubContent";

const sampleContent = JSON.parse(JSON.stringify(rawSiteContent)) as SiteContent;

describe("githubContent", () => {
  beforeEach(() => {
    prefGet.mockReset();
    prefSet.mockReset();
    prefRemove.mockReset();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  describe("encodeBase64 / decodeBase64", () => {
    it("round-trips UTF-8 emoji, smart punctuation, and non-ASCII text", () => {
      const text = "Rubber Succubus 📸🔞𝕏🖤✨ — “Obsidian Silk” ’26 日本語";
      const encoded = encodeBase64(text);
      expect(decodeBase64(encoded)).toBe(text);
    });

    it("strips LF and CRLF line breaks from GitHub API base64 payloads", () => {
      const text = "Hello — 🖤 Rubber Succubus";
      const raw = encodeBase64(text);
      const wrapped = raw.match(/.{1,12}/g)!.join("\r\n") + "\n";
      expect(decodeBase64(wrapped)).toBe(text);
    });

    it("handles payloads larger than 150 KB without call-stack overflow", () => {
      const large = "Rubber 🖤 — ".repeat(15_000);
      expect(new TextEncoder().encode(large).byteLength).toBeGreaterThan(150_000);
      const roundTripped = decodeBase64(encodeBase64(large));
      expect(roundTripped).toBe(large);
    });
  });

  describe("githubErrorHint", () => {
    it("returns actionable hints for common status codes and empty string for others", () => {
      expect(githubErrorHint(401)).toContain("expired");
      expect(githubErrorHint(403)).toContain("Contents: Read & Write");
      expect(githubErrorHint(404)).toContain("not found");
      expect(githubErrorHint(409)).toContain("reload");
      expect(githubErrorHint(422)).toContain("branch");
      expect(githubErrorHint(500)).toBe("");
    });
  });

  describe("token storage", () => {
    it("delegates getToken, setToken, and clearToken to Capacitor Preferences", async () => {
      prefGet.mockResolvedValue({ value: "ghp_secret" });
      await expect(getToken()).resolves.toBe("ghp_secret");
      expect(prefGet).toHaveBeenCalledWith({ key: "rs-gh-pat" });

      await setToken("ghp_new");
      expect(prefSet).toHaveBeenCalledWith({ key: "rs-gh-pat", value: "ghp_new" });

      await clearToken();
      expect(prefRemove).toHaveBeenCalledWith({ key: "rs-gh-pat" });
    });

    it("isValidGitHubToken accepts printable ASCII tokens and rejects non-ASCII, whitespace, and control chars", () => {
      expect(isValidGitHubToken("github_pat_11ABC_xyz-123")).toBe(true);
      expect(isValidGitHubToken("ghp_plainASCII0123")).toBe(true);

      expect(isValidGitHubToken("")).toBe(false);
      expect(isValidGitHubToken("   ")).toBe(false);
      expect(isValidGitHubToken("github_pat_abc…")).toBe(false);
      expect(isValidGitHubToken("github_pat_abc\n")).toBe(false);
      expect(isValidGitHubToken("github_pat_abc\r\n")).toBe(false);
      expect(isValidGitHubToken("github_pat abc")).toBe(false);
      expect(isValidGitHubToken(" github_pat_abc ")).toBe(false);
      expect(isValidGitHubToken("github_pat_🖤")).toBe(false);
    });

    it("fetchContent and saveContent reject non-ASCII or control-char tokens with GitHubError before calling fetch", async () => {
      const fetchMock = vi.fn();
      vi.stubGlobal("fetch", fetchMock);

      for (const badToken of ["github_pat_abc…", "pat\r\nheader: x", "pat with spaces", ""]) {
        await expect(fetchContent(badToken)).rejects.toSatisfy(
          (err: unknown) =>
            err instanceof GitHubError &&
            err.status === 0 &&
            /plain ASCII token/i.test(err.message)
        );
        await expect(saveContent(badToken, sampleContent, "sha1")).rejects.toSatisfy(
          (err: unknown) =>
            err instanceof GitHubError &&
            err.status === 0 &&
            /plain ASCII token/i.test(err.message)
        );
      }
      expect(fetchMock).not.toHaveBeenCalled();
    });
  });

  describe("fetchContent", () => {
    it("requests with cache: no-store and decodes UTF-8 base64 content", async () => {
      const b64 = encodeBase64(JSON.stringify(sampleContent));
      const fetchMock = vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ content: `${b64.slice(0, 20)}\n${b64.slice(20)}`, sha: "abc123" }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
      );
      vi.stubGlobal("fetch", fetchMock);

      const res = await fetchContent("pat_123");
      expect(res.sha).toBe("abc123");
      expect(res.content.brand.name).toBe(sampleContent.brand.name);

      expect(fetchMock).toHaveBeenCalledTimes(1);
      const [url, init] = fetchMock.mock.calls[0];
      expect(url).toContain(`/repos/${REPO.owner}/${REPO.name}/contents/${REPO.path}?ref=${REPO.branch}`);
      expect(init.cache).toBe("no-store");
      expect(init.headers).toMatchObject({
        Authorization: "Bearer pat_123",
        Accept: "application/vnd.github+json",
      });
    });

    it("throws GitHubError with status and hint for 401/403/404/409 including non-JSON bodies", async () => {
      for (const status of [401, 403, 404, 409]) {
        const fetchMock = vi
          .fn()
          .mockResolvedValue(new Response("plain text error", { status }));
        vi.stubGlobal("fetch", fetchMock);

        await expect(fetchContent("bad_pat")).rejects.toSatisfy((err: unknown) => {
          return (
            err instanceof GitHubError &&
            err.name === "GitHubError" &&
            err.status === status &&
            err.message.includes(githubErrorHint(status))
          );
        });
      }
    });

    it("throws GitHubError with non-empty HTTP status message on non-JSON 500/502 and empty JSON 503", async () => {
      for (const [status, body, contentType] of [
        [500, "<html><body>500 Internal Server Error</body></html>", "text/html"],
        [502, "<html><body>502 Bad Gateway</body></html>", "text/html"],
        [503, JSON.stringify({}), "application/json"],
      ] as const) {
        const fetchMock = vi.fn().mockResolvedValue(
          new Response(body, { status, headers: { "Content-Type": contentType } })
        );
        vi.stubGlobal("fetch", fetchMock);

        await expect(fetchContent("pat_123")).rejects.toSatisfy(
          (err: unknown) =>
            err instanceof GitHubError &&
            err.status === status &&
            err.message.trim().length > 0 &&
            err.message.includes(String(status))
        );
      }
    });

    it("throws GitHubError on HTTP 200 with invalid JSON, empty/whitespace sha, or invalid content", async () => {
      const malformedPayloads: [string, string][] = [
        ["invalid json", "<html>ok</html>"],
        ["missing sha", JSON.stringify({ content: encodeBase64("{}") })],
        ["whitespace sha", JSON.stringify({ content: encodeBase64("{}"), sha: "   " })],
        ["missing content", JSON.stringify({ sha: "abc123" })],
        ["invalid decoded JSON", JSON.stringify({ content: encodeBase64("not-json"), sha: "abc123" })],
        ["non-object decoded JSON", JSON.stringify({ content: encodeBase64("[]"), sha: "abc123" })],
      ];

      for (const [, rawBody] of malformedPayloads) {
        const fetchMock = vi.fn().mockResolvedValue(
          new Response(rawBody, { status: 200, headers: { "Content-Type": "application/json" } })
        );
        vi.stubGlobal("fetch", fetchMock);

        await expect(fetchContent("pat_123")).rejects.toSatisfy(
          (err: unknown) =>
            err instanceof GitHubError &&
            err.status === 200 &&
            err.message.trim().length > 0
        );
      }
    });
  });

  describe("saveContent", () => {
    it("PUTs base64-encoded JSON with trailing newline and returns the new sha", async () => {
      const fetchMock = vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ content: { sha: "newsha999" } }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
      );
      vi.stubGlobal("fetch", fetchMock);

      const res = await saveContent("pat_123", sampleContent, "oldsha111");
      expect(res).toEqual({ sha: "newsha999" });

      const [, init] = fetchMock.mock.calls[0];
      expect(init.method).toBe("PUT");
      expect(init.headers).toMatchObject({
        Authorization: "Bearer pat_123",
        "Content-Type": "application/json",
      });
      const payload = JSON.parse(init.body as string);
      expect(payload.sha).toBe("oldsha111");
      expect(payload.branch).toBe("main");
      const decoded = decodeBase64(payload.content);
      expect(decoded.endsWith("\n")).toBe(true);
      expect(JSON.parse(decoded)).toEqual(sampleContent);
    });

    it("throws GitHubError(409) on conflict", async () => {
      const fetchMock = vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ message: "does not match" }), { status: 409 })
      );
      vi.stubGlobal("fetch", fetchMock);

      await expect(saveContent("pat_123", sampleContent, "stale")).rejects.toSatisfy(
        (err: unknown) =>
          err instanceof GitHubError &&
          err.status === 409 &&
          err.message.includes("does not match") &&
          err.message.includes("reload")
      );
    });

    it("throws GitHubError with non-empty status message on non-JSON HTTP 500/502", async () => {
      for (const status of [500, 502]) {
        const fetchMock = vi.fn().mockResolvedValue(
          new Response(`<html><body>${status} Error</body></html>`, {
            status,
            headers: { "Content-Type": "text/html" },
          })
        );
        vi.stubGlobal("fetch", fetchMock);

        await expect(saveContent("pat_123", sampleContent, "sha1")).rejects.toSatisfy(
          (err: unknown) =>
            err instanceof GitHubError &&
            err.status === status &&
            err.message.trim().length > 0 &&
            err.message.includes(String(status))
        );
      }
    });

    it("throws GitHubError on HTTP 200 with missing/empty sha or invalid JSON instead of TypeError or undefined sha", async () => {
      const malformedPayloads = [
        "{}",
        JSON.stringify({ content: {} }),
        JSON.stringify({ content: { sha: "" } }),
        JSON.stringify({ content: { sha: "  " } }),
        JSON.stringify({ content: null }),
        "<html>not json</html>",
      ];

      for (const rawBody of malformedPayloads) {
        const fetchMock = vi.fn().mockResolvedValue(
          new Response(rawBody, { status: 200, headers: { "Content-Type": "application/json" } })
        );
        vi.stubGlobal("fetch", fetchMock);

        await expect(saveContent("pat_123", sampleContent, "sha1")).rejects.toSatisfy(
          (err: unknown) =>
            err instanceof GitHubError &&
            err.status === 200 &&
            err.message.trim().length > 0
        );
      }
    });
  });
});
