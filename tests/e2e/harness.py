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
    "formspree.io",
    "list-manage.com",
    "t.me",
    "throne.com",
    "example.com",
    "api.github.com",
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
        try:
            self.context.close()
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
            self._playwright = sync_playwright().start()

        if engine not in self._browsers:
            launcher = getattr(self._playwright, engine)
            self._browsers[engine] = launcher.launch(headless=True)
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
        page.set_default_timeout(12000)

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

        if block_external_nav:
            def _external_guard(route: Route) -> None:
                url = route.request.url
                parsed = urlparse(url)
                host = parsed.hostname or ""
                if host in ("127.0.0.1", "localhost", "") or not _host_matches_blocked(host):
                    route.continue_()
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

            context.route("**/*", _external_guard)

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
