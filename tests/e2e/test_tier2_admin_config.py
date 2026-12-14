"""Tier 2 — Boundary & Corner Cases: Admin CMS Edge Cases, Public /admin 404, & Security/Config.

Covers:
- Area 12 (2 tests here: public /admin 404 without 'Admin' title leak, static asset MIME/integrity)
- Area 13 (13 genuine Admin CMS boundary/edge tests)
- Area 14 (6 genuine Security Headers & Config boundary tests)
"""

from __future__ import annotations

import json
import re
import unittest
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date

from playwright.sync_api import Route, expect

from tests.e2e import REPO_ROOT
from tests.e2e.audits import (
    audit_mobile_input_font_sizes,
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
from tests.e2e.mocks import (
    GITHUB_CONTENT_API_PATTERN,
    StatefulGitHubContentMock,
    install_csp_header_injector,
    load_base_site_content,
)


class TestTier2PublicAdminAndAssets(unittest.TestCase):
    """Tier 2 Boundary Cases — Area 12 (2 tests here + 2 in forms_routing + 1 in a11y_visual = 5)."""

    def test_01_public_admin_returns_404_without_admin_title_or_github_requests(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}, age_verified=True) as s:
            github_hits: list[str] = []
            s.page.on("request", lambda r: github_hits.append(r.url) if "api.github.com" in r.url else None)

            goto_route(s.page, rt.preview_url, "/admin")
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"tied up at the moment", re.I))).to_be_visible()
            title = s.page.title()
            self.assertIn("Page Not Found", title)
            self.assertNotIn(
                "Admin",
                title,
                f"Public production /admin leaked 'Admin' in document.title: {title!r}",
            )
            self.assertEqual(github_hits, [], f"Public /admin must make 0 GitHub API calls, saw: {github_hits}")
            s.assert_no_runtime_errors()

    def test_02_static_assets_serve_valid_mime_types_and_non_empty_payloads(self) -> None:
        rt = get_runtime()
        base = rt.preview_url
        expected_mimes = [
            ("/favicon.svg", "svg"),
            ("/bg.webp", "webp"),
            ("/og.png", "png"),
            ("/apple-touch-icon.png", "png"),
        ]
        for path, mime_sub in expected_mimes:
            with self.subTest(asset=path):
                with urllib.request.urlopen(f"{base}{path}", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    ctype = (resp.headers.get("Content-Type") or "").lower()
                    body = resp.read()
                    self.assertIn(mime_sub, ctype, f"Unexpected Content-Type for {path}: {ctype!r}")
                    self.assertGreater(len(body), 100)


class TestTier2AdminCMSEdgeCases(unittest.TestCase):
    """Tier 2 Boundary Cases — Area 13: In-App Admin CMS Edge Cases (10 tests)."""

    def test_01_admin_ticker_words_preserves_commas_and_spaces_while_typing(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_ticker_1",
        ) as s:
            gh = StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")
            expect(s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))).to_be_visible()

            expand_admin_section(s.page, re.compile(r"^Brand", re.I))
            ticker_input = s.page.locator("main").get_by_label(re.compile(r"Ticker words", re.I)).first
            expect(ticker_input).to_be_visible()
            ticker_input.click()
            s.page.keyboard.press("End")
            ticker_input.press_sequentially(", Glossy, Wet Look", delay=15)

            mid_val = ticker_input.input_value()
            self.assertIn(", Glossy, Wet Look", mid_val, f"Commas/spaces were swallowed while typing: {mid_val!r}")

            s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I)).click()
            expect(s.page.get_by_text(ADMIN_SAVED_RE).first).to_be_visible()
            self.assertEqual(len(gh.put_requests), 1)
            saved_words = gh.put_requests[0]["decoded_content"]["tickerWords"]
            self.assertIn("Glossy", saved_words)
            self.assertIn("Wet Look", saved_words)
            s.assert_no_runtime_errors()

    def test_02_admin_double_save_without_reload_advances_sha(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_double_2",
        ) as s:
            gh = StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")
            save_btn = s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))
            expect(save_btn).to_be_visible()

            expand_admin_section(s.page, re.compile(r"^Brand", re.I))
            loc_input = s.page.locator("main").get_by_label(re.compile(r"^Location$", re.I)).first
            expect(loc_input).to_be_visible()
            loc_input.fill("Studio Edit 1")
            save_btn.click()
            expect(s.page.get_by_text(ADMIN_SAVED_RE).first).to_be_visible()
            self.assertEqual(len(gh.put_requests), 1)
            self.assertEqual(gh.put_requests[0]["sha"], "sha-1")

            # Immediately edit a second time WITHOUT reloading; Save must NOT be locked out!
            continue_btn = s.page.get_by_role("button", name=re.compile(r"Continue editing", re.I))
            if continue_btn.count() > 0 and continue_btn.first.is_visible():
                continue_btn.first.click()
            expect(save_btn).to_be_visible()
            expect(save_btn).to_be_enabled()
            loc_input.fill("Studio Edit 2")
            save_btn.click()
            # Wait until 2nd PUT finishes
            for _ in range(40):
                if len(gh.put_requests) >= 2:
                    break
                wait_raf(s.page, 3)

            self.assertEqual(len(gh.put_requests), 2, "Second save without reload failed to fire PUT #2")
            self.assertEqual(gh.put_requests[1]["sha"], "sha-2")
            self.assertEqual(gh.put_requests[1]["decoded_content"]["brand"]["location"], "Studio Edit 2")
            s.assert_no_runtime_errors()

    def test_03_admin_raw_json_to_content_tab_preserves_unsaved_edits(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_tab_3",
        ) as s:
            gh = StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")
            expect(s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))).to_be_visible()

            click_admin_tab(s.page, re.compile(r"Raw JSON", re.I))
            textarea = s.page.locator("main textarea").first
            data = json.loads(textarea.input_value())
            data["brand"]["location"] = "Studio East"
            textarea.fill(json.dumps(data, ensure_ascii=False, indent=2))

            # Switch back to Content tab without saving first; edit must NOT be wiped!
            click_admin_tab(s.page, re.compile(r"^Content$", re.I))
            expand_admin_section(s.page, re.compile(r"^Brand", re.I))
            loc_input = s.page.locator("main").get_by_label(re.compile(r"^Location$", re.I)).first
            expect(loc_input).to_be_visible()
            expect(loc_input).to_have_value("Studio East")

            s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I)).click()
            expect(s.page.get_by_text(ADMIN_SAVED_RE).first).to_be_visible()
            self.assertEqual(len(gh.put_requests), 1)
            self.assertEqual(gh.put_requests[0]["decoded_content"]["brand"]["location"], "Studio East")
            s.assert_no_runtime_errors()

    def test_04_admin_malformed_and_schema_invalid_json_rejected_before_put(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_invalid_4",
        ) as s:
            gh = StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")
            save_btn = s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))
            expect(save_btn).to_be_visible()

            click_admin_tab(s.page, re.compile(r"Raw JSON", re.I))
            textarea = s.page.locator("main textarea").first
            alert = s.page.get_by_role("alert")
            expect(alert).to_have_count(0)

            # (a) Malformed JSON syntax — error must mount in role="alert" (never static UI text)
            textarea.fill("{ bad json")
            save_btn.click()
            expect(alert).to_be_visible()
            expect(alert).to_contain_text(re.compile(r"invalid json|parse", re.I))
            self.assertEqual(len(gh.put_requests), 0, "Malformed JSON must never trigger GitHub PUT")

            # (b) Syntactically valid JSON that fails SiteContent schema validation
            textarea.fill("{}")
            save_btn.click()
            expect(alert).to_be_visible()
            expect(alert).to_contain_text(re.compile(r"cannot save|missing|required|brand", re.I))
            self.assertEqual(len(gh.put_requests), 0, "Schema-invalid JSON '{}' must never trigger GitHub PUT")
            s.assert_no_runtime_errors()

    def test_05_admin_delete_earlier_faq_and_add_new_produces_unique_ids(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_faq_5",
        ) as s:
            gh = StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")
            expect(s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))).to_be_visible()

            expand_admin_section(s.page, re.compile(r"^FAQ", re.I))
            add_btn = s.page.get_by_role("button", name=re.compile(r"Add question", re.I))
            expect(add_btn).to_be_visible()
            add_btn.click()

            # Remove the first FAQ item, then add another new FAQ item (classic collision repro!)
            remove_btns = s.page.get_by_role("button", name=re.compile(r"^Remove$", re.I))
            expect(remove_btns.first).to_be_visible()
            remove_btns.first.click()
            add_btn.click()

            s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I)).click()
            expect(s.page.get_by_text(ADMIN_SAVED_RE).first).to_be_visible()
            self.assertEqual(len(gh.put_requests), 1)
            faq_items = gh.put_requests[0]["decoded_content"]["faqItems"]
            ids = [str(item.get("id", "")).strip() for item in faq_items]
            self.assertTrue(all(ids), f"Empty FAQ id found: {ids}")
            self.assertEqual(len(ids), len(set(ids)), f"Duplicate FAQ IDs generated after delete+add: {ids}")
            s.assert_no_runtime_errors()

    def test_06_admin_blank_service_includes_lines_filtered_before_put(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_includes_6",
        ) as s:
            gh = StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")
            expect(s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))).to_be_visible()

            expand_admin_section(s.page, re.compile(r"Services", re.I))
            includes_ta = s.page.locator("main").get_by_label(re.compile(r"Includes", re.I)).first
            expect(includes_ta).to_be_visible()
            includes_ta.fill("Number of edited photos\n\n   \nShoot length\nBonus gloss polish\n   \n")

            s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I)).click()
            expect(s.page.get_by_text(ADMIN_SAVED_RE).first).to_be_visible()
            self.assertEqual(len(gh.put_requests), 1)
            saved_inc = gh.put_requests[0]["decoded_content"]["services"][0]["includes"]
            self.assertIn("Bonus gloss polish", saved_inc)
            self.assertTrue(
                all(isinstance(line, str) and line.strip() != "" for line in saved_inc),
                f"Blank/whitespace lines leaked into saved service includes: {saved_inc!r}",
            )
            s.assert_no_runtime_errors()

    def test_07_admin_commissions_note_and_welcome_gift_editors_persist(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_editors_7",
        ) as s:
            gh = StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")
            expect(s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))).to_be_visible()

            # Edit commissions.note
            comm_btn = expand_admin_section(s.page, re.compile(r"Commissions", re.I))
            comm_card = comm_btn.locator("xpath=ancestor::div[1]")
            note_field = comm_card.locator("input, textarea").first
            expect(note_field).to_be_visible()
            note_field.fill("Slots reopen Dec 1 after studio wrap.")

            # Edit welcomeGift url, label, blurb
            gift_btn = expand_admin_section(s.page, re.compile(r"Welcome\s*gift", re.I))
            gift_card = gift_btn.locator("xpath=ancestor::div[1]")
            gift_inputs = gift_card.locator("input, textarea")
            self.assertGreaterEqual(gift_inputs.count(), 3, "Expected url, label, and blurb fields in Welcome gift section")

            # Locate by label or order cleanly
            url_field = gift_card.get_by_label(re.compile(r"url|link", re.I))
            label_field = gift_card.get_by_label(re.compile(r"label|title|heading", re.I))
            blurb_field = gift_card.get_by_label(re.compile(r"blurb|desc|copy|text", re.I))
            if url_field.count() > 0:
                url_field.first.fill("https://example.com/rubber-gift-2026")
            else:
                gift_inputs.nth(0).fill("https://example.com/rubber-gift-2026")
            if label_field.count() > 0:
                label_field.first.fill("Rubber Teaser Pack")
            else:
                gift_inputs.nth(1).fill("Rubber Teaser Pack")
            if blurb_field.count() > 0:
                blurb_field.first.fill("Exclusive mirror-shine latex preview.")
            else:
                gift_inputs.nth(2).fill("Exclusive mirror-shine latex preview.")

            s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I)).click()
            expect(s.page.get_by_text(ADMIN_SAVED_RE).first).to_be_visible()
            self.assertEqual(len(gh.put_requests), 1)
            decoded = gh.put_requests[0]["decoded_content"]
            self.assertEqual(decoded["commissions"].get("note"), "Slots reopen Dec 1 after studio wrap.")
            self.assertEqual(decoded["welcomeGift"].get("url"), "https://example.com/rubber-gift-2026")
            self.assertEqual(decoded["welcomeGift"].get("label"), "Rubber Teaser Pack")
            self.assertEqual(decoded["welcomeGift"].get("blurb"), "Exclusive mirror-shine latex preview.")
            s.assert_no_runtime_errors()

    def test_08_admin_github_api_error_handling_401_403_409_and_network(self) -> None:
        rt = get_runtime()
        get_error_cases: list[tuple[int | str, str]] = [
            (401, r"Token rejected|expired|401"),
            (403, r"lacks access|Contents|403"),
            ("network_error", r"reach GitHub|internet|network|connection"),
        ]
        for status, expected_re in get_error_cases:
            with self.subTest(get_status=status):
                with rt.new_context(
                    viewport={"width": 1280, "height": 900},
                    age_verified=True,
                    seed_admin_token="github_pat_err",
                ) as s:
                    gh = StatefulGitHubContentMock()
                    gh.force_get_status = status
                    gh.install(s.page)
                    goto_route(s.page, rt.dev_url, "/admin")
                    alert = s.page.get_by_role("alert")
                    expect(alert).to_be_visible()
                    expect(alert).to_contain_text(re.compile(expected_re, re.I))
                    self.assertEqual(s.page_errors, [])

        # 409 SHA conflict on PUT
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_409",
        ) as s:
            gh = StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")
            expect(s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))).to_be_visible()
            alert = s.page.get_by_role("alert")
            expect(alert).to_have_count(0)
            gh.force_put_status = 409
            s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I)).click()
            expect(alert).to_be_visible()
            expect(alert).to_contain_text(re.compile(r"changed elsewhere|conflict|409", re.I))
            self.assertEqual(s.page_errors, [])

    def test_09_admin_private_storage_throws_graceful_handling(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=False,
            private_storage_throws=True,
        ) as s:
            goto_route(s.page, rt.dev_url, "/admin")
            # Pass AgeGate in-memory, then verify Admin renders Connect GitHub without unhandled rejection.
            s.page.get_by_role("dialog").get_by_role("button", name=re.compile(r"I['’]m 18 or older", re.I)).click()
            expect(s.page.get_by_text(re.compile(r"Connect GitHub", re.I))).to_be_visible()
            self.assertEqual(s.page_errors, [], f"Unhandled rejection on /admin with throwing storage: {s.page_errors}")

    def test_10_admin_a11y_aria_mobile_16px_inputs_and_z30_save_bar_below_drawer(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 390, "height": 844},
            has_touch=True,
            is_mobile=True,
            age_verified=True,
            seed_admin_token="github_pat_a11y_10",
        ) as s:
            StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")
            save_btn = s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))
            expect(save_btn).to_be_visible()

            # Check aria-expanded toggles on collapsible sections
            brand_btn = s.page.locator("main").get_by_role("button", name=re.compile(r"^Brand", re.I)).first
            self.assertIn(brand_btn.get_attribute("aria-expanded"), ("true", "false"))
            before_exp = brand_btn.get_attribute("aria-expanded")
            brand_btn.click()
            after_exp = brand_btn.get_attribute("aria-expanded")
            self.assertNotEqual(before_exp, after_exp, "Admin collapsible section did not toggle aria-expanded")
            if after_exp != "true":
                brand_btn.click()

            # Check aria-pressed on commissions status buttons
            expand_admin_section(s.page, re.compile(r"Commissions", re.I))
            waitlist_btn = s.page.locator("main").get_by_role("button", name=re.compile(r"Waitlist", re.I)).first
            self.assertIn(waitlist_btn.get_attribute("aria-pressed"), ("true", "false"))
            waitlist_btn.click()
            expect(waitlist_btn).to_have_attribute("aria-pressed", "true")

            # Check mobile input font sizes >= 16px in Content tab AND Raw JSON tab
            violations_content = audit_mobile_input_font_sizes(s.page, min_px=16.0)
            self.assertEqual(violations_content, [], f"/admin Content inputs < 16px on mobile: {violations_content}")

            click_admin_tab(s.page, re.compile(r"Raw JSON", re.I))
            violations_json = audit_mobile_input_font_sizes(s.page, min_px=16.0)
            self.assertEqual(violations_json, [], f"/admin Raw JSON textarea < 16px on mobile: {violations_json}")

            # Verify fixed save bar sits at z-index <= 30 and #mobile-menu paints ABOVE it
            s.page.wait_for_function(
                """() => {
                    const buttons = Array.from(document.querySelectorAll('button'));
                    const btn = buttons.find((b) => /save\\s*&\\s*publish/i.test(b.textContent || ''));
                    if (!btn) return false;
                    const rect = btn.getBoundingClientRect();
                    return rect.width > 0 && rect.height > 0 && rect.top >= 0 && rect.bottom <= window.innerHeight + 1;
                }""",
                timeout=5000,
            )
            save_box = save_btn.bounding_box()
            self.assertIsNotNone(save_box)
            assert save_box is not None
            self.assertLessEqual(
                save_box["y"] + save_box["height"],
                845,
                f"Save button did not settle inside 844px viewport: {save_box}",
            )
            save_bar_z = save_btn.evaluate(
                """(btn) => {
                    let cur = btn;
                    while (cur && cur !== document.body) {
                        const cs = getComputedStyle(cur);
                        if (cs.position === "fixed") return parseInt(cs.zIndex || "0", 10);
                        cur = cur.parentElement;
                    }
                    return -1;
                }"""
            )
            self.assertGreater(save_bar_z, 0)
            self.assertLessEqual(save_bar_z, 30, f"Admin fixed save bar z-index should be <= 30, got {save_bar_z}")

            s.page.get_by_role("button", name=re.compile(r"Toggle menu", re.I)).click()
            expect(s.page.locator("#mobile-menu")).to_be_visible()
            wait_raf(s.page, 3)
            cx = save_box["x"] + save_box["width"] / 2.0
            cy = save_box["y"] + save_box["height"] / 2.0
            self.assertTrue(0 <= cy <= 844, f"Save button center y={cy} outside 844px viewport: {save_box}")
            hit_in_menu = s.page.evaluate(
                "({x, y}) => { const el = document.elementFromPoint(x, y); return Boolean(el && el.closest('#mobile-menu')); }",
                {"x": cx, "y": cy},
            )
            self.assertTrue(hit_in_menu, "#mobile-menu did not cover /admin fixed save bar")
            s.assert_no_runtime_errors()

    def test_11_admin_malformed_remote_json_recovers_in_raw_json_without_crash(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_broken_remote_11",
        ) as s:
            gh = StatefulGitHubContentMock(initial_content={"brand": {"name": "Broken"}}).install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")

            # Must NOT crash into ErrorBoundary ("Something snapped"); Admin header & Sign out remain usable.
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Site Admin", re.I))).to_be_visible()
            expect(s.page.get_by_text(re.compile(r"Something snapped", re.I))).to_have_count(0)
            expect(s.page.get_by_role("button", name=re.compile(r"Sign out", re.I))).to_be_visible()

            alert = s.page.get_by_role("alert")
            expect(alert).to_be_visible()
            expect(alert).to_contain_text(re.compile(r"validation|raw json|missing", re.I))

            raw_tab = s.page.locator("main").get_by_role("tab", name=re.compile(r"Raw JSON", re.I))
            content_tab = s.page.locator("main").get_by_role("tab", name=re.compile(r"^Content$", re.I))
            expect(raw_tab).to_have_attribute("aria-selected", "true")

            textarea = s.page.locator("main textarea").first
            expect(textarea).to_be_visible()
            self.assertIn("Broken", textarea.input_value())

            # Switching to Content tab while JSON is still invalid must stay blocked (no crash).
            content_tab.click()
            expect(raw_tab).to_have_attribute("aria-selected", "true")
            expect(alert).to_be_visible()

            # Repair JSON directly in Raw JSON tab and save.
            repaired = load_base_site_content()
            repaired["brand"]["location"] = "Studio East Repaired"
            textarea.fill(json.dumps(repaired, ensure_ascii=False, indent=2))
            s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I)).click()
            expect(s.page.get_by_text(ADMIN_SAVED_RE).first).to_be_visible()
            self.assertEqual(len(gh.put_requests), 1)
            self.assertEqual(gh.put_requests[0]["decoded_content"]["brand"]["location"], "Studio East Repaired")

            # Editor recovers fully and Content tab is now accessible.
            content_tab.click()
            expect(content_tab).to_have_attribute("aria-selected", "true")
            expand_admin_section(s.page, re.compile(r"^Brand", re.I))
            loc_input = s.page.locator("main").get_by_label(re.compile(r"^Location$", re.I)).first
            expect(loc_input).to_have_value("Studio East Repaired")
            s.assert_no_runtime_errors()

    def test_12_admin_inflight_save_disables_tabs_and_inputs_preventing_clobber(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_inflight_12",
        ) as s:
            gh = StatefulGitHubContentMock().install(s.page)
            held_puts: list[Route] = []
            hold_armed = True

            def _hold_put(route: Route) -> None:
                nonlocal hold_armed
                if hold_armed and route.request.method.upper() == "PUT":
                    hold_armed = False
                    held_puts.append(route)
                    return
                route.fallback()

            s.page.route(GITHUB_CONTENT_API_PATTERN, _hold_put)
            goto_route(s.page, rt.dev_url, "/admin")
            save_btn = s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))
            expect(save_btn).to_be_visible()

            expand_admin_section(s.page, re.compile(r"^Brand", re.I))
            loc_input = s.page.locator("main").get_by_label(re.compile(r"^Location$", re.I)).first
            loc_input.fill("Edit A (in-flight)")

            content_tab = s.page.locator("main").get_by_role("tab", name=re.compile(r"^Content$", re.I))
            raw_tab = s.page.locator("main").get_by_role("tab", name=re.compile(r"Raw JSON", re.I))
            reload_btn = s.page.get_by_role("button", name=re.compile(r"^Reload$", re.I))
            signout_btn = s.page.get_by_role("button", name=re.compile(r"Sign out", re.I))
            expect(signout_btn).to_be_enabled()

            try:
                save_btn.click()
                for _ in range(60):
                    if held_puts:
                        break
                    wait_raf(s.page, 1)
                self.assertEqual(len(held_puts), 1, "Expected GitHub PUT to be held in-flight")

                # While PUT is in-flight, tabs, inputs, Reload, Sign out, and Save MUST be disabled.
                expect(content_tab).to_be_disabled()
                expect(raw_tab).to_be_disabled()
                expect(loc_input).to_be_disabled()
                expect(reload_btn).to_be_disabled()
                expect(signout_btn).to_be_disabled()
                expect(s.page.get_by_role("button", name=re.compile(r"Saving", re.I))).to_be_disabled()
            finally:
                while held_puts:
                    held_puts.pop(0).fallback()
                s.page.unroute(GITHUB_CONTENT_API_PATTERN, _hold_put)

            expect(s.page.get_by_text(ADMIN_SAVED_RE).first).to_be_visible()
            self.assertEqual(len(gh.put_requests), 1)
            self.assertEqual(gh.put_requests[0]["decoded_content"]["brand"]["location"], "Edit A (in-flight)")

            # Controls (including Sign out) re-enable cleanly after completion.
            expect(content_tab).to_be_enabled()
            expect(raw_tab).to_be_enabled()
            expect(loc_input).to_be_enabled()
            expect(signout_btn).to_be_enabled()
            s.assert_no_runtime_errors()

            # Error path (409 conflict): Sign out disables during in-flight PUT and re-enables on error.
            hold_armed = True
            gh.force_put_status = 409
            s.page.route(GITHUB_CONTENT_API_PATTERN, _hold_put)
            loc_input.fill("Edit B (409 conflict)")
            expect(reload_btn).to_be_enabled()
            expect(save_btn).to_be_enabled()
            try:
                save_btn.click()
                for _ in range(60):
                    if held_puts:
                        break
                    wait_raf(s.page, 1)
                self.assertEqual(len(held_puts), 1, "Expected 2nd GitHub PUT to be held in-flight")
                expect(signout_btn).to_be_disabled()
                expect(content_tab).to_be_disabled()
                expect(raw_tab).to_be_disabled()
                expect(reload_btn).to_be_disabled()
            finally:
                while held_puts:
                    held_puts.pop(0).fallback()
                s.page.unroute(GITHUB_CONTENT_API_PATTERN, _hold_put)

            alert = s.page.get_by_role("alert")
            expect(alert).to_be_visible()
            expect(alert).to_contain_text(re.compile(r"changed elsewhere|conflict|409", re.I))
            expect(signout_btn).to_be_enabled()
            expect(content_tab).to_be_enabled()
            expect(raw_tab).to_be_enabled()
            expect(loc_input).to_be_enabled()
            expect(reload_btn).to_be_enabled()
            self.assertEqual(s.page_errors, [])

    def test_13_admin_blocks_live_hash_social_link_and_non_ascii_pat(self) -> None:
        rt = get_runtime()
        # (a) Toggling a dormant '#' social link to Live must be blocked before PUT.
        with rt.new_context(
            viewport={"width": 1280, "height": 900},
            age_verified=True,
            seed_admin_token="github_pat_social_13",
        ) as s:
            gh = StatefulGitHubContentMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/admin")
            save_btn = s.page.get_by_role("button", name=re.compile(r"Save\s*&\s*publish", re.I))
            expect(save_btn).to_be_visible()

            expand_admin_section(s.page, re.compile(r"Social links", re.I))
            ig_card = s.page.locator("main div").filter(has_text=re.compile(r"Instagram", re.I)).filter(
                has=s.page.get_by_role("button", name=re.compile(r"Coming soon", re.I))
            ).last
            ig_toggle = ig_card.get_by_role("button", name=re.compile(r"Coming soon", re.I)).first
            ig_toggle.click()
            expect(ig_card.get_by_role("button", name=re.compile(r"^Live$", re.I)).first).to_be_visible()

            save_btn.click()
            alert = s.page.get_by_role("alert")
            expect(alert).to_be_visible()
            expect(alert).to_contain_text(re.compile(r"http\(s\)|live is enabled", re.I))
            self.assertEqual(len(gh.put_requests), 0, "Live '#' social link must not trigger GitHub PUT")
            s.assert_no_runtime_errors()

        # (b) Non-ASCII PAT ("github_pat_abc…") rejected cleanly on Chromium & WebKit without poisoning storage.
        for engine in ("chromium", "webkit"):
            with self.subTest(engine=engine):
                with rt.new_context(
                    viewport={"width": 1280, "height": 900},
                    engine=engine,
                    age_verified=True,
                ) as s:
                    gh = StatefulGitHubContentMock().install(s.page)
                    goto_route(s.page, rt.dev_url, "/admin")
                    pat_input = s.page.get_by_label(re.compile(r"GitHub personal access token", re.I))
                    expect(pat_input).to_be_visible()
                    pat_input.fill("github_pat_abc…")
                    s.page.get_by_role("button", name=re.compile(r"Save token", re.I)).click()

                    alert = s.page.get_by_role("alert")
                    expect(alert).to_be_visible()
                    alert_text = alert.inner_text()
                    self.assertRegex(alert_text, re.compile(r"ASCII|token format", re.I))
                    self.assertNotEqual(alert_text.strip(), "Type error")
                    stored = s.page.evaluate("() => window.localStorage.getItem('CapacitorStorage.rs-gh-pat')")
                    self.assertIsNone(stored, f"Invalid non-ASCII PAT was persisted in storage: {stored!r}")
                    self.assertEqual(len(gh.get_requests), 0)
                    s.assert_no_runtime_errors()


class TestTier2SecurityConfigBoundary(unittest.TestCase):
    """Tier 2 Boundary Cases — Area 14: Security Headers & Config Boundary Checks (6 tests)."""

    def test_01_netlify_toml_csp_forbids_wildcard_default_and_restricts_objects_and_base(self) -> None:
        headers = get_netlify_global_headers(REPO_ROOT)
        csp = headers.get("Content-Security-Policy", "")
        self.assertTrue(csp, "Missing Content-Security-Policy in netlify.toml")
        directives = parse_csp_directives(csp)
        self.assertNotIn("*", directives.get("default-src", []), "CSP default-src must not allow '*'")
        self.assertIn("'self'", directives.get("default-src", []))
        self.assertIn("'none'", directives.get("object-src", []), "CSP should set object-src 'none'")
        self.assertIn("'self'", directives.get("base-uri", []), "CSP should restrict base-uri 'self'")
        self.assertIn("frame-ancestors", directives, "CSP must declare frame-ancestors 'none'")
        self.assertIn("'none'", directives["frame-ancestors"])

    def test_02_netlify_toml_csp_allows_required_integrations_and_fonts(self) -> None:
        headers = get_netlify_global_headers(REPO_ROOT)
        csp = headers.get("Content-Security-Policy", "")
        directives = parse_csp_directives(csp)
        joined = {k: " ".join(v).lower() for k, v in directives.items()}
        self.assertIn("fonts.googleapis.com", joined.get("style-src", ""))
        self.assertIn("fonts.gstatic.com", joined.get("font-src", ""))
        self.assertIn("data:", joined.get("img-src", ""))
        connect = joined.get("connect-src", "")
        self.assertIn("formspree.io", connect)
        self.assertIn("api.github.com", connect)
        self.assertIn("calendar.google.com", joined.get("frame-src", ""))

        script_tokens = [tok.lower() for tok in directives.get("script-src", [])]
        connect_tokens = [tok.lower() for tok in directives.get("connect-src", [])]
        self.assertIn("https://www.googletagmanager.com", script_tokens)
        self.assertIn("https://plausible.io", script_tokens)
        self.assertNotIn("'unsafe-inline'", script_tokens, "CSP script-src must not allow 'unsafe-inline'")
        self.assertIn("https://plausible.io", connect_tokens)

    def test_03_netlify_toml_csp_zero_violations_on_gallery_checkout_custom_order_and_legal(self) -> None:
        headers = get_netlify_global_headers(REPO_ROOT)
        csp = headers.get("Content-Security-Policy", "")
        self.assertTrue(csp, "Missing Content-Security-Policy in netlify.toml")
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}, collect_csp_violations=True) as s:
            install_csp_header_injector(s.page, csp)
            for path in ("/gallery", "/checkout/photography", "/custom-order", "/privacy"):
                goto_route(s.page, rt.preview_url, path)
                wait_raf(s.page, 4)
                violations = s.csp_violations()
                self.assertEqual(violations, [], f"CSP violations on {path}: {violations}")
            s.assert_no_runtime_errors()

    def test_04_robots_txt_blocks_sensitive_paths_without_blocking_public_routes(self) -> None:
        robots = (REPO_ROOT / "client" / "public" / "robots.txt").read_text(encoding="utf-8")
        lines = [ln.strip() for ln in robots.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        self.assertIn("User-agent: *", lines)
        self.assertIn("Allow: /", lines)
        self.assertIn("Disallow: /admin", lines)
        self.assertIn("Disallow: /checkout/", lines)
        self.assertNotIn("Disallow: /", lines)
        self.assertNotIn("Disallow: /services", lines)

    def test_05_sitemap_xml_https_only_unique_urls_and_excludes_private_or_legal(self) -> None:
        raw = (REPO_ROOT / "client" / "public" / "sitemap.xml").read_text(encoding="utf-8")
        root = ET.fromstring(raw)
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [el.text.strip() for el in root.findall("sm:url/sm:loc", ns) if el.text]
        self.assertEqual(len(locs), len(set(locs)), f"Duplicate URLs in sitemap.xml: {locs}")
        self.assertGreaterEqual(len(locs), 7)
        for url in locs:
            self.assertTrue(url.startswith("https://rubbersuccubus.com/"), f"Unexpected sitemap host/scheme: {url}")
            for excluded in ("/admin", "/checkout", "/privacy", "/terms", "/2257"):
                self.assertNotIn(excluded, url)
        for lm_el in root.findall("sm:url/sm:lastmod", ns):
            self.assertIsNotNone(lm_el.text)
            assert lm_el.text is not None
            parsed = date.fromisoformat(lm_el.text.strip())
            self.assertGreaterEqual(parsed, date(2026, 1, 1))

    def test_06_netlify_toml_node_version_cache_control_and_security_headers_intact(self) -> None:
        cfg = parse_netlify_toml(REPO_ROOT)
        global_headers = get_netlify_global_headers(REPO_ROOT)

        # Toolchain parity: [build.environment] NODE_VERSION = "22"
        build_env = cfg.get("build", {}).get("environment", {})
        self.assertEqual(
            build_env.get("NODE_VERSION"),
            "22",
            f"Expected [build.environment] NODE_VERSION == '22', got {build_env!r}",
        )

        # Collect all [[headers]] rules setting Cache-Control (case-insensitive key check)
        cache_by_path: dict[str, list[str]] = {}
        for block in cfg.get("headers", []):
            path_key = str(block.get("for", ""))
            values = block.get("values", {}) or {}
            for hdr_name, hdr_val in values.items():
                if hdr_name.lower() == "cache-control":
                    cache_by_path.setdefault(path_key, []).append(str(hdr_val))

        expected_cache_rules: dict[str, set[str]] = {
            "/index.html": {"public", "max-age=0", "must-revalidate"},
            "/assets/*": {"public", "max-age=31536000", "immutable"},
            "/bg.webp": {"public", "max-age=86400", "stale-while-revalidate=604800"},
            "/og.png": {"public", "max-age=86400", "stale-while-revalidate=604800"},
            "/favicon.svg": {"public", "max-age=86400", "stale-while-revalidate=604800"},
            "/apple-touch-icon.png": {"public", "max-age=86400", "stale-while-revalidate=604800"},
            "/robots.txt": {"public", "max-age=3600"},
            "/sitemap.xml": {"public", "max-age=3600"},
        }
        for path_key, expected_tokens in expected_cache_rules.items():
            with self.subTest(cache_path=path_key):
                vals = cache_by_path.get(path_key, [])
                self.assertEqual(
                    len(vals),
                    1,
                    f"Expected exactly 1 Cache-Control rule for {path_key!r}, saw {vals!r}",
                )
                actual_tokens = {tok.strip().lower() for tok in vals[0].split(",") if tok.strip()}
                self.assertEqual(
                    actual_tokens,
                    expected_tokens,
                    f"Unexpected Cache-Control directives for {path_key!r}: {vals[0]!r}",
                )

        # Regression guard: /gallery/* must NOT carry a Cache-Control rule because
        # Netlify's trailing splat matches the /gallery SPA HTML route (and SPA-rewritten
        # /gallery/* paths). Simulate Netlify's @netlify/headers-parser forRegExp rules
        # across every SPA HTML route so no rule ever caches HTML with non-zero max-age.
        self.assertNotIn(
            "/gallery/*",
            cache_by_path,
            "netlify.toml must not define Cache-Control for '/gallery/*' (collides with /gallery SPA route)",
        )

        def _netlify_for_regex(for_path: str) -> re.Pattern[str]:
            parts = [p.rstrip() for p in for_path.split("/") if p.rstrip()]
            converted: list[str] = []
            for part in parts:
                if part.startswith(":"):
                    converted.append("([^/]+)")
                elif part == "*":
                    converted.append("?(.*)")
                elif "*" in part:
                    converted.append("(.*)".join(re.escape(seg) for seg in part.split("*")))
                else:
                    converted.append(re.escape(part))
            pattern = "/".join(converted)
            return re.compile(rf"^/{pattern}/?$", re.IGNORECASE)

        spa_html_paths = (
            "/",
            "/index.html",
            "/services",
            "/services/",
            "/gallery",
            "/gallery/",
            "/gallery/nonexistent",
            "/gallery/sample.webp",
            "/faq",
            "/connect",
            "/checkout/photography",
            "/custom-order",
            "/events",
            "/admin",
            "/privacy",
            "/terms",
            "/2257",
            "/404",
        )
        revalidating_tokens = {"public", "max-age=0", "must-revalidate"}
        for spa_path in spa_html_paths:
            for block in cfg.get("headers", []):
                for_pat = str(block.get("for", ""))
                if not _netlify_for_regex(for_pat).match(spa_path):
                    continue
                for hdr_name, hdr_val in (block.get("values", {}) or {}).items():
                    if hdr_name.lower() == "cache-control":
                        actual_tokens = {t.strip().lower() for t in str(hdr_val).split(",") if t.strip()}
                        self.assertEqual(
                            actual_tokens,
                            revalidating_tokens,
                            f"Header rule {for_pat!r} caches SPA HTML route {spa_path!r} with {hdr_val!r}",
                        )

        # Global /* security headers must remain intact and NOT declare Cache-Control
        self.assertNotIn(
            "cache-control",
            {k.lower() for k in global_headers},
            "Global '/*' [[headers]] block must not set Cache-Control (use per-path rules)",
        )
        self.assertEqual(global_headers.get("X-Content-Type-Options", "").strip().lower(), "nosniff")
        self.assertEqual(global_headers.get("X-Frame-Options", "").strip().upper(), "DENY")
        self.assertEqual(global_headers.get("Referrer-Policy", "").strip().lower(), "no-referrer")
        perm = global_headers.get("Permissions-Policy", "").lower()
        self.assertIn("camera=()", perm)
        self.assertIn("microphone=()", perm)
        self.assertIn("geolocation=()", perm)

        csp = global_headers.get("Content-Security-Policy", "")
        directives = parse_csp_directives(csp)
        self.assertIn("https://plausible.io", [t.lower() for t in directives.get("script-src", [])])
        self.assertIn("https://plausible.io", [t.lower() for t in directives.get("connect-src", [])])


if __name__ == "__main__":
    unittest.main()
