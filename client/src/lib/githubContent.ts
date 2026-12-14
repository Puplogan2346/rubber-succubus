/**
 * GitHub Contents API client for the in-app admin editor.
 *
 * The editor (pages/Admin.tsx) reads site-content.json straight from the
 * repo, lets the owner edit it on their phone, and commits the change back.
 * A push to main kicks off the existing Netlify / GitHub Pages deploys, so
 * the live site — and therefore the app, which loads the live site —
 * updates a minute or two later.
 *
 * Auth is a fine-grained personal access token (Contents: Read & Write on
 * this repo only), stored on-device via Capacitor Preferences (native
 * UserDefaults in the app, localStorage on web/dev).
 */
import { Preferences } from "@capacitor/preferences";
import { CONTENT_PATH } from "@/config/site";
import type { SiteContent } from "@/config/contentSchema";

export type { SiteContent };

export const REPO = {
  owner: "puplogan2346",
  name: "rubber-succubus",
  branch: "main",
  path: CONTENT_PATH,
} as const;

const API_URL = `https://api.github.com/repos/${REPO.owner}/${REPO.name}/contents/${REPO.path}`;
const TOKEN_KEY = "rs-gh-pat";

// ─── Token storage ────────────────────────────────────────────────────────────

export async function getToken(): Promise<string | null> {
  const { value } = await Preferences.get({ key: TOKEN_KEY });
  return value;
}

export async function setToken(token: string): Promise<void> {
  await Preferences.set({ key: TOKEN_KEY, value: token });
}

export async function clearToken(): Promise<void> {
  await Preferences.remove({ key: TOKEN_KEY });
}

// ─── UTF-8-safe base64 (content contains emoji) ───────────────────────────────

export function decodeBase64(b64: string): string {
  const bin = atob(b64.replace(/\s+/g, ""));
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) {
    bytes[i] = bin.charCodeAt(i);
  }
  return new TextDecoder().decode(bytes);
}

export function encodeBase64(text: string): string {
  const bytes = new TextEncoder().encode(text);
  const CHUNK = 0x8000;
  const parts: string[] = [];
  for (let i = 0; i < bytes.length; i += CHUNK) {
    const end = Math.min(i + CHUNK, bytes.length);
    let chunk = "";
    for (let j = i; j < end; j++) {
      chunk += String.fromCharCode(bytes[j]);
    }
    parts.push(chunk);
  }
  return btoa(parts.join(""));
}

const VALID_GITHUB_TOKEN_RE = /^[\x21-\x7E]+$/;

/**
 * Returns true only for non-empty printable ASCII tokens without spaces,
 * control characters, or non-ASCII code points (such as Unicode "…") that
 * cause browser fetch() / WebKit Header TypeErrors.
 */
export function isValidGitHubToken(token: string): boolean {
  return VALID_GITHUB_TOKEN_RE.test(token);
}

// ─── Contents API ─────────────────────────────────────────────────────────────

function headers(token: string): HeadersInit {
  if (!isValidGitHubToken(token)) {
    throw new GitHubError(
      "Invalid GitHub token format — sign out and re-enter a plain ASCII token.",
      0
    );
  }
  return {
    Authorization: `Bearer ${token}`,
    Accept: "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
  };
}

export class GitHubError extends Error {
  constructor(
    message: string,
    public status: number
  ) {
    super(message);
    this.name = "GitHubError";
  }
}

/** Human-readable remediation hint for common GitHub Contents API error codes. */
export function githubErrorHint(status: number): string {
  switch (status) {
    case 401:
      return "Token rejected — check it hasn't expired.";
    case 403:
      return "Token lacks access — it needs Contents: Read & Write on this repo.";
    case 404:
      return "File or repo not found — check the token's repository access.";
    case 409:
      return "The file changed since it was loaded — reload and try again.";
    case 422:
      return "GitHub rejected the update — verify branch and content.";
    default:
      return "";
  }
}

async function fail(res: Response): Promise<never> {
  let detail = "";
  try {
    const parsed: unknown = await res.json();
    if (
      typeof parsed === "object" &&
      parsed !== null &&
      typeof (parsed as { message?: unknown }).message === "string"
    ) {
      detail = (parsed as { message: string }).message.trim();
    }
  } catch {
    // Non-JSON error body; fall back to HTTP status below.
  }
  const hint = githubErrorHint(res.status);
  const message =
    [detail, hint].filter(Boolean).join(" ") ||
    `GitHub API request failed (HTTP ${res.status}).`;
  throw new GitHubError(message, res.status);
}

/** Fetch the current content + blob sha (needed to commit an update). */
export async function fetchContent(
  token: string
): Promise<{ content: SiteContent; sha: string }> {
  const res = await fetch(`${API_URL}?ref=${REPO.branch}`, {
    headers: headers(token),
    cache: "no-store",
  });
  if (!res.ok) await fail(res);
  let body: unknown;
  try {
    body = await res.json();
  } catch {
    throw new GitHubError("Unexpected GitHub response — invalid JSON.", res.status);
  }
  const rawContent =
    typeof body === "object" &&
    body !== null &&
    typeof (body as { content?: unknown }).content === "string"
      ? (body as { content: string }).content
      : null;
  const sha =
    typeof body === "object" &&
    body !== null &&
    typeof (body as { sha?: unknown }).sha === "string"
      ? (body as { sha: string }).sha.trim()
      : "";
  if (rawContent === null || !sha) {
    throw new GitHubError(
      "Unexpected GitHub response — missing file content or sha.",
      res.status
    );
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(decodeBase64(rawContent));
  } catch {
    throw new GitHubError(
      "Unexpected GitHub response — invalid site content JSON.",
      res.status
    );
  }
  if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
    throw new GitHubError(
      "Unexpected GitHub response — site content must be a JSON object.",
      res.status
    );
  }
  return { content: parsed as SiteContent, sha };
}

/** Commit updated content to main; returns the new blob sha. */
export async function saveContent(
  token: string,
  content: SiteContent,
  sha: string
): Promise<{ sha: string }> {
  const res = await fetch(API_URL, {
    method: "PUT",
    headers: { ...headers(token), "Content-Type": "application/json" },
    body: JSON.stringify({
      message: "Update site content from iPhone app",
      content: encodeBase64(JSON.stringify(content, null, 2) + "\n"),
      sha,
      branch: REPO.branch,
    }),
  });
  if (!res.ok) await fail(res);
  let body: unknown;
  try {
    body = await res.json();
  } catch {
    throw new GitHubError("Unexpected GitHub response — invalid JSON.", res.status);
  }
  const nextSha =
    typeof body === "object" &&
    body !== null &&
    typeof (body as { content?: { sha?: unknown } }).content?.sha === "string"
      ? (body as { content: { sha: string } }).content.sha.trim()
      : "";
  if (!nextSha) {
    throw new GitHubError(
      "Unexpected GitHub response — missing updated file sha.",
      res.status
    );
  }
  return { sha: nextSha };
}
