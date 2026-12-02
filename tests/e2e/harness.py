"""Runtime session, Vite server lifecycle, and browser pool for Rubber Succubus E2E tests.

Key guarantees:
- Sets PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright before starting Playwright.
- Allocates OS-assigned ephemeral free ports on 127.0.0.1 (never hardcodes 4173/5173).
- Spawns Vite servers in their own process group and guarantees deterministic teardown
  (SIGTERM -> 3s wait -> SIGKILL) via stop(), atexit, and SIGINT/SIGTERM handlers.
- Reuses shared headless Chromium and WebKit browser instances while isolating every test
  in a fresh BrowserContext.
- Never passes clipboard-write permission to WebKit; injects a cross-engine clipboard spy
  via add_init_script instead.
- Never writes screenshots into the repository or .agents/teamwork/.
"""

from __future__ import annotations

import atexit
import os
import re
import shutil
import signal
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import urlparse

# Mandatory bootstrap before importing playwright.
if not os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "").strip():
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = "/opt/ms-playwright"

from playwright.sync_api import (  # noqa: E402
    Browser,
    BrowserContext,
    ConsoleMessage,
    Page,
    Playwright,
    Route,
    sync_playwright,
)

from tests.e2e import REPO_ROOT  # noqa: E402

# External host suffixes safely intercepted at BrowserContext level so E2E tests
# never leak real HTTP traffic to third-party services. Page-level routes registered
# by individual tests take priority over context-level routes in Playwright.
BLOCKED_EXTERNAL_HOSTS: tuple[str, ...] = (
    "google.com",
    "onlyfans.com",
    "justfor.fans",
    "x.com",
    "twitter.com",
    "linktr.ee",
    "buy.stripe.com",
    "pay.adultprocessor.example",
    "calendar.google.com",
    "googletagmanager.com",
    "google-analytics.com",
    "plausible.io",
    "formspree.io",
    "list-manage.com",
    "t.me",
    "throne.com",
    "example.com",
    "api.github.com",
)

VITE_CLIENT_MJS_PATH: Path = (
    REPO_ROOT / "node_modules" / "vite" / "dist" / "client" / "client.mjs"
)
_VITE_DEV_CLIENT_URL_RE = re.compile(
    r"^http://127\.0\.0\.1:\d+/@vite/client(?:\?.*)?$"
)

# Strictly dev-server-scoped ESM shim matching Vite 7.3.8's exact /@vite/client
# export contract (node_modules/vite/dist/client/client.mjs:1106) without opening
# an HMR socket or SharedWorker ping loop. Verified by run_e2e.py --self-check.
VITE_DEV_NO_WS_CLIENT_SHIM = r"""
const sheetsMap = new Map();
const linkSheetsMap = new Map();
const cspNonce =
  "document" in globalThis
    ? document.querySelector("meta[property=csp-nonce]")?.nonce
    : undefined;

if ("document" in globalThis) {
  document.querySelectorAll("style[data-vite-dev-id]").forEach((el) => {
    sheetsMap.set(el.getAttribute("data-vite-dev-id"), el);
  });
  document
    .querySelectorAll('link[rel="stylesheet"][data-vite-dev-id]')
    .forEach((el) => {
      linkSheetsMap.set(el.getAttribute("data-vite-dev-id"), el);
    });
}

let lastInsertedStyle;

function updateStyle(id, content) {
  if (linkSheetsMap.has(id)) return;
  let style = sheetsMap.get(id);
  if (!style) {
    style = document.createElement("style");
    style.setAttribute("type", "text/css");
    style.setAttribute("data-vite-dev-id", id);
    style.textContent = content;
    if (cspNonce) style.setAttribute("nonce", cspNonce);
    if (!lastInsertedStyle || !lastInsertedStyle.isConnected) {
      document.head.appendChild(style);
      setTimeout(() => {
        lastInsertedStyle = undefined;
      }, 0);
    } else {
      lastInsertedStyle.insertAdjacentElement("afterend", style);
    }
    lastInsertedStyle = style;
  } else {
    style.textContent = content;
  }
  sheetsMap.set(id, style);
}

function removeStyle(id) {
  if (linkSheetsMap.has(id)) {
    document
      .querySelectorAll('link[rel="stylesheet"][data-vite-dev-id]')
      .forEach((el) => {
        if (el.getAttribute("data-vite-dev-id") === id) el.remove();
      });
    linkSheetsMap.delete(id);
  }
  const style = sheetsMap.get(id);
  if (style) {
    if (style.parentNode) style.parentNode.removeChild(style);
    sheetsMap.delete(id);
  }
}

const dataMap = new Map();

function createHotContext(ownerPath) {
  if (!dataMap.has(ownerPath)) dataMap.set(ownerPath, {});
  return {
    get data() {
      return dataMap.get(ownerPath);
    },
    accept() {},
    acceptExports() {},
    dispose() {},
    prune() {},
    decline() {},
    invalidate() {},
    on() {},
    off() {},
    send() {},
    acceptDeps() {},
  };
}

function injectQuery(url, queryToInject) {
  if (typeof url !== "string" || (url[0] !== "." && url[0] !== "/")) return url;
  const pathname = url.replace(/[?#].*$/, "");
  const { search, hash } = new URL(url, "http://vite.dev");
  return `${pathname}?${queryToInject}${search ? "&" + search.slice(1) : ""}${hash || ""}`;
}

const BaseHTMLElement =
  typeof globalThis.HTMLElement === "function" ? globalThis.HTMLElement : class {};

class ErrorOverlay extends BaseHTMLElement {
  constructor(err, _links = true) {
    super();
    this.err = err;
  }
  close() {
    this.parentNode?.removeChild(this);
  }
}

const overlayId = "vite-error-overlay";
if (globalThis.customElements && !globalThis.customElements.get(overlayId)) {
  globalThis.customElements.define(overlayId, ErrorOverlay);
}

export { ErrorOverlay, createHotContext, injectQuery, removeStyle, updateStyle };
"""

_REGEX_PREFIX_KEYWORDS = frozenset(
    {
        "return",
        "case",
        "throw",
        "in",
        "of",
        "instanceof",
        "typeof",
        "void",
        "delete",
        "new",
        "yield",
        "await",
        "else",
        "do",
        "export",
        "default",
    }
)
_MULTI_CHAR_PUNCT = (
    "===",
    "!==",
    ">>>",
    "...",
    "==",
    "!=",
    "<=",
    ">=",
    "=>",
    "&&",
    "||",
    "??",
    "++",
    "--",
    "<<",
    ">>",
    "**",
    "+=",
    "-=",
    "*=",
    "/=",
    "%=",
    "&=",
    "|=",
    "^=",
    "?.",
)
_ASI_NO_BREAK_AFTER = frozenset(
    {
        "=",
        ",",
        "+",
        "-",
        "*",
        "/",
        "%",
        "**",
        "&&",
        "||",
        "??",
        "&",
        "|",
        "^",
        "==",
        "===",
        "!=",
        "!==",
        "<",
        "<=",
        ">",
        ">=",
        "<<",
        ">>",
        ">>>",
        "?",
        ":",
        ".",
        "?.",
        "=>",
        "!",
        "~",
        "typeof",
        "void",
        "delete",
        "new",
        "in",
        "of",
        "instanceof",
        "await",
        "yield",
        "return",
        "throw",
    }
)
_ASI_NO_BREAK_BEFORE = frozenset(
    {
        ".",
        "?.",
        "&&",
        "||",
        "??",
        "?",
        ":",
        "+",
        "-",
        "*",
        "/",
        "%",
        "**",
        "==",
        "===",
        "!=",
        "!==",
        "<",
        "<=",
        ">",
        ">=",
        "<<",
        ">>",
        ">>>",
        "&",
        "|",
        "^",
        "in",
        "of",
        "instanceof",
        "=>",
    }
)


def _tokenize_js(source: str) -> list[tuple[str, str, int]]:
    """Lightweight JS/ESM tokenizer stripping comments while preserving strings,
    nested template literals, regex literals, identifiers, numbers, punctuation,
    and 1-based line numbers.
    """
    tokens: list[tuple[str, str, int]] = []
    n = len(source)
    i = 0
    line = 1
    brace_depth = 0
    template_brace_stack: list[int] = []

    def _scan_template_chunk(idx: int) -> int:
        nonlocal line, brace_depth
        start_line = line
        buf: list[str] = []
        while idx < n:
            ch = source[idx]
            if ch == "\\":
                buf.append(ch)
                idx += 1
                if idx < n:
                    nxt = source[idx]
                    if nxt == "\n":
                        line += 1
                    buf.append(nxt)
                    idx += 1
                continue
            if ch == "`":
                tokens.append(("template", "".join(buf), start_line))
                return idx + 1
            if ch == "$" and idx + 1 < n and source[idx + 1] == "{":
                tokens.append(("template", "".join(buf), start_line))
                template_brace_stack.append(brace_depth)
                brace_depth += 1
                tokens.append(("punct", "{", line))
                return idx + 2
            if ch == "\n":
                line += 1
            buf.append(ch)
            idx += 1
        tokens.append(("template", "".join(buf), start_line))
        return idx

    while i < n:
        ch = source[i]

        # Whitespace
        if ch in " \t\r\f\v":
            i += 1
            continue
        if ch == "\n":
            line += 1
            i += 1
            continue

        # Comments
        if ch == "/" and i + 1 < n and source[i + 1] == "/":
            i += 2
            while i < n and source[i] != "\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and source[i + 1] == "*":
            i += 2
            while i + 1 < n and not (source[i] == "*" and source[i + 1] == "/"):
                if source[i] == "\n":
                    line += 1
                i += 1
            i = min(n, i + 2)
            continue

        # Strings
        if ch in ("'", '"'):
            quote = ch
            start = i
            start_line = line
            i += 1
            while i < n:
                c = source[i]
                if c == "\\":
                    i += 1
                    if i < n:
                        if source[i] == "\n":
                            line += 1
                        i += 1
                    continue
                if c == quote:
                    i += 1
                    break
                if c == "\n":
                    line += 1
                i += 1
            tokens.append(("string", source[start:i], start_line))
            continue

        # Template literal start
        if ch == "`":
            i = _scan_template_chunk(i + 1)
            continue

        # Regex literal vs division operator
        if ch == "/":
            prev = tokens[-1] if tokens else None
            can_start_regex = False
            if prev is None:
                can_start_regex = True
            elif prev[0] == "ident" and prev[1] in _REGEX_PREFIX_KEYWORDS:
                can_start_regex = True
            elif prev[0] == "punct":
                if prev[1] not in (")", "]", "}", "++", "--"):
                    can_start_regex = True
                elif prev[1] == "}" and line > prev[2]:
                    can_start_regex = True

            if can_start_regex:
                j = i + 1
                in_class = False
                closed = False
                while j < n:
                    rc = source[j]
                    if rc == "\n":
                        break
                    if rc == "\\":
                        j += 2
                        continue
                    if rc == "[":
                        in_class = True
                    elif rc == "]":
                        in_class = False
                    elif rc == "/" and not in_class:
                        closed = True
                        j += 1
                        while j < n and source[j].isalpha():
                            j += 1
                        break
                    j += 1
                if closed:
                    tokens.append(("regex", source[i:j], line))
                    i = j
                    continue

        # Identifiers
        if ch.isalpha() or ch in ("_", "$"):
            start = i
            i += 1
            while i < n and (source[i].isalnum() or source[i] in ("_", "$")):
                i += 1
            tokens.append(("ident", source[start:i], line))
            continue

        # Numbers
        if ch.isdigit() or (ch == "." and i + 1 < n and source[i + 1].isdigit()):
            start = i
            i += 1
            while i < n and (
                source[i].isalnum() or source[i] in (".", "_")
            ):
                if source[i] in ("e", "E") and i + 1 < n and source[i + 1] in ("+", "-"):
                    i += 2
                    continue
                i += 1
            tokens.append(("number", source[start:i], line))
            continue

        # Braces & template interpolation close
        if ch == "{":
            brace_depth += 1
            tokens.append(("punct", "{", line))
            i += 1
            continue
        if ch == "}":
            brace_depth = max(0, brace_depth - 1)
            tokens.append(("punct", "}", line))
            i += 1
            if template_brace_stack and brace_depth == template_brace_stack[-1]:
                template_brace_stack.pop()
                i = _scan_template_chunk(i)
            continue

        # Multi-character punctuation
        matched_multi = None
        for op in _MULTI_CHAR_PUNCT:
            if source.startswith(op, i):
                matched_multi = op
                break
        if matched_multi is not None:
            tokens.append(("punct", matched_multi, line))
            i += len(matched_multi)
            continue

        # Single-character punctuation
        tokens.append(("punct", ch, line))
        i += 1

    return tokens


def _unquote_js_string(raw: str) -> str:
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ("'", '"'):
        return raw[1:-1]
    return raw


def _parse_binding_pattern(
    tokens: list[tuple[str, str, int]], idx: int, out_names: set[str]
) -> int:
    """Parse an ESM variable binding pattern (identifier, object, or array destructuring)."""
    n = len(tokens)
    if idx >= n:
        return idx

    kind, val, _ = tokens[idx]
    if kind == "ident":
        out_names.add(val)
        return idx + 1

    if kind == "punct" and val == "{":
        idx += 1
        while idx < n and not (tokens[idx][0] == "punct" and tokens[idx][1] == "}"):
            tk, tv, _ = tokens[idx]
            if tk == "punct" and tv == "...":
                idx = _parse_binding_pattern(tokens, idx + 1, out_names)
            elif tk == "punct" and tv == "[":
                # Computed property name: [expr]: binding
                rel = 1
                idx += 1
                while idx < n and rel > 0:
                    if tokens[idx][0] == "punct" and tokens[idx][1] == "[":
                        rel += 1
                    elif tokens[idx][0] == "punct" and tokens[idx][1] == "]":
                        rel -= 1
                    idx += 1
                if idx < n and tokens[idx][0] == "punct" and tokens[idx][1] == ":":
                    idx = _parse_binding_pattern(tokens, idx + 1, out_names)
            else:
                key_tok = tokens[idx]
                idx += 1
                if idx < n and tokens[idx][0] == "punct" and tokens[idx][1] == ":":
                    idx = _parse_binding_pattern(tokens, idx + 1, out_names)
                elif key_tok[0] == "ident":
                    out_names.add(key_tok[1])

            if idx < n and tokens[idx][0] == "punct" and tokens[idx][1] == "=":
                idx += 1
                rel = 0
                while idx < n:
                    ptk, ptv, _ = tokens[idx]
                    if rel == 0 and ptk == "punct" and ptv in (",", "}"):
                        break
                    if ptk == "punct" and ptv in ("(", "[", "{"):
                        rel += 1
                    elif ptk == "punct" and ptv in (")", "]", "}"):
                        rel = max(0, rel - 1)
                    idx += 1

            if idx < n and tokens[idx][0] == "punct" and tokens[idx][1] == ",":
                idx += 1
            elif idx < n and not (tokens[idx][0] == "punct" and tokens[idx][1] == "}"):
                idx += 1
        if idx < n and tokens[idx][0] == "punct" and tokens[idx][1] == "}":
            idx += 1
        return idx

    if kind == "punct" and val == "[":
        idx += 1
        while idx < n and not (tokens[idx][0] == "punct" and tokens[idx][1] == "]"):
            tk, tv, _ = tokens[idx]
            if tk == "punct" and tv == ",":
                idx += 1
                continue
            if tk == "punct" and tv == "...":
                idx += 1
            idx = _parse_binding_pattern(tokens, idx, out_names)

            if idx < n and tokens[idx][0] == "punct" and tokens[idx][1] == "=":
                idx += 1
                rel = 0
                while idx < n:
                    ptk, ptv, _ = tokens[idx]
                    if rel == 0 and ptk == "punct" and ptv in (",", "]"):
                        break
                    if ptk == "punct" and ptv in ("(", "[", "{"):
                        rel += 1
                    elif ptk == "punct" and ptv in (")", "]", "}"):
                        rel = max(0, rel - 1)
                    idx += 1

            if idx < n and tokens[idx][0] == "punct" and tokens[idx][1] == ",":
                idx += 1
        if idx < n and tokens[idx][0] == "punct" and tokens[idx][1] == "]":
            idx += 1
        return idx

    return idx + 1


def extract_esm_exports(source: str) -> set[str]:
    """Extract all top-level ESM exported symbol names from JS/MJS source.

    Fail-closed: raises ValueError if a wildcard re-export (`export * from "..."`)
    appears without an `as <ns>` namespace alias, so dynamic re-exports can never
    silently bypass parity verification.
    """
    tokens = _tokenize_js(source)
    exports: set[str] = set()
    n = len(tokens)
    depth = 0
    i = 0

    while i < n:
        kind, val, _ = tokens[i]

        if kind == "punct":
            if val in ("(", "[", "{"):
                depth += 1
            elif val in (")", "]", "}"):
                depth = max(0, depth - 1)
            i += 1
            continue

        if depth == 0 and kind == "ident" and val == "export":
            prev_is_dot = i > 0 and tokens[i - 1][0] == "punct" and tokens[i - 1][1] in (".", "?.")
            if prev_is_dot:
                i += 1
                continue

            j = i + 1
            if j >= n:
                break

            nk, nv, _ = tokens[j]

            # export default ...
            if nk == "ident" and nv == "default":
                exports.add("default")
                i = j + 1
                continue

            # export * as ns from "..."  OR  export * from "..." (fail-closed)
            if nk == "punct" and nv == "*":
                if (
                    j + 2 < n
                    and tokens[j + 1][0] == "ident"
                    and tokens[j + 1][1] == "as"
                    and tokens[j + 2][0] in ("ident", "string")
                ):
                    exports.add(_unquote_js_string(tokens[j + 2][1]))
                    i = j + 3
                    continue
                raise ValueError(
                    "Unsupported wildcard re-export 'export * from' — cannot statically verify exact export set."
                )

            # export { a, b as c, d as "e", default as f } [from "..."]
            if nk == "punct" and nv == "{":
                j += 1
                while j < n and not (tokens[j][0] == "punct" and tokens[j][1] == "}"):
                    if tokens[j][0] == "punct" and tokens[j][1] == ",":
                        j += 1
                        continue
                    local_tok = tokens[j]
                    j += 1
                    if (
                        j + 1 < n
                        and tokens[j][0] == "ident"
                        and tokens[j][1] == "as"
                        and tokens[j + 1][0] in ("ident", "string")
                    ):
                        exports.add(_unquote_js_string(tokens[j + 1][1]))
                        j += 2
                    elif local_tok[0] in ("ident", "string"):
                        exports.add(_unquote_js_string(local_tok[1]))
                    if j < n and tokens[j][0] == "punct" and tokens[j][1] == ",":
                        j += 1
                if j < n and tokens[j][0] == "punct" and tokens[j][1] == "}":
                    j += 1
                i = j
                continue

            # export [async] function [*] name(...)
            if nk == "ident" and nv == "async" and j + 1 < n and tokens[j + 1][0] == "ident" and tokens[j + 1][1] == "function":
                j += 1
                nk, nv, _ = tokens[j]
            if nk == "ident" and nv == "function":
                j += 1
                if j < n and tokens[j][0] == "punct" and tokens[j][1] == "*":
                    j += 1
                if j < n and tokens[j][0] == "ident":
                    exports.add(tokens[j][1])
                    j += 1
                i = j
                continue

            # export class Name ...
            if nk == "ident" and nv == "class":
                j += 1
                if j < n and tokens[j][0] == "ident":
                    exports.add(tokens[j][1])
                    j += 1
                i = j
                continue

            # export (const | let | var) ...
            if nk == "ident" and nv in ("const", "let", "var"):
                j += 1
                while j < n:
                    j = _parse_binding_pattern(tokens, j, exports)
                    if j < n and tokens[j][0] == "punct" and tokens[j][1] == "=":
                        eq_line = tokens[j][2]
                        j += 1
                        rel_depth = 0
                        prev_val, prev_line = "=", eq_line
                        while j < n:
                            tk, tv, tl = tokens[j]
                            if rel_depth == 0:
                                if tk == "punct" and tv in (";", ","):
                                    break
                                if (
                                    tl > prev_line
                                    and prev_val not in _ASI_NO_BREAK_AFTER
                                    and tv not in _ASI_NO_BREAK_BEFORE
                                ):
                                    break
                            if tk == "punct" and tv in ("(", "[", "{"):
                                rel_depth += 1
                            elif tk == "punct" and tv in (")", "]", "}"):
                                rel_depth = max(0, rel_depth - 1)
                            prev_val, prev_line = tv, tl
                            j += 1
                    if j < n and tokens[j][0] == "punct" and tokens[j][1] == ",":
                        j += 1
                        continue
                    if j < n and tokens[j][0] == "punct" and tokens[j][1] == ";":
                        j += 1
                    break
                i = j
                continue

        i += 1

    return exports


def contains_websocket_reference(source: str) -> bool:
    """Return True if JS/MJS code references WebSocket via identifier or string/template literal."""
    for kind, val, _ in _tokenize_js(source):
        if kind == "ident" and val == "WebSocket":
            return True
        if kind in ("string", "template") and "WebSocket" in val:
            return True
    return False


def check_vite_client_shim_parity(
    vite_client_path: Path = VITE_CLIENT_MJS_PATH,
    shim_source: str = VITE_DEV_NO_WS_CLIENT_SHIM,
) -> tuple[bool, str]:
    """Verify the dev /@vite/client no-WS shim matches live Vite's exact ESM export set
    and contains zero WebSocket references. Parameters are injectable for mutation tests.
    """
    if not vite_client_path.is_file():
        return False, f"Vite client file not found: {vite_client_path}"

    try:
        live_source = vite_client_path.read_text(encoding="utf-8")
        live_exports = extract_esm_exports(live_source)
    except ValueError as exc:
        return False, f"Failed to parse live Vite client exports: {exc}"

    try:
        shim_exports = extract_esm_exports(shim_source)
    except ValueError as exc:
        return False, f"Failed to parse shim exports: {exc}"

    if not live_exports:
        return False, f"No ESM exports discovered in {vite_client_path}"

    if live_exports != shim_exports:
        missing = sorted(live_exports - shim_exports)
        extra = sorted(shim_exports - live_exports)
        return (
            False,
            f"ESM export mismatch against {vite_client_path.name}: "
            f"missing={missing}, extra={extra}, live={sorted(live_exports)}, shim={sorted(shim_exports)}",
        )

    if contains_websocket_reference(shim_source) or "WebSocket" in shim_source:
        return False, "VITE_DEV_NO_WS_CLIENT_SHIM must not contain any WebSocket reference"

    return (
        True,
        f"{len(shim_exports)} exports match vite/dist/client/client.mjs "
        f"({sorted(shim_exports)}), zero WebSocket refs",
    )

CLIPBOARD_SPY_INIT_SCRIPT = r"""
(() => {
  const writes = [];
  window.__rsClipboardWrites = writes;
  const spyClipboard = {
    writeText: async (text) => {
      writes.push(String(text));
      return undefined;
    },
    readText: async () => (writes.length ? writes[writes.length - 1] : ""),
  };
  try {
    Object.defineProperty(navigator, "clipboard", {
      value: spyClipboard,
      configurable: true,
      writable: true,
    });
  } catch {
    try {
      if (navigator.clipboard) {
        navigator.clipboard.writeText = spyClipboard.writeText;
        navigator.clipboard.readText = spyClipboard.readText;
      }
    } catch {
      // Fallback: ignore if engine locks clipboard completely
    }
  }
})();
"""

FETCH_SPY_INIT_SCRIPT = r"""
(() => {
  const calls = [];
  window.__rsFetchCalls = calls;
  const origFetch = window.fetch;
  if (typeof origFetch === "function") {
    window.fetch = function(input, init) {
      try {
        const url = typeof input === "string"
          ? input
          : (input && typeof input.url === "string" ? input.url : String(input));
        calls.push({
          url,
          method: (init && init.method) ? String(init.method).toUpperCase() : "GET",
          cache: init && init.cache !== undefined ? String(init.cache) : null,
        });
      } catch {
        // non-fatal spy recording
      }
      return origFetch.apply(this, arguments);
    };
  }
})();
"""

PRIVATE_STORAGE_THROWS_INIT_SCRIPT = r"""
(() => {
  const fail = () => {
    throw new DOMException("The operation is insecure.", "SecurityError");
  };
  for (const method of ["getItem", "setItem", "removeItem", "clear", "key"]) {
    try {
      Object.defineProperty(Storage.prototype, method, {
        value: fail,
        configurable: true,
        writable: true,
      });
    } catch {
      // ignore
    }
  }
})();
"""

CSP_VIOLATION_COLLECTOR_SCRIPT = r"""
(() => {
  window.__rsCspViolations = [];
  document.addEventListener("securitypolicyviolation", (event) => {
    window.__rsCspViolations.push({
      violatedDirective: event.violatedDirective || "",
      effectiveDirective: event.effectiveDirective || "",
      blockedURI: event.blockedURI || "",
      sourceFile: event.sourceFile || "",
      lineNumber: event.lineNumber || 0,
      sample: event.sample || "",
    });
  });
})();
"""


def find_vite_command(repo_root: Path = REPO_ROOT) -> list[str]:
    """Resolve the Vite CLI entrypoint in deterministic preference order.

    Order:
    1. [node, "<repo>/node_modules/vite/bin/vite.js"] (guarantees root vite@7.x)
    2. ["<repo>/node_modules/.bin/vite"]
    3. [pnpm, "exec", "vite"] (only when node_modules/ exists)
    4. Raise clear RuntimeError if node_modules/ is missing.
    """
    node_modules = repo_root / "node_modules"
    if not node_modules.is_dir():
        raise RuntimeError(
            "node_modules not found — run 'pnpm install' before running E2E tests."
        )

    vite_js = node_modules / "vite" / "bin" / "vite.js"
    node_bin = shutil.which("node")
    if vite_js.is_file() and node_bin:
        return [node_bin, str(vite_js)]

    vite_bin = node_modules / ".bin" / "vite"
    if vite_bin.is_file():
        return [str(vite_bin)]

    pnpm_bin = shutil.which("pnpm")
    if pnpm_bin:
        return [pnpm_bin, "exec", "vite"]

    raise RuntimeError(
        "Vite executable not found under node_modules — run 'pnpm install' before running E2E tests."
    )


def allocate_free_port() -> int:
    """Ask the OS for an ephemeral free TCP port on 127.0.0.1."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class ViteServerProcess:
    """Manages a single Vite preview or Vite dev server bound to 127.0.0.1:<free_port>."""

    def __init__(
        self,
        mode: str,
        repo_root: Path = REPO_ROOT,
        startup_timeout_s: float = 25.0,
    ) -> None:
        if mode not in ("preview", "dev"):
            raise ValueError(f"Unsupported ViteServerProcess mode: {mode!r}")
        self.mode = mode
        self.repo_root = Path(repo_root)
        self.startup_timeout_s = startup_timeout_s
        self.port: int | None = None
        self.proc: subprocess.Popen[str] | None = None
        self._stdout_file: Any = None
        self._stderr_file: Any = None

    @property
    def base_url(self) -> str:
        if self.port is None:
            raise RuntimeError("ViteServerProcess has not been started.")
        return f"http://127.0.0.1:{self.port}"

    def preflight(self) -> list[str]:
        """Validate prerequisites before spawning Vite and return base command."""
        if self.mode == "preview":
            index_html = self.repo_root / "dist" / "public" / "index.html"
            if not index_html.is_file():
                raise RuntimeError(
                    "dist/public/index.html not found — run 'pnpm build' before running E2E tests."
                )
        return find_vite_command(self.repo_root)

    def _read_and_close_logs(self) -> tuple[str, str]:
        out_txt, err_txt = "", ""
        for attr, target in (("_stdout_file", "out"), ("_stderr_file", "err")):
            fh = getattr(self, attr, None)
            setattr(self, attr, None)
            if fh is not None:
                try:
                    fh.flush()
                    fh.seek(0)
                    data = fh.read()
                    if target == "out":
                        out_txt = data
                    else:
                        err_txt = data
                except Exception:
                    pass
                finally:
                    try:
                        fh.close()
                    except Exception:
                        pass
        return out_txt, err_txt

    def start(self) -> str:
        """Spawn Vite on an ephemeral free port and wait until HTTP 200 ready."""
        if self.proc is not None and self.proc.poll() is None and self.port is not None:
            return self.base_url

        vite_cmd = self.preflight()
        self.port = allocate_free_port()

        if self.mode == "preview":
            cmd = [
                *vite_cmd,
                "preview",
                "--host",
                "127.0.0.1",
                "--port",
                str(self.port),
                "--strictPort",
            ]
        else:
            cmd = [
                *vite_cmd,
                "--host",
                "127.0.0.1",
                "--port",
                str(self.port),
                "--strictPort",
            ]

        self._stdout_file = tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace")
        self._stderr_file = tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace")
        self.proc = subprocess.Popen(
            cmd,
            cwd=str(self.repo_root),
            stdout=self._stdout_file,
            stderr=self._stderr_file,
            text=True,
            start_new_session=True,
        )

        deadline = time.monotonic() + self.startup_timeout_s
        last_err: Exception | None = None

        while time.monotonic() < deadline:
            exit_code = self.proc.poll()
            if exit_code is not None:
                self.proc = None
                stdout_txt, stderr_txt = self._read_and_close_logs()
                raise RuntimeError(
                    f"Vite {self.mode} server exited prematurely (code {exit_code}).\n"
                    f"Command: {' '.join(cmd)}\n"
                    f"STDOUT:\n{stdout_txt}\nSTDERR:\n{stderr_txt}"
                )
            try:
                req = urllib.request.Request(self.base_url + "/", method="GET")
                with urllib.request.urlopen(req, timeout=1.0) as resp:
                    if 200 <= resp.status < 500:
                        return self.base_url
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
                last_err = exc
            time.sleep(0.1)

        # Startup timed out — terminate cleanly and capture diagnostics BEFORE closing log files.
        proc = self.proc
        self.proc = None
        if proc is not None:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            try:
                proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                try:
                    proc.wait(timeout=2.0)
                except Exception:
                    pass
        stdout_tail, stderr_tail = self._read_and_close_logs()
        raise RuntimeError(
            f"Timed out waiting {self.startup_timeout_s:.1f}s for Vite {self.mode} server "
            f"at {self.base_url} (last error: {last_err!r}).\n"
            f"STDOUT:\n{stdout_tail}\nSTDERR:\n{stderr_tail}"
        )

    def stop(self) -> None:
        """Deterministically terminate the Vite process group (SIGTERM -> 3s -> SIGKILL)."""
        proc = self.proc
        self.proc = None
        try:
            if proc is not None and proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    proc.wait(timeout=3.0)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    try:
                        proc.wait(timeout=2.0)
                    except subprocess.TimeoutExpired:
                        pass
        finally:
            self._read_and_close_logs()


def _host_matches_blocked(host: str) -> bool:
    host_l = host.lower().split(":")[0]
    for blocked in BLOCKED_EXTERNAL_HOSTS:
        if host_l == blocked or host_l.endswith("." + blocked):
            return True
    return False


def _detect_cross_cpu_clock_skew() -> int | None:
    """Detect whether CLOCK_MONOTONIC jumps backwards across vCPUs on this Linux host.

    On virtualized hosts with unsynchronized TSC across vCPUs, Chromium's strict
    `CHECK_LE(start, end)` on `base::TimeTicks::Now()` can fire `SIGTRAP` (`int3`)
    in `Chrome_ChildIOT` (NetworkService) or `blink::MemoryCache` when a thread
    migrates between vCPUs mid-operation.

    Returns a single CPU ID to pin `sync_playwright().start()` to when cross-CPU
    non-monotonicity is empirically observed (restoring parent affinity immediately
    afterward), or `None` on synchronized-clock hosts (no-op).
    """
    if not (
        hasattr(os, "sched_getaffinity")
        and hasattr(os, "sched_setaffinity")
        and hasattr(time, "clock_gettime_ns")
        and hasattr(time, "CLOCK_MONOTONIC")
    ):
        return None
    try:
        orig = os.sched_getaffinity(0)
    except OSError:
        return None
    cpus = sorted(orig)
    if len(cpus) < 2:
        return None

    skew_detected = False
    try:
        pair = (cpus[0], cpus[-1])
        os.sched_setaffinity(0, {pair[0]})
        prev = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
        for step in range(64):
            os.sched_setaffinity(0, {pair[(step + 1) & 1]})
            cur = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
            if cur < prev:
                skew_detected = True
                break
            prev = cur
    except OSError:
        return None
    finally:
        try:
            os.sched_setaffinity(0, orig)
        except OSError:
            pass

    return cpus[-1] if skew_detected else None


@dataclass
class BrowserSession:
    """Isolated Playwright context + page with error/request collectors."""

    context: BrowserContext
    page: Page
    engine: str
    viewport: dict[str, int]
    console_errors: list[str] = field(default_factory=list)
    page_errors: list[str] = field(default_factory=list)
    external_requests: list[dict[str, str]] = field(default_factory=list)

    def clipboard_writes(self) -> list[str]:
        """Return all strings written via navigator.clipboard.writeText spy."""
        data = self.page.evaluate("() => Array.isArray(window.__rsClipboardWrites) ? window.__rsClipboardWrites.slice() : []")
        return [str(x) for x in data]

    def fetch_calls(self) -> list[dict[str, Any]]:
        """Return all fetch() calls recorded by the non-destructive fetch spy."""
        data = self.page.evaluate("() => Array.isArray(window.__rsFetchCalls) ? window.__rsFetchCalls.slice() : []")
        return list(data)

    def csp_violations(self) -> list[dict[str, Any]]:
        """Return any securitypolicyviolation events collected on the current document."""
        data = self.page.evaluate("() => Array.isArray(window.__rsCspViolations) ? window.__rsCspViolations.slice() : []")
        return list(data)

    def assert_no_runtime_errors(self) -> None:
        """Fail if any console errors or uncaught page errors occurred."""
        if self.page_errors or self.console_errors:
            raise AssertionError(
                f"Runtime browser errors detected ({self.engine} {self.viewport}):\n"
                f"  page_errors: {self.page_errors}\n"
                f"  console_errors: {self.console_errors}"
            )

    def close(self) -> None:
        for step in (
            lambda: self.page.unroute_all(behavior="ignoreErrors"),
            lambda: self.context.unroute_all(behavior="ignoreErrors"),
            lambda: self.page.close() if not self.page.is_closed() else None,
            lambda: self.context.close(),
        ):
            try:
                step()
            except Exception:
                pass


class E2ERuntime:
    """Singleton lifecycle manager for Vite servers, Playwright browsers, and screenshot dir."""

    def __init__(self, repo_root: Path = REPO_ROOT) -> None:
        self.repo_root = Path(repo_root)
        self._preview_server: ViteServerProcess | None = None
        self._dev_server: ViteServerProcess | None = None
        self._playwright: Playwright | None = None
        self._browsers: dict[str, Browser] = {}
        self._screenshot_dir: Path | None = None
        self._handlers_installed = False

    def _stop_servers(self) -> None:
        """Pure-OS teardown of Vite process groups (never invokes Playwright greenlets)."""
        if self._preview_server is not None:
            srv = self._preview_server
            self._preview_server = None
            srv.stop()
        if self._dev_server is not None:
            srv = self._dev_server
            self._dev_server = None
            srv.stop()

    def _install_cleanup_handlers(self) -> None:
        if self._handlers_installed:
            return
        self._handlers_installed = True
        atexit.register(self.shutdown)

        for sig in (signal.SIGINT, signal.SIGTERM):
            def _handler(signum: int, _frame: Any) -> None:
                # CRITICAL: NEVER call Playwright's greenlet-bound browser.close() or
                # playwright.stop() inside an OS signal handler (causes greenlet deadlock
                # in _greenlets.py:117 and orphans detached Vite process groups).
                self._stop_servers()
                signal.signal(signum, signal.SIG_DFL)
                os.kill(os.getpid(), signum)

            try:
                signal.signal(sig, _handler)
            except ValueError:
                # Signal handlers can only be registered from the main thread.
                pass

    @property
    def preview_url(self) -> str:
        """Lazily start the production preview server (`vite preview`) and return its URL."""
        self._install_cleanup_handlers()
        if self._preview_server is None:
            self._preview_server = ViteServerProcess("preview", repo_root=self.repo_root)
        return self._preview_server.start()

    @property
    def dev_url(self) -> str:
        """Lazily start the Vite dev server (`vite`) and return its URL."""
        self._install_cleanup_handlers()
        if self._dev_server is None:
            self._dev_server = ViteServerProcess("dev", repo_root=self.repo_root)
        return self._dev_server.start()

    def set_screenshot_dir(self, path: str | Path, *, create: bool = True) -> Path:
        target = Path(path).expanduser().resolve()
        # Guardrail: never allow screenshots inside the repository root (blocks
        # .agents/teamwork/, .agents/, client/, tests/, repo root, and symlinks into repo).
        repo_resolved = self.repo_root.resolve()
        if target.is_relative_to(repo_resolved):
            raise ValueError(
                f"Refusing to write screenshots inside repository directory {repo_resolved}: {target}"
            )
        if create:
            target.mkdir(parents=True, exist_ok=True)
        self._screenshot_dir = target
        return target

    def get_screenshot_dir(self) -> Path:
        if self._screenshot_dir is not None:
            self._screenshot_dir.mkdir(parents=True, exist_ok=True)
            return self._screenshot_dir

        env_dir = os.environ.get("E2E_SCREENSHOT_DIR", "").strip()
        if env_dir:
            return self.set_screenshot_dir(env_dir, create=True)

        tmp = Path(tempfile.mkdtemp(prefix="rs_e2e_shots_"))
        self._screenshot_dir = tmp
        return tmp

    def get_browser(self, engine: str = "chromium") -> Browser:
        """Lazily start Playwright and launch a shared headless browser instance."""
        if engine not in ("chromium", "webkit"):
            raise ValueError(f"Unsupported browser engine: {engine!r}")
        if not os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "").strip():
            os.environ["PLAYWRIGHT_BROWSERS_PATH"] = "/opt/ms-playwright"
        self._install_cleanup_handlers()

        if self._playwright is None:
            pin_cpu = _detect_cross_cpu_clock_skew()
            if pin_cpu is not None:
                orig_affinity = os.sched_getaffinity(0)
                os.sched_setaffinity(0, {pin_cpu})
                try:
                    self._playwright = sync_playwright().start()
                finally:
                    os.sched_setaffinity(0, orig_affinity)
            else:
                self._playwright = sync_playwright().start()

        if engine not in self._browsers:
            launcher = getattr(self._playwright, engine)
            launch_kwargs: dict[str, Any] = {"headless": True}
            if engine == "chromium":
                launch_kwargs["args"] = ["--disable-dev-shm-usage"]
            self._browsers[engine] = launcher.launch(**launch_kwargs)
        return self._browsers[engine]

    @contextmanager
    def new_context(
        self,
        *,
        viewport: dict[str, int] | None = None,
        reduced_motion: str = "no-preference",
        has_touch: bool | None = None,
        is_mobile: bool | None = None,
        device_scale_factor: float = 1.0,
        engine: str = "chromium",
        age_verified: bool = True,
        install_clipboard_spy: bool = True,
        install_fetch_spy: bool = False,
        private_storage_throws: bool = False,
        seed_admin_token: str | None = None,
        block_external_nav: bool = True,
        collect_csp_violations: bool = False,
    ) -> Iterator[BrowserSession]:
        """Yield an isolated BrowserSession and guarantee context close on exit."""
        vp = dict(viewport or {"width": 1440, "height": 900})
        auto_mobile = vp["width"] <= 480
        resolved_mobile = auto_mobile if is_mobile is None else bool(is_mobile)
        resolved_touch = resolved_mobile if has_touch is None else bool(has_touch)

        browser = self.get_browser(engine=engine)
        # Never pass permissions=["clipboard-write"] — WebKit rejects it!
        context = browser.new_context(
            viewport=vp,
            reduced_motion=reduced_motion,  # type: ignore[arg-type]
            has_touch=resolved_touch,
            is_mobile=resolved_mobile,
            device_scale_factor=device_scale_factor,
        )

        page = context.new_page()
        page.set_default_timeout(20000)

        session = BrowserSession(
            context=context,
            page=page,
            engine=engine,
            viewport=vp,
        )

        def _on_console(msg: ConsoleMessage) -> None:
            if msg.type == "error":
                session.console_errors.append(msg.text)

        def _on_pageerror(err: Exception) -> None:
            session.page_errors.append(str(err))

        page.on("console", _on_console)
        page.on("pageerror", _on_pageerror)

        # Install init scripts in clean deterministic order.
        if private_storage_throws:
            context.add_init_script(PRIVATE_STORAGE_THROWS_INIT_SCRIPT)
        else:
            if age_verified:
                context.add_init_script(
                    'try { window.localStorage.setItem("rs-age-verified", "true"); } catch {}'
                )
            if seed_admin_token is not None:
                # Seed PAT once per session so explicit Sign-out tests can clear it cleanly.
                import json

                token_js = json.dumps(seed_admin_token)
                context.add_init_script(
                    "try { "
                    'if (!window.sessionStorage.getItem("__rs_e2e_pat_seeded")) { '
                    f'window.localStorage.setItem("CapacitorStorage.rs-gh-pat", {token_js}); '
                    'window.sessionStorage.setItem("__rs_e2e_pat_seeded", "1"); '
                    "} } catch {}"
                )

        if install_clipboard_spy:
            context.add_init_script(CLIPBOARD_SPY_INIT_SCRIPT)

        if install_fetch_spy:
            context.add_init_script(FETCH_SPY_INIT_SCRIPT)

        if collect_csp_violations:
            context.add_init_script(CSP_VIOLATION_COLLECTOR_SCRIPT)

        if block_external_nav and BLOCKED_EXTERNAL_HOSTS:
            blocked_hosts_re = re.compile(
                r"^https?://(?:[^/?#]+\.)?(?:"
                + "|".join(re.escape(h) for h in BLOCKED_EXTERNAL_HOSTS)
                + r")(?::\d+)?(?:/|\?|#|$)",
                re.I,
            )

            def _external_guard(route: Route) -> None:
                url = route.request.url
                parsed = urlparse(url)
                host = parsed.hostname or ""
                if host in ("127.0.0.1", "localhost", "") or not _host_matches_blocked(host):
                    route.fallback()
                    return

                session.external_requests.append(
                    {
                        "url": url,
                        "method": route.request.method,
                        "resource_type": route.request.resource_type,
                    }
                )
                if route.request.resource_type == "script":
                    route.fulfill(
                        status=200,
                        content_type="text/javascript; charset=utf-8",
                        body="/* stubbed external script */",
                    )
                elif route.request.resource_type in ("fetch", "xhr"):
                    route.fulfill(
                        status=200,
                        content_type="application/json; charset=utf-8",
                        headers={"Access-Control-Allow-Origin": "*"},
                        body='{"ok": true}',
                    )
                else:
                    route.fulfill(
                        status=200,
                        content_type="text/html; charset=utf-8",
                        body=f"<!doctype html><html><body>External stub: {host}</body></html>",
                    )

            context.route(blocked_hosts_re, _external_guard)

        def _dev_vite_client_shim(route: Route) -> None:
            # Evaluate self._dev_server dynamically at request time so lazy `rt.dev_url`
            # startup inside `with rt.new_context(...)` is always intercepted cleanly.
            dev_srv = self._dev_server
            if dev_srv is None or dev_srv.port is None:
                route.fallback()
                return
            parsed = urlparse(route.request.url)
            if (
                parsed.scheme == "http"
                and parsed.hostname == "127.0.0.1"
                and parsed.port == dev_srv.port
                and parsed.path == "/@vite/client"
            ):
                route.fulfill(
                    status=200,
                    content_type="text/javascript; charset=utf-8",
                    headers={"Cache-Control": "no-store"},
                    body=VITE_DEV_NO_WS_CLIENT_SHIM,
                )
                return
            route.fallback()

        context.route(_VITE_DEV_CLIENT_URL_RE, _dev_vite_client_shim)

        try:
            yield session
        finally:
            session.close()

    def shutdown(self) -> None:
        """Close all browsers, Playwright, and Vite child process groups."""
        try:
            for engine, browser in list(self._browsers.items()):
                try:
                    browser.close()
                except Exception:
                    pass
                self._browsers.pop(engine, None)

            if self._playwright is not None:
                pw = self._playwright
                self._playwright = None
                try:
                    pw.stop()
                except Exception:
                    pass
        finally:
            self._stop_servers()


_RUNTIME_SINGLETON: E2ERuntime | None = None


def get_runtime() -> E2ERuntime:
    global _RUNTIME_SINGLETON
    if _RUNTIME_SINGLETON is None:
        _RUNTIME_SINGLETON = E2ERuntime(repo_root=REPO_ROOT)
    return _RUNTIME_SINGLETON
