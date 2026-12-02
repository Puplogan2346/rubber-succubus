"""Tier 1 — Core Feature Coverage: Age Gate, Navigation & Mobile Drawer, and Home Page.

Covers Feature Areas 1–3 with >= 5 distinct genuine tests per area (17 tests total).
"""

from __future__ import annotations

import re
import unittest
from datetime import datetime, timedelta, timezone

from playwright.sync_api import expect

from tests.e2e.harness import get_runtime
from tests.e2e.helpers import AGE_CONFIRM_RE, goto_route, pass_age_gate, wait_raf
from tests.e2e.mocks import install_site_content_override, load_base_site_content


class TestTier1AgeGate(unittest.TestCase):
    """Feature Area 1: 18+ Age Gate (5 tests)."""

    def test_01_age_gate_blocks_home_before_verification(self) -> None:
        rt = get_runtime()
        with rt.new_context(age_verified=False) as s:
            goto_route(s.page, rt.preview_url, "/")
            dialog = s.page.get_by_role("dialog")
            expect(dialog).to_be_visible()
            self.assertEqual(dialog.get_attribute("aria-modal"), "true")
            expect(dialog.get_by_text(re.compile(r"Adults only", re.I))).to_be_visible()
            expect(dialog.get_by_role("button", name=AGE_CONFIRM_RE)).to_be_visible()
            # Main Home hero CTA must NOT be exposed behind the age gate.
            expect(
                s.page.get_by_role("link", name=re.compile(r"See what I shoot", re.I)).or_(
                    s.page.get_by_role("button", name=re.compile(r"See what I shoot", re.I))
                )
            ).to_have_count(0)
            s.assert_no_runtime_errors()

    def test_02_age_gate_gates_deep_link_and_unlocks_target_route(self) -> None:
        rt = get_runtime()
        with rt.new_context(age_verified=False) as s:
            goto_route(s.page, rt.preview_url, "/services")
            dialog = s.page.get_by_role("dialog")
            expect(dialog).to_be_visible()
            pass_age_gate(s.page)
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Work with me", re.I))).to_be_visible()
            self.assertTrue(s.page.url.rstrip("/").endswith("/services"))
            s.assert_no_runtime_errors()

    def test_03_age_gate_confirm_persists_localstorage_and_reveals_home(self) -> None:
        rt = get_runtime()
        with rt.new_context(age_verified=False) as s:
            goto_route(s.page, rt.preview_url, "/")
            pass_age_gate(s.page)
            stored = s.page.evaluate('() => window.localStorage.getItem("rs-age-verified")')
            self.assertEqual(stored, "true")
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Rubber Succubus", re.I))).to_be_visible()
            s.assert_no_runtime_errors()

    def test_04_age_gate_exit_redirects_to_google(self) -> None:
        rt = get_runtime()
        with rt.new_context(age_verified=False) as s:
            goto_route(s.page, rt.preview_url, "/")
            dialog = s.page.get_by_role("dialog")
            expect(dialog).to_be_visible()
            exit_btn = dialog.get_by_role("button", name=re.compile(r"^Exit$", re.I))
            expect(exit_btn).to_be_visible()
            with s.page.expect_navigation(url=re.compile(r"google\.com", re.I)):
                exit_btn.click()
            self.assertIn("google.com", s.page.url.lower())

    def test_05_age_gate_legal_routes_bypass_gate(self) -> None:
        rt = get_runtime()
        legal_cases = [
            ("/privacy", r"Privacy Policy"),
            ("/terms", r"Terms of Service"),
            ("/2257", r"2257"),
        ]
        for path, heading_re in legal_cases:
            with self.subTest(route=path):
                with rt.new_context(age_verified=False) as s:
                    goto_route(s.page, rt.preview_url, path)
                    expect(s.page.get_by_role("heading", level=1, name=re.compile(heading_re, re.I))).to_be_visible()
                    expect(s.page.get_by_role("dialog")).to_have_count(0)
                    s.assert_no_runtime_errors()


class TestTier1NavigationAndDrawer(unittest.TestCase):
    """Feature Area 2: Navigation, Mobile Drawer & AnnouncementBanner (6 tests)."""

    def test_01_nav_semantic_links_and_aria_current_page(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/")
            nav = s.page.locator("nav").first
            expect(nav).to_be_visible()
            for label, path in [
                ("Services", "/services"),
                ("Gallery", "/gallery"),
                ("FAQ", "/faq"),
                ("Events", "/events"),
                ("Connect", "/connect"),
            ]:
                link = nav.get_by_role("link", name=re.compile(rf"^{re.escape(label)}$", re.I)).first
                expect(link).to_be_visible()
                link.click()
                expect(s.page).to_have_url(re.compile(rf"{re.escape(path)}/?$"))
                expect(link).to_have_attribute("aria-current", "page")
            s.assert_no_runtime_errors()

    def test_02_nav_commissions_status_chips_all_three_states(self) -> None:
        rt = get_runtime()
        cases = [
            ("open", r"Commissions open"),
            ("waitlist", r"Waitlist only"),
            ("closed", r"Commissions closed"),
        ]
        for status, expected_re in cases:
            with self.subTest(status=status):
                with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
                    install_site_content_override(s.page, {"commissions": {"status": status}})
                    goto_route(s.page, rt.dev_url, "/")
                    nav = s.page.locator("nav").first
                    expect(nav.get_by_text(re.compile(expected_re, re.I))).to_be_visible()
                    s.assert_no_runtime_errors()

    def test_03_nav_social_icon_aria_labels_and_skip_to_content_link(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/")
            nav = s.page.locator("nav").first
            x_link = nav.locator('a[href*="x.com"]').first
            email_link = nav.locator('a[href^="mailto:"]').first
            expect(x_link).to_be_visible()
            expect(email_link).to_be_visible()
            self.assertTrue((x_link.get_attribute("aria-label") or "").strip(), "Twitter/X nav icon missing aria-label")
            self.assertTrue((email_link.get_attribute("aria-label") or "").strip(), "Email nav icon missing aria-label")

            skip_link = s.page.locator('a[href="#main-content"]').first
            expect(skip_link).to_have_count(1)
            expect(s.page.locator("main#main-content")).to_have_count(1)
            s.assert_no_runtime_errors()

    def test_04_mobile_drawer_open_close_scroll_lock_and_commissions_chip(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 390, "height": 844}) as s:
            goto_route(s.page, rt.preview_url, "/")
            toggle = s.page.get_by_role("button", name=re.compile(r"Toggle menu", re.I))
            expect(toggle).to_be_visible()
            self.assertEqual(toggle.get_attribute("aria-expanded"), "false")

            toggle.click()
            drawer = s.page.locator("#mobile-menu")
            expect(drawer).to_be_visible()
            self.assertEqual(drawer.get_attribute("role"), "dialog")
            self.assertEqual(drawer.get_attribute("aria-modal"), "true")
            self.assertEqual(toggle.get_attribute("aria-expanded"), "true")
            self.assertEqual(s.page.evaluate("() => document.body.style.overflow"), "hidden")

            # Mobile drawer must surface commissions status chip as well as route links.
            expect(drawer.get_by_text(re.compile(r"Commissions open|Waitlist only|Commissions closed", re.I))).to_be_visible()
            expect(drawer.get_by_role("link", name=re.compile(r"^Services$", re.I))).to_be_visible()

            # Close via Escape restores body scroll.
            s.page.keyboard.press("Escape")
            expect(drawer).to_be_hidden()
            self.assertNotEqual(s.page.evaluate("() => document.body.style.overflow"), "hidden")

            # Re-open and close via brand logo click.
            toggle.click()
            expect(drawer).to_be_visible()
            brand_trigger = s.page.locator("nav").get_by_text(re.compile(r"Rubber Succubus", re.I)).first
            brand_trigger.click()
            expect(drawer).to_be_hidden()
            s.assert_no_runtime_errors()

    def test_05_mobile_drawer_closes_automatically_on_desktop_resize(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 390, "height": 844}) as s:
            goto_route(s.page, rt.preview_url, "/")
            s.page.get_by_role("button", name=re.compile(r"Toggle menu", re.I)).click()
            drawer = s.page.locator("#mobile-menu")
            expect(drawer).to_be_visible()

            s.page.set_viewport_size({"width": 1024, "height": 800})
            expect(drawer).to_be_hidden()
            self.assertNotEqual(s.page.evaluate("() => document.body.style.overflow"), "hidden")
            s.assert_no_runtime_errors()

    def test_06_announcement_banner_countdown_spa_link_and_dismiss(self) -> None:
        rt = get_runtime()
        future_iso = (datetime.now(timezone.utc) + timedelta(days=2, hours=3)).isoformat()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "announcement": {
                        "message": "Fall rubber bookings open now",
                        "targetDate": future_iso,
                        "linkText": "View services",
                        "linkHref": "/services",
                    }
                },
            )
            goto_route(s.page, rt.dev_url, "/")
            expect(s.page.get_by_text("Fall rubber bookings open now")).to_be_visible()
            nav_el = s.page.locator("nav").first
            banner_text = nav_el.inner_text()
            banner_raw = nav_el.text_content() or ""
            self.assertRegex(banner_text, re.compile(r"\d+d \d+h \d+m|\d+h \d+m \d+s", re.I))
            self.assertNotIn("nan", banner_raw.lower())
            self.assertNotRegex(banner_text, re.compile(r"\bnan\b|nan[dhms]", re.I))

            # Internal route link must navigate via SPA without full document reload.
            s.page.evaluate("() => { window.__spaMarker = 'alive'; }")
            s.page.locator("nav").get_by_role("link", name=re.compile(r"View services", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/services/?$"))
            self.assertEqual(s.page.evaluate("() => window.__spaMarker"), "alive")

            # Dismiss hides the banner cleanly.
            dismiss_btn = s.page.get_by_role("button", name=re.compile(r"Dismiss announcement", re.I))
            expect(dismiss_btn).to_be_visible()
            dismiss_btn.click()
            expect(s.page.get_by_text("Fall rubber bookings open now")).to_be_hidden()
            s.assert_no_runtime_errors()


class TestTier1HomePage(unittest.TestCase):
    """Feature Area 3: Home / Hero / Ticker / Explore / Vault / WelcomeGift (6 tests)."""

    def test_01_home_hero_heading_bg_webp_and_primary_ctas(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            bg_responses: list[int] = []
            s.page.on("response", lambda r: bg_responses.append(r.status) if "/bg.webp" in r.url else None)
            goto_route(s.page, rt.preview_url, "/")

            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Rubber Succubus", re.I))).to_be_visible()
            all_links = s.page.get_by_role("link", name=re.compile(r"All my links", re.I))
            expect(all_links).to_be_visible()
            self.assertEqual(all_links.get_attribute("href"), "/connect")

            # Default unlocked Vault Teaser links directly to the primary paid creator platform.
            vault_link = s.page.get_by_role("link", name=re.compile(r"Unlock everything", re.I))
            vault_link.scroll_into_view_if_needed()
            expect(vault_link).to_be_visible()
            self.assertEqual(vault_link.get_attribute("href"), "https://onlyfans.com/rubber_succubus")
            self.assertEqual(vault_link.get_attribute("target"), "_blank")
            self.assertIn("noopener", (vault_link.get_attribute("rel") or "").lower())

            # Hero image asset loaded cleanly with HTTP 200.
            self.assertTrue(any(code == 200 for code in bg_responses), f"Expected /bg.webp HTTP 200, saw {bg_responses}")

            s.page.get_by_role("link", name=re.compile(r"All my links", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/connect/?$"))

            goto_route(s.page, rt.preview_url, "/")
            s.page.get_by_role("link", name=re.compile(r"See what I shoot", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/services/?$"))
            s.assert_no_runtime_errors()

    def test_02_home_ticker_marquee_displays_configured_words(self) -> None:
        rt = get_runtime()
        base = load_base_site_content()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/")
            ticker = s.page.locator(".ticker-strip, .animate-ticker").first
            expect(ticker).to_be_visible()
            ticker_text = ticker.inner_text()
            for word in base["tickerWords"]:
                self.assertIn(word.lower(), ticker_text.lower())
            s.assert_no_runtime_errors()

    def test_03_home_explore_five_cards_navigate_to_all_routes(self) -> None:
        rt = get_runtime()
        cards = [
            ("Services", "/services"),
            ("Gallery", "/gallery"),
            ("FAQ", "/faq"),
            ("Events", "/events"),
            ("Connect", "/connect"),
        ]
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            for title, path in cards:
                goto_route(s.page, rt.preview_url, "/")
                # Scope to <section> outside <footer> to avoid matching Footer's "Explore" heading.
                explore_heading = s.page.locator("section").get_by_role("heading", name=re.compile(r"^Explore$", re.I)).first
                explore_heading.scroll_into_view_if_needed()
                explore_section = explore_heading.locator("xpath=ancestor::section[1]")
                card = explore_section.locator("button, a").filter(
                    has=s.page.get_by_text(re.compile(rf"^{re.escape(title)}$", re.I))
                ).first
                expect(card).to_be_visible()
                card.click()
                expect(s.page).to_have_url(re.compile(rf"{re.escape(path)}/?$"))
            s.assert_no_runtime_errors()

    def test_04_home_behind_the_mask_and_conditional_vault_gift_testimonials(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "vault": {"url": "https://onlyfans.com/rubber_succubus", "label": "Enter the Vault"},
                    "welcomeGift": {
                        "url": "https://example.com/rubber-teaser-pack",
                        "label": "Free Teaser Set",
                        "blurb": "Five exclusive gloss shots for subscribers.",
                    },
                    "testimonials": [
                        {
                            "quote": "Incredible gloss and studio direction.",
                            "attribution": "Latex Client — Custom Shoot",
                        }
                    ],
                },
            )
            goto_route(s.page, rt.dev_url, "/")

            about_h = s.page.get_by_role("heading", name=re.compile(r"Behind the Mask", re.I))
            about_h.scroll_into_view_if_needed()
            expect(about_h).to_be_visible()

            kind_words = s.page.get_by_text("Incredible gloss and studio direction.")
            kind_words.scroll_into_view_if_needed()
            expect(kind_words).to_be_visible()
            expect(s.page.get_by_text(re.compile(r"Latex Client — Custom Shoot", re.I))).to_be_visible()

            vault_link = s.page.get_by_role("link", name=re.compile(r"Enter the Vault", re.I))
            vault_link.scroll_into_view_if_needed()
            expect(vault_link).to_be_visible()
            self.assertEqual(vault_link.get_attribute("href"), "https://onlyfans.com/rubber_succubus")

            gift_input = s.page.get_by_label(re.compile(r"Email address for the welcome gift", re.I))
            gift_input.scroll_into_view_if_needed()
            gift_input.fill("rubberfan@example.com")
            s.page.get_by_role("button", name=re.compile(r"Unlock It", re.I)).click()
            unlock_link = s.page.get_by_role("link", name=re.compile(r"Unlock Free Teaser Set", re.I))
            expect(unlock_link).to_be_visible()
            self.assertEqual(unlock_link.get_attribute("href"), "https://example.com/rubber-teaser-pack")
            s.assert_no_runtime_errors()

    def test_05_home_bottom_connect_cta_and_mobile_sticky_book_cta(self) -> None:
        rt = get_runtime()
        # Desktop bottom CTA -> /connect
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/")
            find_me = s.page.get_by_role("heading", name=re.compile(r"Find me", re.I))
            find_me.scroll_into_view_if_needed()
            cta_section = find_me.locator("xpath=ancestor::section[1]")
            cta_section.get_by_role("link", name=re.compile(r"^Connect$", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/connect/?$"))
            s.assert_no_runtime_errors()

        # Mobile StickyBookCTA appears after scrolling > 600px and routes to /services
        with rt.new_context(viewport={"width": 390, "height": 844}) as s:
            goto_route(s.page, rt.preview_url, "/")
            sticky_btn = s.page.get_by_role("link", name=re.compile(r"See services", re.I))
            expect(sticky_btn).to_be_hidden()
            s.page.evaluate("() => window.scrollTo({ top: 750, behavior: 'instant' })")
            wait_raf(s.page, 3)
            expect(sticky_btn).to_be_visible()
            sticky_btn.click()
            expect(s.page).to_have_url(re.compile(r"/services/?$"))
            s.assert_no_runtime_errors()

    def test_06_home_optional_copy_overrides_render_cleanly(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "home": {
                        "heroSubtitle": "Obsidian Heavy Rubber",
                        "heroTagline": "Bespoke gloss photography and hooded latex cinema.",
                        "aboutHeading": "Inside the Heavy Rubber Studio",
                        "aboutBody": [
                            "Shooting custom gay rubber editorials in studio.",
                            "Discreet studio bookings and custom video briefs welcome.",
                        ],
                    }
                },
            )
            goto_route(s.page, rt.dev_url, "/")
            expect(s.page.get_by_text("Obsidian Heavy Rubber")).to_be_visible()
            expect(s.page.get_by_text("Bespoke gloss photography and hooded latex cinema.")).to_be_visible()

            about_h = s.page.get_by_role("heading", name=re.compile(r"Inside the Heavy Rubber Studio", re.I))
            about_h.scroll_into_view_if_needed()
            expect(about_h).to_be_visible()
            expect(s.page.get_by_text("Shooting custom gay rubber editorials in studio.")).to_be_visible()
            expect(s.page.get_by_text("Discreet studio bookings and custom video briefs welcome.")).to_be_visible()
            s.assert_no_runtime_errors()


if __name__ == "__main__":
    unittest.main()
