"""Zero-mutation HTTP mocks & dynamic fixture helpers for Rubber Succubus E2E tests.

All mocks operate purely in memory via Playwright `page.route(...)` and NEVER write
to `client/src/config/site-content.json` or any other tracked repository file.
"""

from __future__ import annotations

import base64
import copy
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import Page, Route

from tests.e2e import REPO_ROOT

SITE_CONTENT_PATH: Path = REPO_ROOT / "client" / "src" / "config" / "site-content.json"
GITHUB_CONTENT_API_PATTERN = (
    "https://api.github.com/repos/puplogan2346/rubber-succubus/"
    "contents/client/src/config/site-content.json*"
)

_JS_IDENT_RE = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$]*$")
_JS_RESERVED = frozenset(
    {
        "break",
        "case",
        "catch",
        "class",
        "const",
        "continue",
        "debugger",
        "default",
        "delete",
        "do",
        "else",
        "enum",
        "export",
        "extends",
        "false",
        "finally",
        "for",
        "function",
        "if",
        "import",
        "in",
        "instanceof",
        "let",
        "new",
        "null",
        "return",
        "super",
        "switch",
        "this",
        "throw",
        "true",
        "try",
        "typeof",
        "var",
        "void",
        "while",
        "with",
        "yield",
        "await",
        "implements",
        "interface",
        "package",
        "private",
        "protected",
        "public",
        "static",
        "eval",
        "arguments",
    }
)

_CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, PUT, OPTIONS",
    "Access-Control-Allow-Headers": (
        "Authorization, Accept, Content-Type, X-GitHub-Api-Version"
    ),
}


def load_base_site_content(path: Path = SITE_CONTENT_PATH) -> dict[str, Any]:
    """Read client/src/config/site-content.json dynamically from disk (deep-copied)."""
    raw = path.read_text(encoding="utf-8")
    return copy.deepcopy(json.loads(raw))


def deep_merge(base: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge dict overrides onto a deep copy of base.

    Dict values are merged recursively; lists and primitives are replaced cleanly.
    """
    result = copy.deepcopy(base)
    for key, val in overrides.items():
        if isinstance(val, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], val)
        else:
            result[key] = copy.deepcopy(val)
    return result


def build_site_content_esm(data: dict[str, Any]) -> str:
    """Emit valid ES module JS matching Vite 7's `vite:json` plugin output."""
    lines: list[str] = []
    for key, val in data.items():
        if isinstance(key, str) and _JS_IDENT_RE.match(key) and key not in _JS_RESERVED:
            serialized_val = json.dumps(val, ensure_ascii=False)
            lines.append(f"export const {key} = {serialized_val};")
    default_json = json.dumps(data, ensure_ascii=False, indent=2)
    lines.append(f"export default {default_json};")
    return "\n".join(lines) + "\n"


def install_site_content_override(
    page: Page,
    overrides: dict[str, Any] | None = None,
    *,
    full_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Intercept Vite dev `/src/config/site-content.json*` in memory without disk mutation.

    MUST be called before `page.goto(...)` on the Vite dev server.
    """
    if full_data is not None:
        merged = copy.deepcopy(full_data)
    else:
        base = load_base_site_content()
        merged = deep_merge(base, overrides or {})

    esm_body = build_site_content_esm(merged)

    def _handle(route: Route) -> None:
        route.fulfill(
            status=200,
            content_type="text/javascript; charset=utf-8",
            headers={"Cache-Control": "no-store"},
            body=esm_body,
        )

    page.route("**/src/config/site-content.json*", _handle)
    return merged


def encode_github_content_b64(data: dict[str, Any]) -> str:
    """Encode a site-content dict as UTF-8 JSON base64 (matching GitHub Contents API)."""
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def decode_github_content_b64(b64_text: str) -> dict[str, Any]:
    """Decode GitHub Contents API base64 payload (stripping embedded newlines) to dict."""
    cleaned = b64_text.replace("\n", "").replace("\r", "")
    raw_bytes = base64.b64decode(cleaned, validate=True)
    return json.loads(raw_bytes.decode("utf-8"))


class StatefulGitHubContentMock:
    """In-memory stateful mock of the GitHub Contents API for `/admin` CMS tests.

    Faithfully mirrors GitHub's wire contract:
    - GET returns `{ "content": "<utf8_base64>", "sha": "<current_sha>" }`
    - PUT validates `body.sha == current_sha` (409 on mismatch), updates stored content,
      advances `sha` (`sha-1` -> `sha-2` -> ...), and returns `{ "content": { "sha": "<new_sha>" } }`.
    - Handles CORS OPTIONS preflight cleanly for cross-origin loopback fetches.
    """

    def __init__(
        self,
        initial_content: dict[str, Any] | None = None,
        initial_sha: str = "sha-1",
    ) -> None:
        self.content: dict[str, Any] = (
            copy.deepcopy(initial_content)
            if initial_content is not None
            else load_base_site_content()
        )
        self.sha: str = initial_sha
        self._sha_counter: int = 1
        self._used_shas: set[str] = {initial_sha}
        self.get_requests: list[dict[str, Any]] = []
        self.put_requests: list[dict[str, Any]] = []
        self.force_get_status: int | str | None = None
        self.force_put_status: int | str | None = None

    def _next_sha(self) -> str:
        while True:
            self._sha_counter += 1
            candidate = f"sha-{self._sha_counter}"
            if candidate not in self._used_shas:
                self._used_shas.add(candidate)
                self.sha = candidate
                return self.sha

    def _error_payload(self, status: int) -> str:
        messages = {
            401: "Bad credentials",
            403: "Resource not accessible by personal access token",
            404: "Not Found",
            409: "client/src/config/site-content.json does not match current sha",
            500: "Internal Server Error",
        }
        return json.dumps({"message": messages.get(status, f"HTTP {status}")})

    def handle_get_payload(self) -> tuple[int, dict[str, Any]]:
        """Pure-Python GET simulation helper (also used by --self-check)."""
        if isinstance(self.force_get_status, int):
            return self.force_get_status, json.loads(self._error_payload(self.force_get_status))
        return 200, {
            "content": encode_github_content_b64(self.content),
            "sha": self.sha,
        }

    def handle_put_payload(self, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """Pure-Python PUT simulation helper (also used by --self-check)."""
        if isinstance(self.force_put_status, int):
            return self.force_put_status, json.loads(self._error_payload(self.force_put_status))
        if not isinstance(body, dict):
            return 422, {"message": "Invalid base64 or JSON content"}
        incoming_sha = body.get("sha")
        if incoming_sha != self.sha:
            return 409, json.loads(self._error_payload(409))
        try:
            decoded = decode_github_content_b64(str(body.get("content", "")))
        except Exception:
            return 422, {"message": "Invalid base64 or JSON content"}
        if not isinstance(decoded, dict):
            return 422, {"message": "Invalid base64 or JSON content"}
        self.content = decoded
        new_sha = self._next_sha()
        return 200, {"content": {"sha": new_sha}}

    def install(self, page: Page) -> "StatefulGitHubContentMock":
        def _handler(route: Route) -> None:
            req = route.request
            method = req.method.upper()
            headers = {k.lower(): v for k, v in req.headers.items()}

            if method == "OPTIONS":
                route.fulfill(status=204, headers=_CORS_HEADERS, body="")
                return

            if method == "GET":
                parsed = urlparse(req.url)
                qs = parse_qs(parsed.query)
                self.get_requests.append(
                    {
                        "url": req.url,
                        "method": method,
                        "headers": headers,
                        "ref": qs.get("ref", [None])[0],
                    }
                )
                if self.force_get_status == "network_error":
                    route.abort("failed")
                    return
                status, payload = self.handle_get_payload()
                route.fulfill(
                    status=status,
                    content_type="application/json; charset=utf-8",
                    headers={**_CORS_HEADERS, "Cache-Control": "no-store"},
                    body=json.dumps(payload),
                )
                return

            if method == "PUT":
                raw_post = req.post_data or "{}"
                try:
                    parsed_body = json.loads(raw_post)
                except Exception:
                    self.put_requests.append(
                        {
                            "url": req.url,
                            "method": method,
                            "headers": headers,
                            "raw_body": raw_post,
                            "sha": None,
                            "branch": None,
                            "message": None,
                            "decoded_content": None,
                        }
                    )
                    if self.force_put_status == "network_error":
                        route.abort("failed")
                        return
                    route.fulfill(
                        status=422,
                        content_type="application/json; charset=utf-8",
                        headers={**_CORS_HEADERS, "Cache-Control": "no-store"},
                        body=json.dumps({"message": "Invalid base64 or JSON content"}),
                    )
                    return

                decoded_content: dict[str, Any] | None = None
                if isinstance(parsed_body, dict):
                    try:
                        decoded_obj = decode_github_content_b64(
                            str(parsed_body.get("content", ""))
                        )
                        if isinstance(decoded_obj, dict):
                            decoded_content = decoded_obj
                    except Exception:
                        decoded_content = None

                self.put_requests.append(
                    {
                        "url": req.url,
                        "method": method,
                        "headers": headers,
                        "raw_body": parsed_body,
                        "sha": parsed_body.get("sha") if isinstance(parsed_body, dict) else None,
                        "branch": parsed_body.get("branch") if isinstance(parsed_body, dict) else None,
                        "message": parsed_body.get("message") if isinstance(parsed_body, dict) else None,
                        "decoded_content": decoded_content,
                    }
                )
                if self.force_put_status == "network_error":
                    route.abort("failed")
                    return
                status, payload = self.handle_put_payload(parsed_body)
                route.fulfill(
                    status=status,
                    content_type="application/json; charset=utf-8",
                    headers={**_CORS_HEADERS, "Cache-Control": "no-store"},
                    body=json.dumps(payload),
                )
                return

            route.fulfill(
                status=405,
                content_type="application/json",
                headers=_CORS_HEADERS,
                body='{"message":"Method Not Allowed"}',
            )

        page.route(GITHUB_CONTENT_API_PATTERN, _handler)
        return self


class FormspreeMock:
    """Records Formspree POST submissions and returns configurable 200/500/network_error."""

    def __init__(self, status: int | str = 200) -> None:
        self.status: int | str = status
        self.requests: list[dict[str, Any]] = []

    def install(self, page: Page) -> "FormspreeMock":
        def _handler(route: Route) -> None:
            req = route.request
            if req.method.upper() == "OPTIONS":
                route.fulfill(status=204, headers=_CORS_HEADERS, body="")
                return
            payload: Any = None
            raw = req.post_data or ""
            try:
                payload = json.loads(raw)
            except Exception:
                payload = raw
            self.requests.append(
                {
                    "url": req.url,
                    "method": req.method.upper(),
                    "headers": dict(req.headers),
                    "payload": payload,
                }
            )
            if self.status == "network_error":
                route.abort("failed")
                return
            code = int(self.status)
            body = '{"ok": true}' if 200 <= code < 300 else '{"error": "Submission failed"}'
            route.fulfill(
                status=code,
                content_type="application/json; charset=utf-8",
                headers=_CORS_HEADERS,
                body=body,
            )

        page.route("https://formspree.io/f/*", _handler)
        return self


class MailchimpMock:
    """Records Mailchimp newsletter POST requests (supports `mode: 'no-cors'` and abort)."""

    def __init__(self, status: int | str = 200) -> None:
        self.status: int | str = status
        self.requests: list[dict[str, Any]] = []

    def install(self, page: Page) -> "MailchimpMock":
        def _handler(route: Route) -> None:
            req = route.request
            self.requests.append(
                {
                    "url": req.url,
                    "method": req.method.upper(),
                    "post_data": req.post_data or "",
                }
            )
            if self.status == "network_error":
                route.abort("failed")
                return
            route.fulfill(
                status=int(self.status),
                content_type="text/plain; charset=utf-8",
                headers=_CORS_HEADERS,
                body="ok",
            )

        page.route("**/*list-manage.com/subscribe/post*", _handler)
        return self


class GA4Mock:
    """Intercepts Google Analytics gtag.js loads to verify AgeGate gating."""

    def __init__(self) -> None:
        self.requests: list[str] = []

    def install(self, page: Page) -> "GA4Mock":
        def _handler(route: Route) -> None:
            self.requests.append(route.request.url)
            route.fulfill(
                status=200,
                content_type="text/javascript; charset=utf-8",
                body="window.__rsGtagScriptLoaded = true;",
            )

        page.route("https://www.googletagmanager.com/gtag/js*", _handler)
        return self


class PlausibleMock:
    """Intercepts Plausible Analytics script.js and /api/event beacons to verify
    AgeGate gating and live CSP compliance across both script-src and connect-src.
    """

    def __init__(self, *, emit_pageview: bool = True) -> None:
        self.emit_pageview = emit_pageview
        self.script_requests: list[str] = []
        self.event_requests: list[dict[str, Any]] = []

    @property
    def requests(self) -> list[str]:
        """All intercepted Plausible URLs (script + event) for parity with GA4Mock."""
        return [*self.script_requests, *(req["url"] for req in self.event_requests)]

    def install(self, page: Page) -> "PlausibleMock":
        def _script_handler(route: Route) -> None:
            self.script_requests.append(route.request.url)
            if self.emit_pageview:
                body = (
                    "(() => {\n"
                    "  window.__rsPlausibleScriptLoaded = true;\n"
                    "  window.__rsPlausibleEventOk = false;\n"
                    "  const el = document.querySelector('script[data-plausible-analytics=\"true\"]');\n"
                    "  const domain = el ? (el.getAttribute('data-domain') || '') : '';\n"
                    "  fetch('https://plausible.io/api/event', {\n"
                    "    method: 'POST',\n"
                    "    headers: { 'Content-Type': 'text/plain' },\n"
                    "    body: JSON.stringify({ n: 'pageview', u: window.location.href, d: domain }),\n"
                    "  })\n"
                    "    .then((res) => { window.__rsPlausibleEventOk = res.ok; })\n"
                    "    .catch((err) => { window.__rsPlausibleEventErr = String(err); });\n"
                    "})();\n"
                )
            else:
                body = "window.__rsPlausibleScriptLoaded = true;\n"
            route.fulfill(
                status=200,
                content_type="text/javascript; charset=utf-8",
                body=body,
            )

        def _event_handler(route: Route) -> None:
            req = route.request
            if req.method.upper() == "OPTIONS":
                route.fulfill(status=204, headers=_CORS_HEADERS, body="")
                return
            raw_post = req.post_data or ""
            parsed_payload: Any = raw_post
            try:
                parsed_payload = json.loads(raw_post)
            except Exception:
                pass
            self.event_requests.append(
                {
                    "url": req.url,
                    "method": req.method.upper(),
                    "payload": parsed_payload,
                }
            )
            route.fulfill(
                status=202,
                content_type="text/plain; charset=utf-8",
                headers={"Access-Control-Allow-Origin": "*"},
                body="ok",
            )

        page.route("https://plausible.io/js/script.js*", _script_handler)
        page.route("https://plausible.io/api/event*", _event_handler)
        return self


class PaymentRedirectMock:
    """Intercepts external payment redirects (`buy.stripe.com` and non-Stripe processors)."""

    def __init__(self, hosts: tuple[str, ...] = ("buy.stripe.com", "pay.adultprocessor.example")) -> None:
        self.hosts = hosts
        self.urls: list[str] = []

    def install(self, page: Page) -> "PaymentRedirectMock":
        def _handler(route: Route) -> None:
            self.urls.append(route.request.url)
            route.fulfill(
                status=200,
                content_type="text/html; charset=utf-8",
                body=(
                    "<!doctype html><html><head><title>Mock Payment Checkout</title></head>"
                    "<body><h1>Mock Payment Processor</h1></body></html>"
                ),
            )

        for host in self.hosts:
            page.route(f"https://{host}/**", _handler)
        return self


class CalendarEmbedMock:
    """Intercepts Google Calendar iframe embeds cleanly."""

    def __init__(self) -> None:
        self.urls: list[str] = []

    def install(self, page: Page) -> "CalendarEmbedMock":
        def _handler(route: Route) -> None:
            self.urls.append(route.request.url)
            route.fulfill(
                status=200,
                content_type="text/html; charset=utf-8",
                body="<!doctype html><html><body><div>Mock Calendar</div></body></html>",
            )

        page.route("https://calendar.google.com/**", _handler)
        return self


_VITE_REACT_REFRESH_PREAMBLE_RE = re.compile(
    r'<script\s+type="module">(\s*import\s+\{\s*injectIntoGlobalHook\s*\}\s+from\s+"/@react-refresh";'
    r"\s*injectIntoGlobalHook\(window\);"
    r"\s*window\.\$RefreshReg\$\s*=\s*\(\)\s*=>\s*\{\};"
    r"\s*window\.\$RefreshSig\$\s*=\s*\(\)\s*=>\s*\(type\)\s*=>\s*type;\s*)</script>"
)


def install_csp_header_injector(
    page: Page,
    csp_value: str,
    *,
    externalize_vite_react_refresh_port: int | None = None,
) -> None:
    """Inject a parsed Content-Security-Policy header onto local HTML document responses.

    Uses `route.fallback()` for non-document requests so other page/context routes
    (e.g. site-content overrides and the dev /@vite/client shim) continue to run.
    When `externalize_vite_react_refresh_port` is provided for Vite dev CSP tests,
    moves ONLY `@vitejs/plugin-react`'s exact 4-line dev preamble into a same-origin
    module script while enforcing `csp_value` 100% verbatim without `'unsafe-inline'`.
    """
    preamble_box = [""]

    def _handler(route: Route) -> None:
        if route.request.resource_type != "document":
            route.fallback()
            return
        response = route.fetch()
        headers = dict(response.headers)
        headers["content-security-policy"] = csp_value
        body_bytes = response.body()
        if (
            externalize_vite_react_refresh_port is not None
            and urlparse(route.request.url).port == externalize_vite_react_refresh_port
        ):
            html = body_bytes.decode("utf-8")
            match = _VITE_REACT_REFRESH_PREAMBLE_RE.search(html)
            if match:
                preamble_box[0] = match.group(1)
                html = (
                    html[: match.start()]
                    + '<script type="module" src="/@e2e-react-refresh-preamble.js"></script>'
                    + html[match.end() :]
                )
                body_bytes = html.encode("utf-8")
                headers.pop("content-length", None)
        route.fulfill(
            status=response.status,
            headers=headers,
            body=body_bytes,
        )

    page.route("http://127.0.0.1:*/**", _handler)
    if externalize_vite_react_refresh_port is not None:

        def _preamble_handler(route: Route) -> None:
            route.fulfill(
                status=200,
                content_type="text/javascript; charset=utf-8",
                headers={"Cache-Control": "no-store"},
                body=preamble_box[0],
            )

        page.route(
            f"http://127.0.0.1:{externalize_vite_react_refresh_port}/@e2e-react-refresh-preamble.js",
            _preamble_handler,
        )
