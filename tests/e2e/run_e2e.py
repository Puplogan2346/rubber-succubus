#!/usr/bin/env python3
"""Single CLI runner for the Rubber Succubus 4-Tier Opaque-Box E2E & Visual Test Suite.

Usage examples:
  python3 tests/e2e/run_e2e.py --self-check
  python3 tests/e2e/run_e2e.py --list --all
  python3 tests/e2e/run_e2e.py --list --tier 1
  python3 tests/e2e/run_e2e.py --tier 1
  python3 tests/e2e/run_e2e.py --tier 1 --tier 2 -k admin
  python3 tests/e2e/run_e2e.py --all --screenshot-dir /tmp/rs_shots
"""

from __future__ import annotations

import argparse
import io
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Iterable

# Ensure PLAYWRIGHT_BROWSERS_PATH (even if exported empty) and repo root sys.path are set before imports.
if not os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "").strip():
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = "/opt/ms-playwright"

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests.e2e import ensure_playwright_browsers_path  # noqa: E402
from tests.e2e.audits import (  # noqa: E402
    compute_contrast_ratio,
    parse_netlify_toml,
)
from tests.e2e.harness import (  # noqa: E402
    BLOCKED_EXTERNAL_HOSTS,
    VITE_CLIENT_MJS_PATH,
    VITE_DEV_NO_WS_CLIENT_SHIM,
    E2ERuntime,
    ViteServerProcess,
    _host_matches_blocked,
    allocate_free_port,
    check_vite_client_shim_parity,
    contains_websocket_reference,
    extract_esm_exports,
    find_vite_command,
    get_runtime,
)
from tests.e2e.mocks import (  # noqa: E402
    StatefulGitHubContentMock,
    build_site_content_esm,
    encode_github_content_b64,
    load_base_site_content,
)
from tests.e2e.privacy import verify_location_privacy_matcher  # noqa: E402

TIER_MODULES: dict[int, list[str]] = {
    1: [
        "tests.e2e.test_tier1_core",
        "tests.e2e.test_tier1_conversion",
        "tests.e2e.test_tier1_content_seo",
        "tests.e2e.test_tier1_admin_security",
    ],
    2: [
        "tests.e2e.test_tier2_forms_routing",
        "tests.e2e.test_tier2_admin_config",
        "tests.e2e.test_tier2_a11y_visual",
    ],
    3: [
        "tests.e2e.test_tier3_pairwise",
    ],
    4: [
        "tests.e2e.test_tier4_journeys_visual",
    ],
}

TIER_LABELS: dict[int, str] = {
    1: "Tier 1 — Feature Coverage (14 Areas)",
    2: "Tier 2 — Boundary, Corner Cases, A11y & WCAG AA Contrast (14 Areas)",
    3: "Tier 3 — Cross-Feature Pairwise Combinations",
    4: "Tier 4 — Adult Gay-Rubber Creator Journeys & Multi-Breakpoint Visual Checks",
}


def _iter_tests(suite: unittest.TestSuite) -> Iterable[unittest.TestCase]:
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _iter_tests(item)
        else:
            yield item


def load_tier_suite(tiers: list[int], name_filter: str | None = None) -> dict[int, unittest.TestSuite]:
    loader = unittest.TestLoader()
    by_tier: dict[int, unittest.TestSuite] = {}
    needle = name_filter.lower() if name_filter else None

    for tier in tiers:
        tier_suite = unittest.TestSuite()
        for mod_name in TIER_MODULES[tier]:
            loaded = loader.loadTestsFromName(mod_name)
            for test in _iter_tests(loaded):
                if needle is None or needle in test.id().lower():
                    tier_suite.addTest(test)
        by_tier[tier] = tier_suite
    return by_tier


def run_self_check() -> int:
    """Verify harness, mocks, WCAG math, config parser, preflight errors, and live
    Chromium + WebKit headless Canvas 2D / clipboard spy / Pillow smoke checks
    without requiring `dist/public` or mutating the repository.
    """
    from PIL import Image

    checks: list[tuple[str, bool, str]] = []

    def _record(name: str, ok: bool, detail: str) -> None:
        checks.append((name, ok, detail))
        mark = "PASS" if ok else "FAIL"
        print(f"  [{mark}] {name}: {detail}")

    print("Running Rubber Succubus E2E harness --self-check...")

    # 1. Ephemeral port allocator
    p1 = allocate_free_port()
    p2 = allocate_free_port()
    _record(
        "ephemeral_port_allocator",
        1024 <= p1 <= 65535 and 1024 <= p2 <= 65535 and p1 != 4173 and p1 != 5173,
        f"allocated ports {p1}, {p2}",
    )

    # 2. Missing node_modules fail-fast error
    with tempfile.TemporaryDirectory(prefix="rs_check_nomod_") as empty_dir:
        try:
            find_vite_command(Path(empty_dir))
            _record("preflight_missing_node_modules", False, "expected RuntimeError, got none")
        except RuntimeError as exc:
            ok = "pnpm install" in str(exc)
            _record("preflight_missing_node_modules", ok, str(exc))

    # 3. Missing dist/public/index.html fail-fast error
    with tempfile.TemporaryDirectory(prefix="rs_check_nodist_") as nodist_dir:
        proc = ViteServerProcess("preview", repo_root=Path(nodist_dir))
        try:
            proc.preflight()
            _record("preflight_missing_dist_public", False, "expected RuntimeError, got none")
        except RuntimeError as exc:
            ok = "dist/public/index.html" in str(exc) and "pnpm build" in str(exc)
            _record("preflight_missing_dist_public", ok, str(exc))

    # 4. WCAG 2.1 luminance & contrast ratio math
    c_bw = compute_contrast_ratio((255, 255, 255, 255), (0, 0, 0))
    c_cream = compute_contrast_ratio((237, 232, 220, 255), (0, 0, 0))
    c_garnet_aa = compute_contrast_ratio((225, 71, 84, 255), (0, 0, 0))  # oklch(0.62 0.19 20)
    c_garnet_low = compute_contrast_ratio((151, 0, 31, 255), (0, 0, 0))  # oklch(0.42 0.18 20)
    c_cream_65 = compute_contrast_ratio((237, 232, 220, 166), (0, 0, 0))  # cream/65 over #000
    math_ok = (
        abs(c_bw - 21.0) < 0.01
        and c_cream > 16.0
        and c_garnet_aa >= 4.5
        and c_garnet_low < 4.5
        and c_cream_65 >= 6.0
    )
    _record(
        "wcag_contrast_math",
        math_ok,
        f"B/W={c_bw:.2f}, cream={c_cream:.2f}, garnetAA={c_garnet_aa:.2f}, garnetLow={c_garnet_low:.2f}, cream65={c_cream_65:.2f}",
    )

    # 5. Dynamic site-content.json read & ESM builder (including strict-mode ES reserved words)
    base_content = load_base_site_content()
    esm = build_site_content_esm(base_content)
    strict_esm = build_site_content_esm(
        {
            "static": 1,
            "private": 2,
            "protected": 3,
            "public": 4,
            "interface": 5,
            "implements": 6,
            "package": 7,
            "eval": 8,
            "arguments": 9,
            "validKey": 10,
        }
    )
    strict_ok = (
        "export const validKey = 10;" in strict_esm
        and all(
            f"export const {kw} =" not in strict_esm
            for kw in ("static", "private", "protected", "public", "interface", "implements", "package", "eval", "arguments")
        )
    )
    esm_ok = (
        "export default {" in esm
        and "export const brand =" in esm
        and "Rubber Succubus" in esm
        and "📸" in esm
        and strict_ok
    )
    _record(
        "site_content_esm_builder",
        esm_ok,
        f"{len(esm)} bytes, keys={len(base_content)}, strict_reserved_guarded={strict_ok}",
    )

    # 6. Stateful GitHub Contents API mock (GET/PUT SHA advancement, collision guard, 409 mismatch, malformed PUT 422)
    gh = StatefulGitHubContentMock(initial_content=base_content)
    st_get, get_body = gh.handle_get_payload()
    modified = dict(base_content)
    modified["brand"] = dict(base_content["brand"], location="Studio East")
    st_put1, put1_body = gh.handle_put_payload(
        {"sha": get_body["sha"], "content": encode_github_content_b64(modified)}
    )
    st_put_bad, _ = gh.handle_put_payload(
        {"sha": "sha-1", "content": encode_github_content_b64(modified)}
    )
    st_put_422, _ = gh.handle_put_payload(
        {"sha": gh.sha, "content": "!!!not-valid-base64!!!"}
    )
    st_put_422_trailing, _ = gh.handle_put_payload(
        {"sha": gh.sha, "content": "e30=!!!"}
    )
    gh_sha3 = StatefulGitHubContentMock(initial_content=base_content, initial_sha="sha-3")
    st_sha3_1, body_sha3_1 = gh_sha3.handle_put_payload(
        {"sha": "sha-3", "content": encode_github_content_b64(modified)}
    )
    st_sha3_2, body_sha3_2 = gh_sha3.handle_put_payload(
        {"sha": gh_sha3.sha, "content": encode_github_content_b64(modified)}
    )
    sha3_seq = ["sha-3", body_sha3_1.get("content", {}).get("sha"), body_sha3_2.get("content", {}).get("sha")]
    gh_ok = (
        st_get == 200
        and get_body["sha"] == "sha-1"
        and st_put1 == 200
        and put1_body["content"]["sha"] == "sha-2"
        and st_put_bad == 409
        and st_put_422 == 422
        and st_put_422_trailing == 422
        and st_sha3_1 == 200
        and st_sha3_2 == 200
        and len(set(sha3_seq)) == 3
        and gh.content["brand"]["location"] == "Studio East"
    )
    _record(
        "stateful_github_mock",
        gh_ok,
        f"GET={st_get}, PUT1={st_put1}->{gh.sha}, stalePUT={st_put_bad}, badB64={st_put_422}/{st_put_422_trailing}, sha3Seq={sha3_seq}",
    )

    # 7. netlify.toml stdlib tomllib parser
    toml_data = parse_netlify_toml(REPO_ROOT)
    toml_ok = toml_data.get("build", {}).get("publish") == "dist/public"
    _record("netlify_toml_parser", toml_ok, f"publish={toml_data.get('build', {}).get('publish')!r}")

    # 8. PLAYWRIGHT_BROWSERS_PATH="" empty-string fallback
    prev_pw_path = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    try:
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = ""
        resolved_pw_path = ensure_playwright_browsers_path()
        pw_fallback_ok = resolved_pw_path == "/opt/ms-playwright"
    finally:
        if prev_pw_path is None:
            os.environ.pop("PLAYWRIGHT_BROWSERS_PATH", None)
            ensure_playwright_browsers_path()
        else:
            os.environ["PLAYWRIGHT_BROWSERS_PATH"] = prev_pw_path
            ensure_playwright_browsers_path()
    _record("playwright_browsers_path_empty_fallback", pw_fallback_ok, f"resolved={resolved_pw_path!r}")

    # 9. Screenshot directory isolation policy (defaults outside repo, rejects .agents/teamwork & tracked repo dirs, cleans up temp dir)
    iso_rt = E2ERuntime(repo_root=REPO_ROOT)
    created_temp_shot_dir: Path | None = None
    prev_env_shot = os.environ.pop("E2E_SCREENSHOT_DIR", None)
    try:
        shot_dir = iso_rt.get_screenshot_dir()
        created_temp_shot_dir = shot_dir
        repo_resolved = REPO_ROOT.resolve()
        teamwork_dir = (REPO_ROOT / ".agents" / "teamwork").resolve()
        outside_repo = not shot_dir.resolve().is_relative_to(repo_resolved)
        outside_teamwork = not shot_dir.resolve().is_relative_to(teamwork_dir)

        rejected_teamwork = False
        try:
            iso_rt.set_screenshot_dir(REPO_ROOT / ".agents" / "teamwork" / "shots")
        except ValueError:
            rejected_teamwork = True

        rejected_client = False
        try:
            iso_rt.set_screenshot_dir(REPO_ROOT / "client" / "shots")
        except ValueError:
            rejected_client = True

        _record(
            "screenshot_dir_isolation",
            outside_repo and outside_teamwork and rejected_teamwork and rejected_client,
            f"default={shot_dir}, rejected_teamwork={rejected_teamwork}, rejected_client={rejected_client}",
        )
    finally:
        if prev_env_shot is not None:
            os.environ["E2E_SCREENSHOT_DIR"] = prev_env_shot
        if created_temp_shot_dir is not None and created_temp_shot_dir.exists():
            shutil.rmtree(created_temp_shot_dir, ignore_errors=True)

    # 10. Vite dev /@vite/client shim export parity & zero-WebSocket guard
    shim_ok, shim_detail = check_vite_client_shim_parity()
    _record("vite_dev_client_shim_parity", shim_ok, shim_detail)

    # 11. Blocked external hosts defense-in-depth (including plausible.io & subdomain matching)
    blocked_ok = (
        "plausible.io" in BLOCKED_EXTERNAL_HOSTS
        and _host_matches_blocked("plausible.io")
        and _host_matches_blocked("api.plausible.io")
        and _host_matches_blocked("PLAUSIBLE.IO:443")
        and _host_matches_blocked("www.googletagmanager.com")
        and _host_matches_blocked("api.github.com")
        and not _host_matches_blocked("notplausible.io")
        and not _host_matches_blocked("127.0.0.1")
    )
    _record(
        "blocked_external_hosts_plausible_and_subdomains",
        blocked_ok,
        f"count={len(BLOCKED_EXTERNAL_HOSTS)}, plausible_present={'plausible.io' in BLOCKED_EXTERNAL_HOSTS}",
    )

    # 12. Location-privacy negative-assertion matcher (rejects forbidden places, preserves SFW)
    privacy_ok, privacy_detail = verify_location_privacy_matcher()
    _record("location_privacy_matcher", privacy_ok, privacy_detail)

    rt = get_runtime()

    # 13-14. Live Playwright headless smoke check on BOTH Chromium and WebKit
    from urllib.parse import quote

    html_doc = (
        "<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'></head>"
        "<body style='margin:0;background:#000;color:oklch(0.62 0.19 20);font:16px sans-serif'>"
        "<h1>Obsidian Silk</h1></body></html>"
    )
    data_url = f"data:text/html;charset=utf-8,{quote(html_doc)}"
    try:
        for engine in ("chromium", "webkit"):
            with rt.new_context(engine=engine, viewport={"width": 390, "height": 844}, age_verified=False) as s:
                s.page.goto(data_url, wait_until="load")
                rgba = s.page.evaluate(
                    """() => {
                        const c = document.createElement('canvas'); c.width = 1; c.height = 1;
                        const ctx = c.getContext('2d', { willReadFrequently: true });
                        ctx.fillStyle = getComputedStyle(document.body).color;
                        ctx.fillRect(0, 0, 1, 1);
                        return Array.from(ctx.getImageData(0, 0, 1, 1).data);
                    }"""
                )
                s.page.evaluate("async () => { await navigator.clipboard.writeText('clipboard-ok'); }")
                writes = s.clipboard_writes()
                png_bytes = s.page.screenshot(full_page=False)
                with Image.open(io.BytesIO(png_bytes)) as img:
                    size = img.size
                engine_ok = (
                    rgba == [225, 71, 84, 255]
                    and writes == ["clipboard-ok"]
                    and size == (390, 844)
                    and len(s.page_errors) == 0
                )
                _record(
                    f"playwright_{engine}_canvas_clipboard_png",
                    engine_ok,
                    f"rgba={rgba}, clipboard={writes}, png={size}",
                )
    finally:
        rt.shutdown()

    failed = [c for c in checks if not c[1]]
    print(f"\nSelf-check summary: {len(checks) - len(failed)}/{len(checks)} passed.")
    return 0 if not failed else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Rubber Succubus 4-Tier Opaque-Box Playwright E2E & Visual Test Runner"
    )
    parser.add_argument(
        "--tier",
        type=int,
        choices=[1, 2, 3, 4],
        action="append",
        help="Run specific tier(s) (repeatable, e.g. --tier 1 --tier 2)",
    )
    parser.add_argument("--all", action="store_true", help="Run all 4 tiers")
    parser.add_argument(
        "--list",
        action="store_true",
        help="List discovered tests grouped by tier without launching Vite or browsers",
    )
    parser.add_argument(
        "--self-check",
        action="store_true",
        help="Validate imports, harness preflights, contrast math, mocks, and Playwright Chromium+WebKit smoke test",
    )
    parser.add_argument(
        "--screenshot-dir",
        type=str,
        default=None,
        help="Directory for Tier 4 visual screenshots (overrides E2E_SCREENSHOT_DIR; default is isolated temp dir)",
    )
    parser.add_argument(
        "-k",
        dest="filter",
        type=str,
        default=None,
        help="Case-insensitive substring filter on test IDs",
    )
    parser.add_argument(
        "-v",
        "--verbosity",
        type=int,
        choices=[0, 1, 2],
        default=2,
        help="unittest output verbosity (default: 2)",
    )

    args = parser.parse_args(argv)

    if args.screenshot_dir:
        os.environ["E2E_SCREENSHOT_DIR"] = args.screenshot_dir
        # Validate path immediately (blocking repo paths even on --list), but defer mkdir
        # until a test actually captures screenshots.
        get_runtime().set_screenshot_dir(args.screenshot_dir, create=False)

    if args.self_check:
        return run_self_check()

    if args.all or (args.list and not args.tier):
        selected_tiers = [1, 2, 3, 4]
    elif args.tier:
        selected_tiers = sorted(set(args.tier))
    else:
        parser.print_help()
        print("\nSpecify --tier {1,2,3,4}, --all, --list, or --self-check.")
        return 2

    suites_by_tier = load_tier_suite(selected_tiers, name_filter=args.filter)

    if args.list:
        grand_total = 0
        for tier in selected_tiers:
            tests = list(_iter_tests(suites_by_tier[tier]))
            grand_total += len(tests)
            print(f"\n=== {TIER_LABELS[tier]} ({len(tests)} tests) ===")
            by_cls: dict[str, list[str]] = {}
            for t in tests:
                cls_name = f"{t.__class__.__module__}.{t.__class__.__name__}"
                by_cls.setdefault(cls_name, []).append(t._testMethodName)
            for cls_name, methods in by_cls.items():
                print(f"  {cls_name} ({len(methods)}):")
                for m in methods:
                    print(f"    - {m}")
        print(f"\nTotal discovered tests: {grand_total}")
        return 0

    runtime = get_runtime()
    tier_results: dict[int, unittest.TestResult] = {}
    any_failure = False

    try:
        for tier in selected_tiers:
            suite = suites_by_tier[tier]
            count = suite.countTestCases()
            print(f"\n{'=' * 72}\nRunning {TIER_LABELS[tier]} ({count} tests)\n{'=' * 72}")
            runner = unittest.TextTestRunner(verbosity=args.verbosity)
            res = runner.run(suite)
            tier_results[tier] = res
            if not res.wasSuccessful():
                any_failure = True
    finally:
        runtime.shutdown()

    print(f"\n{'=' * 72}\nE2E SUMMARY\n{'=' * 72}")
    total_run = 0
    total_failures = 0
    total_errors = 0
    for tier in selected_tiers:
        res = tier_results.get(tier)
        if res is None:
            continue
        failed_ids = {t.id().split(" ")[0] for t, _ in res.failures}
        error_ids = {t.id().split(" ")[0] for t, _ in res.errors}
        skipped_ids = {t.id().split(" ")[0] for t, _ in res.skipped}
        not_passed = len(failed_ids | error_ids | skipped_ids)
        passed = max(0, res.testsRun - not_passed)
        total_run += res.testsRun
        total_failures += len(res.failures)
        total_errors += len(res.errors)
        print(
            f"  Tier {tier}: run={res.testsRun} passed={passed} "
            f"failures={len(res.failures)} errors={len(res.errors)} skipped={len(res.skipped)}"
        )
    print(f"  TOTAL : run={total_run} failures={total_failures} errors={total_errors}")
    if 4 in selected_tiers and total_run > 0 and runtime._screenshot_dir is not None:
        print(f"  Screenshots directory: {runtime._screenshot_dir}")

    if args.filter and total_run == 0:
        msg = f"ERROR: Filter -k {args.filter!r} matched 0 tests across tiers {selected_tiers}."
        print(msg, file=sys.stderr)
        print(msg)
        return 5

    return 1 if any_failure else 0


if __name__ == "__main__":
    raise SystemExit(main())
