"""Tier 1 — In-App Admin CMS (/admin) & Security Headers / Config Verification.

Covers Feature Areas 13–14 with >= 5 distinct genuine tests per area (11 tests total).
"""

from __future__ import annotations

import json
import re
import unittest
import xml.etree.ElementTree as ET
from datetime import date, timedelta

from playwright.sync_api import expect

from tests.e2e import REPO_ROOT
from tests.e2e.audits import (
    get_netlify_global_headers,
    parse_csp_directives,
    parse_netlify_toml,
)
from tests.e2e.harness import get_runtime
from tests.e2e.helpers import (
    ADMIN_SAVED_RE,
    click_admin_tab,
    expand_admin_section,
    goto_route,
    wait_raf,
)
from tests.e2e.mocks import StatefulGitHubContentMock, install_csp_header_injector


class TestTier1AdminCMS(unittest.TestCase):
    """Feature Area 13: In-App Admin CMS (/admin on Vite dev + mocked GitHub Contents API, 6 tests)."""

    def test_01_admin_token_setup_saves_capacitor_storage_and_fetches_content(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1280, "height": 900}, age_verified=True) as s:
            gh = StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")

            expect(s.page.get_by_text(re.compile(r"Connect GitHub", re.I))).to_be_visible()
            pat_input = s.page.locator('input[type="password"]').first
            expect(pat_input).to_be_visible()
            pat_input.fill("github_pat_e2e_test_token_123")
            s.page.get_by_role("button", name=re.compile(r"Save token", re.I)).click()

            expect(s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))).to_be_visible()
            stored_pat = s.page.evaluate('() => window.localStorage.getItem("CapacitorStorage.rs-gh-pat")')
            self.assertEqual(stored_pat, "github_pat_e2e_test_token_123")
            self.assertEqual(len(gh.get_requests), 1)
            s.assert_no_runtime_errors()

    def test_02_admin_fetch_sends_bearer_auth_api_version_and_no_store_cache(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_verify_headers_456",
            install_fetch_spy=True,
        ) as s:
            gh = StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")
            expect(s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))).to_be_visible()

            self.assertGreaterEqual(len(gh.get_requests), 1)
            req = gh.get_requests[0]
            self.assertEqual(req["headers"].get("authorization"), "Bearer github_pat_verify_headers_456")
            self.assertEqual(req["headers"].get("accept"), "application/vnd.github+json")
            self.assertEqual(req["headers"].get("x-github-api-version"), "2022-11-28")
            self.assertEqual(req["ref"], "main")

            # Verify fetchContent passed cache: "no-store" to window.fetch.
            gh_fetches = [c for c in s.fetch_calls() if "api.github.com" in c["url"]]
            self.assertTrue(len(gh_fetches) >= 1, f"Expected GitHub fetch call, saw: {s.fetch_calls()}")
            self.assertEqual(
                gh_fetches[0]["cache"],
                "no-store",
                f"Expected fetchContent() to pass cache: 'no-store', saw {gh_fetches[0]!r}",
            )
            s.assert_no_runtime_errors()

    def test_03_admin_loads_all_content_sections_from_mocked_github(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_sections_789",
        ) as s:
            StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")
            expect(s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))).to_be_visible()

            expected_sections = [
                r"Commissions",
                r"Announcement",
                r"Brand",
                r"Services",
                r"FAQ",
                r"Events",
                r"Testimonials",
                r"Vault",
                r"Welcome\s*gift",
                r"Themed\s*days",
                r"Social",
            ]
            main = s.page.locator("main")
            for pat in expected_sections:
                expect(main.get_by_role("button", name=re.compile(pat, re.I)).first).to_be_visible()
            s.assert_no_runtime_errors()

    def test_04_admin_edits_brand_commission_and_service_then_saves_utf8_put(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_save_001",
        ) as s:
            gh = StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")
            expect(s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))).to_be_visible()

            # Change commissions status to waitlist
            expand_admin_section(s.page, re.compile(r"Commissions", re.I))
            s.page.get_by_role("button", name=re.compile(r"Waitlist", re.I)).first.click()

            # Edit brand location
            expand_admin_section(s.page, re.compile(r"^Brand", re.I))
            loc_input = s.page.locator("main").get_by_label(re.compile(r"^Location$", re.I)).first
            expect(loc_input).to_be_visible()
            loc_input.fill("San Francisco — SoMa")

            # Save & publish
            s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I)).click()
            expect(s.page.get_by_text(ADMIN_SAVED_RE).first).to_be_visible()

            self.assertEqual(len(gh.put_requests), 1)
            put_req = gh.put_requests[0]
            self.assertEqual(put_req["sha"], "sha-1")
            self.assertEqual(put_req["branch"], "main")
            decoded = put_req["decoded_content"]
            self.assertIsNotNone(decoded)
            assert decoded is not None
            self.assertEqual(decoded["commissions"]["status"], "waitlist")
            self.assertEqual(decoded["brand"]["location"], "San Francisco — SoMa")
            # Ensure UTF-8 emoji in existing services survived round-trip encoding.
            self.assertEqual(decoded["services"][0]["emoji"], "📸")
            s.assert_no_runtime_errors()

    def test_05_admin_raw_json_tab_displays_and_saves_valid_json(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_rawjson_002",
        ) as s:
            gh = StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")
            expect(s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))).to_be_visible()

            click_admin_tab(s.page, re.compile(r"Raw JSON", re.I))
            textarea = s.page.locator("main textarea").first
            expect(textarea).to_be_visible()
            current_json = json.loads(textarea.input_value())
            self.assertEqual(current_json["brand"]["name"], "Rubber Succubus")

            current_json["brand"]["location"] = "Los Angeles"
            textarea.fill(json.dumps(current_json, ensure_ascii=False, indent=2))
            s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I)).click()

            expect(s.page.get_by_text(ADMIN_SAVED_RE).first).to_be_visible()
            self.assertEqual(len(gh.put_requests), 1)
            self.assertEqual(gh.put_requests[0]["decoded_content"]["brand"]["location"], "Los Angeles")
            s.assert_no_runtime_errors()

    def test_06_admin_sign_out_clears_pat_and_returns_to_setup(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_signout_003",
        ) as s:
            StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")
            sign_out = s.page.get_by_role("button", name=re.compile(r"Sign out", re.I))
            expect(sign_out).to_be_visible()
            sign_out.click()

            expect(s.page.get_by_text(re.compile(r"Connect GitHub", re.I))).to_be_visible()
            remaining = s.page.evaluate('() => window.localStorage.getItem("CapacitorStorage.rs-gh-pat")')
            self.assertIsNone(remaining)
            s.assert_no_runtime_errors()


class TestTier1SecurityHeadersAndConfig(unittest.TestCase):
    """Feature Area 14: Security Headers & Static Config Checks (5 tests)."""

    def test_01_netlify_toml_build_publish_spa_redirect_and_immutable_assets(self) -> None:
        cfg = parse_netlify_toml(REPO_ROOT)
        self.assertEqual(cfg.get("build", {}).get("publish"), "dist/public")
        redirects = cfg.get("redirects", [])
        self.assertTrue(
            any(
                r.get("from") == "/*" and r.get("to") == "/index.html" and int(r.get("status", 0)) == 200
                for r in redirects
            ),
            f"Missing SPA redirect /* -> /index.html 200 in netlify.toml: {redirects}",
        )
        headers = cfg.get("headers", [])
        asset_cache = [
            h.get("values", {}).get("Cache-Control", "")
            for h in headers
            if h.get("for") == "/assets/*"
        ]
        self.assertTrue(
            any("immutable" in c.lower() and "max-age=31536000" in c.lower() for c in asset_cache),
            f"Missing immutable Cache-Control for /assets/*: {asset_cache}",
        )

    def test_02_netlify_toml_referrer_policy_is_no_referrer(self) -> None:
        headers = get_netlify_global_headers(REPO_ROOT)
        self.assertEqual(
            headers.get("Referrer-Policy", "").strip().lower(),
            "no-referrer",
            f"Expected Referrer-Policy = 'no-referrer' for visitor privacy, got: {headers.get('Referrer-Policy')!r}",
        )

    def test_03_netlify_toml_nosniff_xfo_deny_and_permissions_policy(self) -> None:
        headers = get_netlify_global_headers(REPO_ROOT)
        self.assertEqual(headers.get("X-Content-Type-Options", "").strip().lower(), "nosniff")
        self.assertEqual(headers.get("X-Frame-Options", "").strip().upper(), "DENY")
        perm_policy = headers.get("Permissions-Policy", "").strip()
        self.assertTrue(len(perm_policy) >= 10, f"Missing or empty Permissions-Policy in netlify.toml: {perm_policy!r}")
        for feature in ("camera=()", "microphone=()", "geolocation=()"):
            self.assertIn(feature, perm_policy.replace(" ", "").lower())

    def test_04_netlify_toml_csp_present_and_zero_runtime_violations(self) -> None:
        headers = get_netlify_global_headers(REPO_ROOT)
        csp = headers.get("Content-Security-Policy", "").strip()
        self.assertTrue(len(csp) > 30, f"Missing Content-Security-Policy in netlify.toml: {csp!r}")
        directives = parse_csp_directives(csp)
        for req_dir in ("default-src", "script-src", "style-src", "img-src", "connect-src", "frame-src"):
            self.assertIn(req_dir, directives, f"CSP missing required directive {req_dir!r}: {csp}")

        # Enforce the parsed netlify.toml CSP live on preview HTML responses!
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}, collect_csp_violations=True) as s:
            install_csp_header_injector(s.page, csp)
            for path in ("/", "/services", "/connect", "/faq"):
                goto_route(s.page, rt.preview_url, path)
                wait_raf(s.page, 4)
                violations = s.csp_violations()
                self.assertEqual(
                    violations,
                    [],
                    f"CSP violations on {path} under netlify.toml CSP ({csp}): {violations}",
                )
            s.assert_no_runtime_errors()

    def test_05_robots_txt_and_sitemap_xml_integrity(self) -> None:
        robots_txt = (REPO_ROOT / "client" / "public" / "robots.txt").read_text(encoding="utf-8")
        self.assertIn("Disallow: /admin", robots_txt)
        self.assertIn("Disallow: /checkout/", robots_txt)
        self.assertIn("Sitemap: https://rubbersuccubus.com/sitemap.xml", robots_txt)

        sitemap_raw = (REPO_ROOT / "client" / "public" / "sitemap.xml").read_text(encoding="utf-8")
        root = ET.fromstring(sitemap_raw)
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        url_nodes = root.findall("sm:url", ns)
        locs: list[str] = []
        lastmods: list[str] = []
        for node in url_nodes:
            loc_el = node.find("sm:loc", ns)
            lm_el = node.find("sm:lastmod", ns)
            self.assertIsNotNone(loc_el)
            assert loc_el is not None and loc_el.text
            locs.append(loc_el.text.strip())
            if lm_el is not None and lm_el.text:
                lastmods.append(lm_el.text.strip())

        expected_urls = {
            "https://rubbersuccubus.com/",
            "https://rubbersuccubus.com/services",
            "https://rubbersuccubus.com/gallery",
            "https://rubbersuccubus.com/custom-order",
            "https://rubbersuccubus.com/faq",
            "https://rubbersuccubus.com/connect",
            "https://rubbersuccubus.com/events",
        }
        self.assertTrue(expected_urls.issubset(set(locs)), f"Sitemap missing expected URLs: {expected_urls - set(locs)}")
        for forbidden in ("/admin", "/checkout"):
            self.assertFalse(any(forbidden in u for u in locs), f"Sitemap must exclude {forbidden}: {locs}")
        self.assertEqual(len(lastmods), len(locs), "Every sitemap <url> should have a <lastmod> date")
        for lm in lastmods:
            parsed_d = date.fromisoformat(lm)
            self.assertGreaterEqual(parsed_d, date(2026, 1, 1))
            self.assertLessEqual(parsed_d, date.today() + timedelta(days=2))


if __name__ == "__main__":
    unittest.main()
