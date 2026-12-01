"""Tier 4 — Real-World Adult Gay-Rubber Creator Scenarios & Multi-Breakpoint Visual Checks.

Exercises complete end-to-end visitor & creator conversion journeys across ALL 5 required
engine/viewport combinations plus populated visual states:
1. 360x800 Chromium (compact mobile)
2. 390x844 Chromium (iPhone mobile)
3. 390x844 WebKit (iOS Safari engine)
4. 768x1024 Chromium (tablet, including responsive Home Explore grid assertion)
5. 1440x900 Chromium (desktop full conversion journey)
6. 390x844 & 1440x900 Chromium populated visual audit (Gallery, AnnouncementBanner, Events, Vault, WelcomeGift)

Every journey enforces:
- Zero console errors and zero uncaught page errors
- Zero broken images and zero horizontal overflow
- Loaded webfonts (`document.fonts.ready`) and Obsidian Silk palette/typography invariants
- Valid semantic landmarks (`<main>`, single `<h1>`, zero skipped/nested headings)
- Clean viewport + full-page PNG screenshots written to `E2E_SCREENSHOT_DIR` (or isolated
  temp dir, NEVER inside `.agents/teamwork/` or tracked repo directories) and verified via Pillow.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from playwright.sync_api import expect

from tests.e2e.audits import (
    audit_headings_and_landmarks,
    audit_layout_and_assets,
    audit_obsidian_silk_identity,
    verify_screenshot_file,
)
from tests.e2e.harness import BrowserSession, get_runtime
from tests.e2e.helpers import (
    find_boundaries_field,
    find_copy_button,
    find_gear_chip_buttons,
    find_service_cta,
    goto_route,
    pass_age_gate,
    scroll_to_reveal_all,
    wait_for_animations_settled,
    wait_for_route_ready,
    wait_raf,
)
from tests.e2e.mocks import install_site_content_override


class TestTier4JourneysAndVisualChecks(unittest.TestCase):
    """Multi-breakpoint real-world adult gay-rubber creator journeys + visual screenshot checks."""

    def _audit_and_capture(
        self,
        session: BrowserSession,
        shot_name: str,
        *,
        require_nav: bool = True,
        require_footer: bool = True,
        full_page: bool = False,
        reveal_all: bool = True,
    ) -> Path:
        """Run full page invariants and save + Pillow-verify screenshot."""
        wait_for_route_ready(session.page)
        if reveal_all:
            scroll_to_reveal_all(session.page)
        else:
            wait_for_animations_settled(session.page)
        wait_raf(session.page, 3)

        layout = audit_layout_and_assets(session.page)
        self.assertTrue(
            layout["ok"],
            f"[{shot_name}] Layout/image invariant failed ({session.engine} {session.viewport}): {layout}",
        )

        landmarks = audit_headings_and_landmarks(
            session.page,
            require_nav=require_nav,
            require_footer=require_footer,
        )
        self.assertTrue(
            landmarks["ok"],
            f"[{shot_name}] Landmark/heading invariant failed ({session.engine} {session.viewport}): {landmarks}",
        )

        identity = audit_obsidian_silk_identity(session.page, require_loaded_fonts=True)
        self.assertTrue(
            identity["ok"],
            f"[{shot_name}] Obsidian Silk visual/typography invariant failed ({session.engine}): {identity['violations']}",
        )

        shot_dir = get_runtime().get_screenshot_dir()
        out_path = shot_dir / f"{shot_name}.png"
        session.page.screenshot(path=str(out_path), full_page=full_page)
        verify_screenshot_file(out_path, expected_width=session.viewport["width"])
        return out_path

    def test_01_compact_mobile_360x800_chromium_creator_journey(self) -> None:
        rt = get_runtime()
        vp = {"width": 360, "height": 800}
        with rt.new_context(viewport=vp, engine="chromium", has_touch=True, is_mobile=True, age_verified=False) as s:
            # 1. AgeGate -> Home
            goto_route(s.page, rt.preview_url, "/")
            expect(s.page.get_by_role("dialog")).to_be_visible()
            wait_for_animations_settled(s.page)
            shot_dir = rt.get_screenshot_dir()
            gate_shot = shot_dir / "t4_360x800_chromium_age_gate.png"
            s.page.screenshot(path=str(gate_shot), full_page=False)
            verify_screenshot_file(gate_shot, expected_width=360)
            pass_age_gate(s.page)

            self._audit_and_capture(s, "t4_360x800_chromium_home_viewport", full_page=False)
            self._audit_and_capture(s, "t4_360x800_chromium_home_full", full_page=True, reveal_all=False)

            # 2. Scroll to reveal StickyBookCTA -> click to Services
            s.page.evaluate("() => window.scrollTo({ top: 780, behavior: 'instant' })")
            sticky_btn = s.page.locator("div.fixed").get_by_role("link", name=re.compile(r"See services", re.I))
            expect(sticky_btn).to_be_visible()
            sticky_btn.click()
            expect(s.page).to_have_url(re.compile(r"/services/?$"))
            wait_for_route_ready(s.page)
            self._audit_and_capture(s, "t4_360x800_chromium_services")

            # 3. Services -> Custom Order 3-step gay-rubber gear + boundaries brief
            find_service_cta(s.page, re.compile(r"custom order|Tell me your idea", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/custom-order/?$"))
            wait_for_route_ready(s.page)
            s.page.get_by_role("button", name=re.compile(r"Photo Set", re.I)).first.click()
            s.page.get_by_role("button", name=re.compile(r"^Shiny$", re.I)).click()
            gear = find_gear_chip_buttons(s.page)
            self.assertGreaterEqual(len(gear), 1, "Expected gay-rubber gear chips on mobile CustomOrder")
            chosen_gear = gear[0]["label"]
            s.page.locator("main button[aria-pressed]").filter(has_text=re.compile(re.escape(chosen_gear), re.I)).first.click()
            self._audit_and_capture(s, "t4_360x800_chromium_custom_step1", reveal_all=False)

            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()
            expect(s.page.locator("#order-brief")).to_be_visible()
            s.page.locator("#order-brief").fill("High-gloss black rubber portrait series with red rim light.")
            find_boundaries_field(s.page).fill("Masked portrait only; no face reveal.")
            s.page.locator("#order-budget").select_option("$250–$500")
            s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()

            expect(s.page.locator("#order-name")).to_be_visible()
            expect(s.page.locator("main").get_by_text(re.compile(re.escape(chosen_gear), re.I)).first).to_be_visible()
            s.page.locator("#order-name").fill("Devon Latex")
            s.page.locator("#order-email").fill("  devon.latex@example.com  ")
            s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()
            copy_btn = find_copy_button(s.page)
            expect(copy_btn).to_be_visible()
            copy_btn.click()
            self.assertIn(chosen_gear.lower(), s.clipboard_writes()[-1].lower())

            # 4. Connect Hub
            goto_route(s.page, rt.preview_url, "/connect")
            self._audit_and_capture(s, "t4_360x800_chromium_connect")
            s.assert_no_runtime_errors()

    def test_02_iphone_390x844_chromium_visitor_booking_journey(self) -> None:
        rt = get_runtime()
        vp = {"width": 390, "height": 844}
        with rt.new_context(viewport=vp, engine="chromium", has_touch=True, is_mobile=True, age_verified=False) as s:
            goto_route(s.page, rt.preview_url, "/")
            pass_age_gate(s.page)
            self._audit_and_capture(s, "t4_390x844_chromium_home")

            # Open Mobile Drawer and navigate to Services
            s.page.get_by_role("button", name=re.compile(r"Toggle menu", re.I)).click()
            drawer = s.page.locator("#mobile-menu")
            expect(drawer).to_be_visible()
            wait_for_animations_settled(s.page)
            drawer_shot = rt.get_screenshot_dir() / "t4_390x844_chromium_drawer.png"
            s.page.screenshot(path=str(drawer_shot), full_page=False)
            verify_screenshot_file(drawer_shot, expected_width=390)

            drawer.get_by_role("link", name=re.compile(r"^Services$", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/services/?$"))
            wait_for_route_ready(s.page)
            self._audit_and_capture(s, "t4_390x844_chromium_services")

            # Photography 2-step Checkout
            find_service_cta(s.page, re.compile(r"Photography", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/checkout/photography/?$"))
            wait_for_route_ready(s.page)
            self._audit_and_capture(s, "t4_390x844_chromium_checkout_step1", reveal_all=False)
            s.page.locator("#checkout-name").fill("Marco Gloss")
            s.page.locator("#checkout-email").fill("marco@example.com")
            s.page.locator("#checkout-details").fill("Full rubber hood and heavy suit portrait session.")
            s.page.get_by_role("button", name=re.compile(r"Review inquiry", re.I)).click()
            expect(s.page.get_by_text("Marco Gloss")).to_be_visible()
            self._audit_and_capture(s, "t4_390x844_chromium_checkout_step2", reveal_all=False)

            # Gallery, FAQ, and Legal (/2257)
            for path, name in [
                ("/gallery", "t4_390x844_chromium_gallery"),
                ("/faq", "t4_390x844_chromium_faq"),
                ("/2257", "t4_390x844_chromium_legal_2257"),
            ]:
                goto_route(s.page, rt.preview_url, path)
                self._audit_and_capture(s, name)

            s.assert_no_runtime_errors()

    def test_03_ios_safari_390x844_webkit_creator_journey(self) -> None:
        rt = get_runtime()
        vp = {"width": 390, "height": 844}
        with rt.new_context(viewport=vp, engine="webkit", has_touch=True, is_mobile=True, age_verified=False) as s:
            # Verify WebKit AgeGate + Home
            goto_route(s.page, rt.preview_url, "/")
            pass_age_gate(s.page)
            self._audit_and_capture(s, "t4_390x844_webkit_home")

            # Verify WebKit Services -> Connect -> CustomOrder -> FAQ -> Legal
            for path, name in [
                ("/services", "t4_390x844_webkit_services"),
                ("/connect", "t4_390x844_webkit_connect"),
                ("/custom-order", "t4_390x844_webkit_custom_order"),
                ("/faq", "t4_390x844_webkit_faq"),
                ("/privacy", "t4_390x844_webkit_privacy"),
            ]:
                goto_route(s.page, rt.preview_url, path)
                self._audit_and_capture(s, name)

            # Exercise CustomOrder gear/boundaries + clipboard spy on WebKit (no clipboard-write permission!)
            goto_route(s.page, rt.preview_url, "/custom-order")
            s.page.get_by_role("button", name=re.compile(r"Video", re.I)).first.click()
            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()
            s.page.locator("#order-brief").fill("iOS Safari WebKit test brief for glossy latex video.")
            find_boundaries_field(s.page).fill("Masked solo rubber only.")
            s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()
            s.page.locator("#order-name").fill("Safari Visitor")
            s.page.locator("#order-email").fill("safari@example.com")
            s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()
            copy_btn = find_copy_button(s.page)
            expect(copy_btn).to_be_visible()
            copy_btn.click()
            self.assertTrue(len(s.clipboard_writes()) >= 1, "Clipboard spy failed to capture write on WebKit")
            s.assert_no_runtime_errors()

    def test_04_tablet_768x1024_chromium_responsive_explore_and_routes(self) -> None:
        rt = get_runtime()
        vp = {"width": 768, "height": 1024}
        with rt.new_context(viewport=vp, engine="chromium", has_touch=True, is_mobile=False, age_verified=False) as s:
            goto_route(s.page, rt.preview_url, "/")
            pass_age_gate(s.page)
            self._audit_and_capture(s, "t4_768x1024_chromium_home_full", full_page=True)

            # Assert Home Explore 5-card grid is NOT cramped into 5 narrow columns at 768px!
            # Locate interactive cards (a, button) inside the Explore <section> (excluding <footer>)
            # so both <button><span> and <Link><h3> valid HTML5 structures pass cleanly.
            explore_geom = s.page.evaluate(
                """() => {
                    const h2 = Array.from(document.querySelectorAll("section h2"))
                        .find((el) => !el.closest("footer") && (el.textContent || "").trim().toLowerCase() === "explore");
                    if (!h2) return null;
                    const sec = h2.closest("section");
                    const cards = Array.from(sec.querySelectorAll("a, button")).map((card) => {
                        const r = card.getBoundingClientRect();
                        const lines = (card.innerText || card.textContent || "").split("\\n").map((s) => s.trim()).filter(Boolean);
                        return { title: lines[0] || "", x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width) };
                    });
                    return cards;
                }"""
            )
            self.assertIsNotNone(explore_geom)
            assert explore_geom is not None
            self.assertEqual(len(explore_geom), 5, f"Expected 5 Explore cards, saw: {explore_geom}")
            # Group cards by row (y within 20px) and verify max cards per row <= 3 (2-col tablet layout)
            rows: list[list[dict]] = []
            for c in explore_geom:
                placed = False
                for row in rows:
                    if abs(row[0]["y"] - c["y"]) <= 20:
                        row.append(c)
                        placed = True
                        break
                if not placed:
                    rows.append([c])
            max_per_row = max(len(r) for r in rows)
            self.assertLessEqual(
                max_per_row,
                3,
                f"Home Explore grid cramped {max_per_row} cards into a single row at 768px tablet: {explore_geom}",
            )
            min_card_w = min(c["w"] for c in explore_geom)
            self.assertGreaterEqual(
                min_card_w,
                200,
                f"Home Explore card too narrow ({min_card_w}px) at 768px tablet: {explore_geom}",
            )

            for path, name in [
                ("/services", "t4_768x1024_chromium_services"),
                ("/gallery", "t4_768x1024_chromium_gallery"),
                ("/connect", "t4_768x1024_chromium_connect"),
                ("/faq", "t4_768x1024_chromium_faq"),
                ("/events", "t4_768x1024_chromium_events"),
            ]:
                goto_route(s.page, rt.preview_url, path)
                self._audit_and_capture(s, name)

            s.assert_no_runtime_errors()

    def test_05_desktop_1440x900_chromium_full_site_creator_conversion(self) -> None:
        rt = get_runtime()
        vp = {"width": 1440, "height": 900}
        with rt.new_context(viewport=vp, engine="chromium", age_verified=False) as s:
            goto_route(s.page, rt.preview_url, "/")
            pass_age_gate(s.page)
            self._audit_and_capture(s, "t4_1440x900_chromium_home_viewport", full_page=False)
            self._audit_and_capture(s, "t4_1440x900_chromium_home_full", full_page=True, reveal_all=False)

            desktop_routes = [
                ("/services", "t4_1440x900_chromium_services", True, True),
                ("/checkout/photography", "t4_1440x900_chromium_checkout", True, True),
                ("/custom-order", "t4_1440x900_chromium_custom_order", True, True),
                ("/gallery", "t4_1440x900_chromium_gallery", True, True),
                ("/faq", "t4_1440x900_chromium_faq", True, True),
                ("/events", "t4_1440x900_chromium_events", True, True),
                ("/connect", "t4_1440x900_chromium_connect", True, True),
                ("/privacy", "t4_1440x900_chromium_privacy", True, True),
                ("/terms", "t4_1440x900_chromium_terms", True, True),
                ("/2257", "t4_1440x900_chromium_2257", True, True),
                ("/404", "t4_1440x900_chromium_404", False, False),
            ]
            for path, shot_name, req_nav, req_footer in desktop_routes:
                with self.subTest(route=path):
                    goto_route(s.page, rt.preview_url, path)
                    self._audit_and_capture(
                        s,
                        shot_name,
                        require_nav=req_nav,
                        require_footer=req_footer,
                        full_page=(path in ("/services", "/connect")),
                    )

            s.assert_no_runtime_errors()

    def test_06_populated_visual_states_audit_desktop_and_mobile(self) -> None:
        rt = get_runtime()
        populated_overrides = {
            "announcement": {
                "message": "Winter SF rubber shoots open — limited waitlist slots",
                "linkText": "Book now",
                "linkHref": "/services",
            },
            "commissions": {
                "status": "waitlist",
                "note": "Next open dates start December 10 in San Francisco.",
            },
            "galleryItems": [
                {"id": 1, "type": "photo", "aspect": "aspect-[3/4]", "src": "/bg.webp", "alt": "Black latex suit"},
                {"id": 2, "type": "photo", "aspect": "aspect-square", "src": "/og.png", "alt": "Garnet studio shine"},
                {
                    "id": 3,
                    "type": "video",
                    "aspect": "aspect-[4/3]",
                    "src": "/bg.webp",
                    "alt": "Gloss reel",
                    "href": "https://onlyfans.com/rubber_succubus",
                },
            ],
            "upcomingEvents": [
                {
                    "title": "San Francisco Rubber Social",
                    "date": "Nov 22, 2026",
                    "time": "8:00 PM",
                    "location": "SoMa, San Francisco",
                    "description": "Heavy rubber & latex fetish community mixer.",
                    "link": "https://example.com/sf-rubber-social",
                    "live": True,
                }
            ],
            "vault": {"url": "https://onlyfans.com/rubber_succubus", "label": "Unlock the Vault"},
            "welcomeGift": {
                "url": "https://example.com/teaser-pack",
                "label": "Free Teaser Set",
                "blurb": "Five exclusive gloss shots delivered by link.",
            },
        }
        for label, vp in [("1440x900", {"width": 1440, "height": 900}), ("390x844", {"width": 390, "height": 844})]:
            with self.subTest(viewport=label):
                with rt.new_context(viewport=vp, engine="chromium") as s:
                    install_site_content_override(s.page, populated_overrides)
                    for path, slug in [("/", "home"), ("/services", "services"), ("/gallery", "gallery"), ("/events", "events")]:
                        goto_route(s.page, rt.dev_url, path)
                        self._audit_and_capture(s, f"t4_populated_{label}_{slug}", full_page=True)
                    s.assert_no_runtime_errors()


if __name__ == "__main__":
    unittest.main()
