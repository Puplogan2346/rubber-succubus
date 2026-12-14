"""Tier 2 — Boundary & Corner Cases: Forms, Routing, Storage Resilience & Edge States.

Covers boundary/corner cases across Feature Areas 1–12 (paired with WCAG/mobile/reduced-motion
audits in test_tier2_a11y_visual.py and Admin/Security edge cases in test_tier2_admin_config.py
so every one of the 14 feature areas has >= 5 distinct Tier 2 tests).
"""

from __future__ import annotations

import re
import unittest

from playwright.sync_api import Route, expect

from tests.e2e.audits import audit_layout_and_assets, compute_contrast_ratio
from tests.e2e.harness import get_runtime
from tests.e2e.helpers import (
    AGE_CONFIRM_RE,
    assert_invalid_input_described_by_visible_error,
    find_copy_button,
    find_service_cta,
    goto_route,
    pass_age_gate,
    wait_raf,
)
from tests.e2e.mocks import FormspreeMock, MailchimpMock, install_site_content_override


class TestTier2AgeGateBoundary(unittest.TestCase):
    """Tier 2 Boundary Cases — Area 1: Age Gate (3 tests here + 2 in a11y_visual = 5)."""

    def test_01_age_gate_private_mode_storage_throws_allows_in_memory_entry(self) -> None:
        rt = get_runtime()
        with rt.new_context(age_verified=False, private_storage_throws=True) as s:
            goto_route(s.page, rt.preview_url, "/")
            dialog = s.page.get_by_role("dialog")
            expect(dialog).to_be_visible()
            dialog.get_by_role("button", name=AGE_CONFIRM_RE).click()
            expect(dialog).to_be_hidden()
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Rubber Succubus", re.I))).to_be_visible()
            s.assert_no_runtime_errors()

    def test_02_age_gate_corrupted_localstorage_value_keeps_gate_locked(self) -> None:
        rt = get_runtime()
        for bad_val in ("false", "yes", "1", ""):
            with self.subTest(value=bad_val):
                with rt.new_context(age_verified=False) as s:
                    s.context.add_init_script(
                        f'try {{ window.localStorage.setItem("rs-age-verified", {bad_val!r}); }} catch {{}}'
                    )
                    goto_route(s.page, rt.preview_url, "/")
                    expect(s.page.get_by_role("dialog")).to_be_visible()
                    s.assert_no_runtime_errors()

    def test_03_age_gate_unknown_route_gated_then_shows_404(self) -> None:
        rt = get_runtime()
        with rt.new_context(age_verified=False) as s:
            goto_route(s.page, rt.preview_url, "/does-not-exist-anywhere")
            expect(s.page.get_by_role("dialog")).to_be_visible()
            pass_age_gate(s.page)
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"tied up at the moment", re.I))).to_be_visible()
            s.assert_no_runtime_errors()


class TestTier2NavAndBannerBoundary(unittest.TestCase):
    """Tier 2 Boundary Cases — Area 2: Navigation & AnnouncementBanner (5 tests here + 2 in a11y_visual = 7)."""

    def test_01_nav_trailing_slash_normalization_sets_aria_current(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            for path, label in [("/services/", "Services"), ("/faq/", "FAQ")]:
                with self.subTest(path=path):
                    goto_route(s.page, rt.preview_url, path)
                    link = s.page.locator("nav").get_by_role("link", name=re.compile(rf"^{label}$", re.I)).first
                    expect(link).to_have_attribute("aria-current", "page")
            s.assert_no_runtime_errors()

    def test_02_nav_unknown_commission_status_fallback_and_closed_no_ping(self) -> None:
        rt = get_runtime()
        # Unknown status -> safe fallback to "Commissions open"
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"commissions": {"status": "paused"}})
            goto_route(s.page, rt.dev_url, "/")
            expect(s.page.locator("nav").get_by_text(re.compile(r"Commissions open", re.I))).to_be_visible()
            s.assert_no_runtime_errors()

        # Closed status -> no animate-ping element
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"commissions": {"status": "closed"}})
            goto_route(s.page, rt.dev_url, "/")
            nav = s.page.locator("nav").first
            expect(nav.get_by_text(re.compile(r"Commissions closed", re.I))).to_be_visible()
            ping_count = nav.evaluate(
                """(el) => Array.from(el.querySelectorAll('*')).filter((n) => getComputedStyle(n).animationName.includes('ping')).length"""
            )
            self.assertEqual(ping_count, 0, "Closed commissions status must NOT animate a ping dot")
            s.assert_no_runtime_errors()

    def test_03_announcement_invalid_target_date_never_renders_nan_and_past_hides_countdown(self) -> None:
        rt = get_runtime()
        for bad_date in ("not-a-date", "2020-01-01T00:00:00Z"):
            with self.subTest(targetDate=bad_date):
                with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
                    install_site_content_override(
                        s.page,
                        {"announcement": {"message": "Latex drop announcement", "targetDate": bad_date}},
                    )
                    goto_route(s.page, rt.dev_url, "/")
                    expect(s.page.get_by_text("Latex drop announcement")).to_be_visible()
                    nav_el = s.page.locator("nav").first
                    nav_text = nav_el.inner_text()
                    nav_raw = nav_el.text_content() or ""
                    self.assertNotIn("nan", nav_raw.lower())
                    self.assertNotRegex(nav_text, re.compile(r"\bnan\b|nan[dhms]", re.I))
                    self.assertNotRegex(nav_text, re.compile(r"\d+d \d+h \d+m|\d+h \d+m \d+s", re.I))
                    s.assert_no_runtime_errors()

    def test_04_announcement_message_keyed_dismiss_and_private_storage_resilience(self) -> None:
        rt = get_runtime()
        # Message-keyed dismiss: dismissing Message A stays dismissed for A, but Message B re-appears.
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"announcement": {"message": "Banner Message Alpha"}})
            goto_route(s.page, rt.dev_url, "/")
            expect(s.page.get_by_text("Banner Message Alpha")).to_be_visible()
            s.page.get_by_role("button", name=re.compile(r"Dismiss announcement", re.I)).click()
            expect(s.page.get_by_text("Banner Message Alpha")).to_be_hidden()

            # Reloading same message keeps it hidden
            s.page.reload(wait_until="domcontentloaded")
            expect(s.page.get_by_role("heading", level=1)).to_be_visible()
            wait_raf(s.page, 3)
            expect(s.page.get_by_text("Banner Message Alpha")).to_be_hidden()

            # Switching to Message Beta in same session re-shows the banner!
            s.page.unroute("**/src/config/site-content.json*")
            install_site_content_override(s.page, {"announcement": {"message": "Banner Message Beta"}})
            s.page.reload(wait_until="domcontentloaded")
            expect(s.page.get_by_text("Banner Message Beta")).to_be_visible()
            s.assert_no_runtime_errors()

        # Private-mode sessionStorage throws cleanly on dismiss
        with rt.new_context(viewport={"width": 1440, "height": 900}, age_verified=False, private_storage_throws=True) as s:
            install_site_content_override(s.page, {"announcement": {"message": "Private Storage Banner"}})
            goto_route(s.page, rt.dev_url, "/")
            pass_age_gate(s.page)
            expect(s.page.get_by_text("Private Storage Banner")).to_be_visible()
            s.page.get_by_role("button", name=re.compile(r"Dismiss announcement", re.I)).click()
            expect(s.page.get_by_text("Private Storage Banner")).to_be_hidden()
            s.assert_no_runtime_errors()

    def test_05_announcement_unsafe_javascript_href_blocked(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "announcement": {
                        "message": "Security test banner",
                        "linkText": "Click me",
                        "linkHref": "javascript:alert(1)",
                    }
                },
            )
            goto_route(s.page, rt.dev_url, "/")
            expect(s.page.get_by_text("Security test banner")).to_be_visible()
            js_links = s.page.locator('nav a[href^="javascript:" i]')
            expect(js_links).to_have_count(0)
            s.assert_no_runtime_errors()

    def test_06_announcement_private_storage_dismiss_persists_across_spa_navigation(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1440, "height": 900},
            age_verified=False,
            private_storage_throws=True,
        ) as s:
            install_site_content_override(s.page, {"announcement": {"message": "Private SPA Banner"}})
            goto_route(s.page, rt.dev_url, "/")
            pass_age_gate(s.page)
            expect(s.page.get_by_text("Private SPA Banner")).to_be_visible()

            s.page.get_by_role("button", name=re.compile(r"Dismiss announcement", re.I)).click()
            expect(s.page.get_by_text("Private SPA Banner")).to_be_hidden()

            # SPA navigation to /services remounts Navigation/AnnouncementBanner; dismissal MUST persist.
            s.page.locator("nav").get_by_role("link", name=re.compile(r"^Services$", re.I)).first.click()
            expect(s.page).to_have_url(re.compile(r"/services/?$"))
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Work with me", re.I))).to_be_visible()
            wait_raf(s.page, 3)
            expect(s.page.get_by_text("Private SPA Banner")).to_have_count(0)
            s.assert_no_runtime_errors()


class TestTier2HomeBoundary(unittest.TestCase):
    """Tier 2 Boundary Cases — Area 3: Home Page (4 tests here + 3 in a11y_visual = 7)."""

    def test_01_home_empty_ticker_words_guard(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"tickerWords": []})
            goto_route(s.page, rt.dev_url, "/")
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Rubber Succubus", re.I))).to_be_visible()
            expect(s.page.locator(".ticker-strip")).to_have_count(0)
            s.assert_no_runtime_errors()

    def test_02_home_welcome_gift_whitespace_padded_and_invalid_email(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "welcomeGift": {
                        "url": "https://example.com/secret-rubber-gift",
                        "label": "Free Teaser Set",
                        "blurb": "Exclusive shots.",
                    }
                },
            )
            goto_route(s.page, rt.dev_url, "/")
            gift_input = s.page.get_by_label(re.compile(r"Email address for the welcome gift", re.I))
            gift_input.scroll_into_view_if_needed()
            form = gift_input.locator("xpath=ancestor::form[1]")
            self.assertIsNotNone(form.get_attribute("novalidate"), "WelcomeGift form should use noValidate")

            # Invalid email shows alert + aria-invalid + aria-describedby pointing to visible error
            gift_input.fill("not-an-email")
            s.page.get_by_role("button", name=re.compile(r"Unlock It", re.I)).click()
            assert_invalid_input_described_by_visible_error(s.page, gift_input)
            expect(form.get_by_role("alert")).to_be_visible()

            # Whitespace-padded email is accepted
            gift_input.fill("  padded@example.com  ")
            s.page.get_by_role("button", name=re.compile(r"Unlock It", re.I)).click()
            expect(s.page.get_by_role("link", name=re.compile(r"Free Teaser Set", re.I))).to_be_visible()
            s.assert_no_runtime_errors()

    def test_03_home_vault_empty_label_fallback_and_focus_visible_ring(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce") as s:
            for bad_label in ("", "   "):
                with self.subTest(label=bad_label):
                    s.page.unroute("**/src/config/site-content.json*")
                    install_site_content_override(
                        s.page,
                        {
                            "vault": {
                                "url": "https://onlyfans.com/rubber_succubus",
                                "label": bad_label,
                            }
                        },
                    )
                    goto_route(s.page, rt.dev_url, "/")
                    vault_link = s.page.get_by_role("link", name=re.compile(r"^Unlock the Vault$", re.I))
                    vault_link.scroll_into_view_if_needed()
                    expect(vault_link).to_be_visible()
                    self.assertEqual(vault_link.get_attribute("href"), "https://onlyfans.com/rubber_succubus")
                    self.assertEqual(vault_link.get_attribute("target"), "_blank")
                    rel = (vault_link.get_attribute("rel") or "").lower()
                    self.assertIn("noopener", rel)
                    self.assertIn("noreferrer", rel)
                    self.assertEqual((vault_link.text_content() or "").strip(), "Unlock the Vault")

                    cls = vault_link.get_attribute("class") or ""
                    self.assertIn("focus-visible:ring-2", cls)
                    self.assertIn("focus-visible:ring-red-500", cls)

                    # Focus preceding link and Tab onto Vault CTA to verify real keyboard :focus-visible ring
                    s.page.locator('main a[href="/connect"]').first.focus()
                    for _ in range(15):
                        s.page.keyboard.press("Tab")
                        if vault_link.evaluate("(el) => document.activeElement === el"):
                            break
                    wait_raf(s.page, 3)

                    focus_info = vault_link.evaluate(
                        r"""(el) => {
                            const cs = getComputedStyle(el);
                            const shadow = cs.boxShadow || "";
                            const matches = shadow.match(/(?:oklab|oklch|rgba?|color)\([^)]+\)/gi) || [];
                            const samples = matches.map((col) => {
                                const c = document.createElement("canvas");
                                c.width = 1; c.height = 1;
                                const ctx = c.getContext("2d", { willReadFrequently: true });
                                ctx.fillStyle = col;
                                ctx.fillRect(0, 0, 1, 1);
                                return Array.from(ctx.getImageData(0, 0, 1, 1).data);
                            });
                            return {
                                isActive: document.activeElement === el,
                                matchesFV: el.matches(":focus-visible"),
                                boxShadow: shadow,
                                samples,
                            };
                        }"""
                    )
                    self.assertTrue(focus_info["isActive"], f"Keyboard Tab did not focus Vault CTA: {focus_info}")
                    self.assertTrue(focus_info["matchesFV"], f"Vault CTA missing :focus-visible: {focus_info}")
                    self.assertNotEqual(focus_info["boxShadow"], "none", f"Vault CTA missing focus ring: {focus_info}")
                    ratios = [
                        compute_contrast_ratio(tuple(rgba), (0, 0, 0))
                        for rgba in focus_info["samples"]
                        if rgba[3] > 0
                    ]
                    self.assertTrue(ratios, f"No visible focus ring color sampled on Vault CTA: {focus_info}")
                    self.assertGreaterEqual(
                        max(ratios),
                        3.0,
                        f"Vault CTA focus ring contrast {max(ratios):.2f}:1 < 3.0:1: {focus_info}",
                    )
            s.assert_no_runtime_errors()

    def test_04_home_vault_empty_and_unsafe_urls_hide_section(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce") as s:
            for bad_url in ("", "   ", "javascript:alert(1)", "data:text/html,hi", "ftp://example.com"):
                with self.subTest(vault_url=bad_url):
                    s.page.unroute("**/src/config/site-content.json*")
                    install_site_content_override(
                        s.page,
                        {"vault": {"url": bad_url, "label": "Unlock everything"}},
                    )
                    goto_route(s.page, rt.dev_url, "/")
                    expect(
                        s.page.get_by_role("heading", level=1, name=re.compile(r"Rubber Succubus", re.I))
                    ).to_be_visible()
                    expect(s.page.get_by_role("heading", name=re.compile(r"^The Vault$", re.I))).to_have_count(0)
                    expect(
                        s.page.get_by_role("link", name=re.compile(r"Unlock everything|Unlock the Vault", re.I))
                    ).to_have_count(0)
                    expect(
                        s.page.locator(
                            'main a[href^="javascript:" i], main a[href^="data:" i], main a[href^="ftp:" i]'
                        )
                    ).to_have_count(0)
            s.assert_no_runtime_errors()


class TestTier2ServicesBoundary(unittest.TestCase):
    """Tier 2 Boundary Cases — Area 4: Services Catalog (3 tests here + 2 in a11y_visual = 5)."""

    def test_01_services_closed_without_note_renders_cleanly(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"commissions": {"status": "closed"}})
            goto_route(s.page, rt.dev_url, "/services")
            main_text = s.page.locator("main").inner_text()
            self.assertRegex(main_text, re.compile(r"closed", re.I))
            self.assertNotIn("undefined", main_text.lower())
            s.assert_no_runtime_errors()

    def test_02_services_waitlist_long_note_no_mobile_overflow(self) -> None:
        rt = get_runtime()
        long_note = (
            "Currently booking November and December custom latex shoots in studio; "
            "all waitlist briefs receive quotes within 48 hours."
        )
        with rt.new_context(viewport={"width": 360, "height": 800}) as s:
            install_site_content_override(s.page, {"commissions": {"status": "waitlist", "note": long_note}})
            goto_route(s.page, rt.dev_url, "/services")
            expect(s.page.get_by_text(long_note)).to_be_visible()
            layout = audit_layout_and_assets(s.page)
            self.assertEqual(layout["overflow_px"], 0, f"Horizontal overflow on /services at 360px: {layout}")
            s.assert_no_runtime_errors()

    def test_03_services_unknown_commission_status_safe_fallback(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"commissions": {"status": "mystery-state"}})
            goto_route(s.page, rt.dev_url, "/services")
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Work with me", re.I))).to_be_visible()
            expect(find_service_cta(s.page, re.compile(r"Photography", re.I))).to_be_visible()
            s.assert_no_runtime_errors()


class TestTier2CheckoutBoundary(unittest.TestCase):
    """Tier 2 Boundary Cases — Area 5: Checkout Flow (3 tests here + 2 in a11y_visual = 5)."""

    def test_01_checkout_unknown_service_id_falls_back_safely(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/checkout/nonexistent-service-xyz")
            h1 = s.page.get_by_role("heading", level=1)
            expect(h1).to_be_visible()
            self.assertTrue(len(h1.inner_text().strip()) > 0)
            expect(s.page.locator("#checkout-name")).to_be_visible()
            s.assert_no_runtime_errors()

    def test_02_checkout_whitespace_padded_email_accepted(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/checkout/photography")
            s.page.locator("#checkout-name").fill("Victor Gloss")
            s.page.locator("#checkout-email").fill("   victor@example.com   ")
            s.page.get_by_role("button", name=re.compile(r"Review inquiry|Continue to payment", re.I)).click()
            expect(s.page.get_by_text("Victor Gloss")).to_be_visible()
            expect(s.page.get_by_text(re.compile(r"victor@example\.com"))).to_be_visible()
            s.assert_no_runtime_errors()

    def test_03_checkout_invalid_emails_and_short_name_novalidate_aria_alerts(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/checkout/photography")
            form = s.page.locator("main form").first
            self.assertIsNotNone(form.get_attribute("novalidate"), "Checkout form must set noValidate")

            for bad_name, bad_email in [
                ("A", "not-an-email"),
                ("Valid Name", "a@b"),
                ("Valid Name", "a b@c.com"),
                ("   ", ""),
            ]:
                with self.subTest(name=bad_name, email=bad_email):
                    s.page.locator("#checkout-name").fill(bad_name)
                    s.page.locator("#checkout-email").fill(bad_email)
                    s.page.get_by_role("button", name=re.compile(r"Review inquiry|Continue to payment", re.I)).click()
                    assert_invalid_input_described_by_visible_error(s.page, s.page.locator("#checkout-email"))
                    expect(form.get_by_role("alert").first).to_be_visible()
                    # Must remain on Step 1
                    expect(s.page.locator("#checkout-name")).to_be_visible()
            s.assert_no_runtime_errors()

    def test_04_checkout_multi_slash_resolves_service_and_spa_switch_resets_step2_and_draft(self) -> None:
        rt = get_runtime()
        # (a) Multi-slash URL /checkout/photography// must resolve to Photography Session (not Custom Order).
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/checkout/photography//")
            expect(
                s.page.get_by_role("heading", level=1, name=re.compile(r"Photography Session", re.I))
            ).to_be_visible()
            s.assert_no_runtime_errors()

        # (b) SPA service switch /checkout/photography (Step 2 + mailtoDraft) -> /checkout/videography resets state.
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "announcement": {
                        "message": "Video slots open",
                        "linkText": "Book videography",
                        "linkHref": "/checkout/videography",
                    }
                },
            )
            goto_route(s.page, rt.dev_url, "/checkout/photography")
            expect(
                s.page.get_by_role("heading", level=1, name=re.compile(r"Photography Session", re.I))
            ).to_be_visible()
            s.page.locator("#checkout-name").fill("Alex Shine")
            s.page.locator("#checkout-email").fill("alex@example.com")
            s.page.get_by_role("button", name=re.compile(r"Review inquiry", re.I)).click()
            s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()
            expect(find_copy_button(s.page)).to_be_visible()

            s.page.evaluate("() => { window.__checkoutSpaSwitch = 'ok'; }")
            s.page.locator("nav").get_by_role("link", name=re.compile(r"Book videography", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/checkout/videography/?$"))
            self.assertEqual(s.page.evaluate("() => window.__checkoutSpaSwitch"), "ok")
            expect(
                s.page.get_by_role("heading", level=1, name=re.compile(r"Videography Package", re.I))
            ).to_be_visible()
            expect(s.page.locator("#checkout-name")).to_be_visible()
            expect(s.page.get_by_text(re.compile(r"Your email draft should open", re.I))).to_have_count(0)
            s.assert_no_runtime_errors()

    def test_05_checkout_stale_clipboard_rejection_after_edit_details_never_corrupts_new_draft(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            s.context.add_init_script(
                """(() => {
                    window.__deferredCopies = [];
                    const mockClipboard = {
                        writeText: (text) => new Promise((resolve, reject) => {
                            window.__deferredCopies.push({ text, resolve, reject });
                        }),
                    };
                    Object.defineProperty(navigator, "clipboard", {
                        configurable: true,
                        get: () => mockClipboard,
                    });
                    document.execCommand = () => false;
                })();"""
            )
            goto_route(s.page, rt.preview_url, "/checkout/photography")
            s.page.locator("#checkout-name").fill("Stale Copy")
            s.page.locator("#checkout-email").fill("stale@example.com")
            s.page.get_by_role("button", name=re.compile(r"Review inquiry", re.I)).click()
            s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()

            copy_btn = find_copy_button(s.page)
            expect(copy_btn).to_be_visible()
            copy_btn.click()
            self.assertEqual(s.page.evaluate("() => window.__deferredCopies.length"), 1)

            # Edit details while the first clipboard promise is still pending, then open a brand-new draft.
            s.page.get_by_role("button", name=re.compile(r"Edit details", re.I)).click()
            expect(s.page.locator("#checkout-name")).to_be_visible()
            s.page.locator("#checkout-name").fill("Fresh Draft")
            s.page.get_by_role("button", name=re.compile(r"Review inquiry", re.I)).click()
            s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()
            fresh_copy_btn = find_copy_button(s.page)
            expect(fresh_copy_btn).to_be_visible()

            # Rejecting the stale pre-edit clipboard promise must NEVER inject an error alert or textarea.
            s.page.evaluate("() => window.__deferredCopies[0].reject(new Error('Stale clipboard denied'))")
            wait_raf(s.page, 4)
            expect(s.page.get_by_role("alert")).to_have_count(0)
            expect(s.page.locator("textarea[readonly]")).to_have_count(0)
            expect(fresh_copy_btn).to_contain_text(re.compile(r"Copy email", re.I))

            # Confirm a fresh clipboard rejection on the NEW draft still activates the manual fallback cleanly.
            fresh_copy_btn.click()
            self.assertEqual(s.page.evaluate("() => window.__deferredCopies.length"), 2)
            s.page.evaluate("() => window.__deferredCopies[1].reject(new Error('Fresh clipboard denied'))")
            expect(s.page.get_by_role("alert")).to_contain_text(re.compile(r"Clipboard access is unavailable", re.I))
            expect(s.page.locator("textarea[readonly]")).to_have_count(1)
            s.assert_no_runtime_errors()


class TestTier2CustomOrderBoundary(unittest.TestCase):
    """Tier 2 Boundary Cases — Area 6: Custom Order Wizard (4 tests here + 2 in a11y_visual = 6)."""

    def test_01_custom_order_step1_blocks_without_format_selection(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/custom-order")
            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()
            expect(
                s.page.get_by_role("alert").filter(has_text=re.compile(r"Pick a format", re.I))
            ).to_be_visible()
            expect(s.page.locator("#order-brief")).to_have_count(0)
            s.assert_no_runtime_errors()

    def test_02_custom_order_step2_short_and_blank_brief_rejected(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/custom-order")
            s.page.get_by_role("button", name=re.compile(r"Photo Set", re.I)).first.click()
            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()

            for bad_brief in ("", "   ", "too short"):
                s.page.locator("#order-brief").fill(bad_brief)
                s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()
                assert_invalid_input_described_by_visible_error(s.page, s.page.locator("#order-brief"))
                expect(s.page.get_by_role("alert").first).to_be_visible()
                expect(s.page.locator("#order-name")).to_have_count(0)
            s.assert_no_runtime_errors()

    def test_03_custom_order_step3_whitespace_email_accepted_and_invalid_rejected(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"integrations": {"formspreeFormId": "xco_edge"}})
            fs = FormspreeMock(status=200).install(s.page)
            goto_route(s.page, rt.dev_url, "/custom-order")
            s.page.get_by_role("button", name=re.compile(r"Video", re.I)).first.click()
            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()
            s.page.locator("#order-brief").fill("Glossy heavy rubber transformation video brief.")
            s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()

            form = s.page.locator("main form").first
            self.assertIsNotNone(form.get_attribute("novalidate"), "CustomOrder Step 3 form must set noValidate")

            # Short name + invalid email rejected
            s.page.locator("#order-name").fill("A")
            s.page.locator("#order-email").fill("a@b")
            s.page.get_by_role("button", name=re.compile(r"Send my brief", re.I)).click()
            assert_invalid_input_described_by_visible_error(s.page, s.page.locator("#order-name"))
            assert_invalid_input_described_by_visible_error(s.page, s.page.locator("#order-email"))
            expect(form.get_by_role("alert").first).to_be_visible()
            self.assertEqual(len(fs.requests), 0)

            # Whitespace-padded email accepted
            s.page.locator("#order-name").fill("Eli Rubber")
            s.page.locator("#order-email").fill("  eli.rubber@example.com  ")
            s.page.get_by_role("button", name=re.compile(r"Send my brief", re.I)).click()
            expect(s.page.get_by_text(re.compile(r"Brief received", re.I))).to_be_visible()
            self.assertEqual(len(fs.requests), 1)
            s.assert_no_runtime_errors()

    def test_04_custom_order_formspree_500_shows_error_alert(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"integrations": {"formspreeFormId": "xco_500"}})
            FormspreeMock(status=500).install(s.page)
            goto_route(s.page, rt.dev_url, "/custom-order")
            s.page.get_by_role("button", name=re.compile(r"Photo Set", re.I)).first.click()
            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()
            s.page.locator("#order-brief").fill("Obsidian rubber portrait editorial request.")
            s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()
            s.page.locator("#order-name").fill("Liam Shine")
            s.page.locator("#order-email").fill("liam@example.com")
            s.page.get_by_role("button", name=re.compile(r"Send my brief", re.I)).click()
            expect(s.page.get_by_text(re.compile(r"Something went wrong", re.I))).to_be_visible()


class TestTier2GalleryBoundary(unittest.TestCase):
    """Tier 2 Boundary Cases — Area 7: Gallery & Lightbox (3 tests here + 2 in a11y_visual = 5)."""

    def test_01_gallery_single_photo_hides_prev_next_and_arrows_safe(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "galleryItems": [
                        {"id": 1, "type": "photo", "aspect": "aspect-[3/4]", "src": "/bg.webp", "alt": "Solo rubber"}
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/gallery")
            s.page.get_by_role("button", name=re.compile(r"View Solo rubber", re.I)).click()
            dialog = s.page.get_by_role("dialog")
            expect(dialog).to_be_visible()
            solo_img = dialog.locator('img[alt="Solo rubber"]')
            expect(solo_img).to_be_visible()
            expect(dialog.get_by_role("button", name=re.compile(r"Next photo", re.I))).to_have_count(0)
            expect(dialog.get_by_role("button", name=re.compile(r"Previous photo", re.I))).to_have_count(0)
            s.page.keyboard.press("ArrowRight")
            s.page.keyboard.press("ArrowLeft")
            expect(dialog).to_be_visible()
            expect(solo_img).to_be_visible()
            s.assert_no_runtime_errors()

    def test_02_gallery_missing_alt_and_video_without_href_handled_safely(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "galleryItems": [
                        {"id": 1, "type": "photo", "aspect": "aspect-square", "src": "/bg.webp"},
                        {"id": 2, "type": "video", "aspect": "aspect-[4/3]", "src": "/og.png"},
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/gallery")
            layout = audit_layout_and_assets(s.page)
            self.assertTrue(layout["ok"], f"Gallery asset/layout failure: {layout}")
            # Video without href must not produce broken '#' anchor
            expect(s.page.locator('main a[href="#"]')).to_have_count(0)
            s.assert_no_runtime_errors()

    def test_03_gallery_lightbox_arrow_navigation_preserves_body_scroll_lock(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "galleryItems": [
                        {"id": 1, "type": "photo", "aspect": "aspect-[3/4]", "src": "/bg.webp", "alt": "Shot 1"},
                        {"id": 2, "type": "photo", "aspect": "aspect-square", "src": "/og.png", "alt": "Shot 2"},
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/gallery")
            s.page.get_by_role("button", name=re.compile(r"View Shot 1", re.I)).click()
            expect(s.page.get_by_role("dialog")).to_be_visible()
            self.assertEqual(s.page.evaluate("() => document.body.style.overflow"), "hidden")

            # Observe whether body's style attribute mutates at all during ArrowRight/ArrowLeft.
            # Using attributeOldValue captures synchronous React useEffect cleanup+re-apply churn.
            s.page.evaluate(
                """() => {
                    window.__overflowMutations = [];
                    const mo = new MutationObserver((records) => {
                        for (const r of records) {
                            window.__overflowMutations.push({
                                oldValue: r.oldValue,
                                style: document.body.getAttribute("style") || "",
                            });
                        }
                    });
                    mo.observe(document.body, {
                        attributes: true,
                        attributeFilter: ["style"],
                        attributeOldValue: true,
                    });
                    window.__rsMo = mo;
                }"""
            )
            s.page.keyboard.press("ArrowRight")
            expect(s.page.get_by_role("dialog").get_by_text("2 / 2")).to_be_visible()
            s.page.keyboard.press("ArrowLeft")
            expect(s.page.get_by_role("dialog").get_by_text("1 / 2")).to_be_visible()

            mutations = s.page.evaluate(
                """() => {
                    for (const r of window.__rsMo.takeRecords()) {
                        window.__overflowMutations.push({
                            oldValue: r.oldValue,
                            style: document.body.getAttribute("style") || "",
                        });
                    }
                    window.__rsMo.disconnect();
                    return window.__overflowMutations;
                }"""
            )
            self.assertEqual(
                mutations,
                [],
                f"Lightbox arrow navigation tore down body scroll lock (overflow churn): {mutations}",
            )
            self.assertEqual(s.page.evaluate("() => document.body.style.overflow"), "hidden")
            s.page.keyboard.press("Escape")
            expect(s.page.get_by_role("dialog")).to_be_hidden()
            self.assertNotEqual(s.page.evaluate("() => document.body.style.overflow"), "hidden")
            s.assert_no_runtime_errors()


class TestTier2FAQBoundary(unittest.TestCase):
    """Tier 2 Boundary Cases — Area 8: FAQ Accordion + JSON-LD (3 tests here + 2 in a11y_visual = 5)."""

    def test_01_faq_keyboard_navigation_enter_space_and_arrow_down(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/faq")
            triggers = s.page.locator("main button[aria-expanded]")
            self.assertGreaterEqual(triggers.count(), 2)
            t0 = triggers.nth(0)
            t1 = triggers.nth(1)
            t0.focus()
            s.page.keyboard.press("Enter")
            expect(t0).to_have_attribute("aria-expanded", "true")
            s.page.keyboard.press("Space")
            expect(t0).to_have_attribute("aria-expanded", "false")
            s.page.keyboard.press("ArrowDown")
            focused_is_t1 = t1.evaluate("(el) => document.activeElement === el")
            self.assertTrue(focused_is_t1, "ArrowDown did not move keyboard focus to next FAQ trigger")
            s.assert_no_runtime_errors()

    def test_02_faq_empty_items_renders_without_crash(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"faqItems": []})
            goto_route(s.page, rt.dev_url, "/faq")
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"^FAQ$", re.I))).to_be_visible()
            expect(s.page.locator("main button[aria-expanded]")).to_have_count(0)
            s.assert_no_runtime_errors()

    def test_03_faq_special_html_and_quotes_safely_escaped_in_jsonld(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "faqItems": [
                        {
                            "id": "xss-check",
                            "question": 'Do you shoot "gloss" & <b>rubber</b>?',
                            "answer": "Yes — </script><img src=x onerror=window.__xss=1> stays text only.",
                        }
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/faq")
            expect(s.page.get_by_role("button", name=re.compile(r"Do you shoot", re.I))).to_be_visible()
            self.assertFalse(s.page.evaluate("() => Boolean(window.__xss)"))
            s.assert_no_runtime_errors()


class TestTier2EventsBoundary(unittest.TestCase):
    """Tier 2 Boundary Cases — Area 9: Events (5 tests here + 2 in a11y_visual = 7)."""

    def test_01_events_unsafe_javascript_and_empty_links_suppressed(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "upcomingEvents": [
                        {
                            "title": "Unsafe Script Event",
                            "date": "Nov 1, 2026",
                            "time": "8 PM",
                            "location": "Studio",
                            "description": "Unsafe link test",
                            "link": "javascript:alert(1)",
                            "live": True,
                        },
                        {
                            "title": "Hash Link Event",
                            "date": "Nov 2, 2026",
                            "time": "8 PM",
                            "location": "Studio",
                            "description": "Hash link test",
                            "link": "#",
                            "live": True,
                        },
                        {
                            "title": "Empty Link Event",
                            "date": "Nov 3, 2026",
                            "time": "8 PM",
                            "location": "Studio",
                            "description": "Empty link test",
                            "link": "",
                            "live": True,
                        },
                        {
                            "title": "Valid HTTPS Event",
                            "date": "Nov 4, 2026",
                            "time": "8 PM",
                            "location": "Studio",
                            "description": "Safe link test",
                            "link": "https://example.com/valid-event",
                            "live": True,
                        },
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/events")
            expect(s.page.get_by_text("Unsafe Script Event")).to_be_visible()
            expect(s.page.get_by_text("Hash Link Event")).to_be_visible()
            expect(s.page.get_by_text("Empty Link Event")).to_be_visible()
            expect(s.page.get_by_text("Valid HTTPS Event")).to_be_visible()

            expect(s.page.locator('main a[href^="javascript:" i]')).to_have_count(0)
            expect(s.page.locator('main a[href="#"]')).to_have_count(0)
            details_links = s.page.get_by_role("link", name=re.compile(r"Details", re.I))
            expect(details_links).to_have_count(1)
            expect(details_links.first).to_have_attribute("href", "https://example.com/valid-event")
            s.assert_no_runtime_errors()

    def test_02_events_duplicate_themed_day_names_zero_console_errors(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "themedDays": [
                        {"day": "Friday", "theme": "Rubber Friday AM"},
                        {"day": "Friday", "theme": "Rubber Friday PM"},
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/events")
            expect(s.page.get_by_text("Rubber Friday AM")).to_be_visible()
            expect(s.page.get_by_text("Rubber Friday PM")).to_be_visible()
            s.assert_no_runtime_errors()

    def test_03_events_all_unlive_shows_empty_state(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "upcomingEvents": [
                        {
                            "title": "Hidden Only Event",
                            "date": "TBD",
                            "time": "TBD",
                            "location": "Studio",
                            "description": "Unpublished",
                            "link": "#",
                            "live": False,
                        }
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/events")
            expect(s.page.get_by_text(re.compile(r"No public dates on the calendar yet", re.I))).to_be_visible()
            expect(s.page.get_by_text("Hidden Only Event")).to_have_count(0)
            s.assert_no_runtime_errors()

    def test_04_events_and_gallery_internal_links_navigate_spa_and_suppress_unsafe(self) -> None:
        rt = get_runtime()
        # (a) Events internal /connect link renders SPA <Link> while unsafe links stay suppressed.
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "upcomingEvents": [
                        {
                            "title": "Internal Inquiry Event",
                            "date": "Dec 1, 2026",
                            "time": "7 PM",
                            "location": "Private Studio",
                            "description": "Book through Connect.",
                            "link": "/connect",
                            "live": True,
                        },
                        {
                            "title": "Protocol Relative Event",
                            "date": "Dec 2, 2026",
                            "time": "7 PM",
                            "location": "Private Studio",
                            "description": "Unsafe protocol-relative.",
                            "link": "//evil.example/phish",
                            "live": True,
                        },
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/events")
            details_links = s.page.get_by_role("link", name=re.compile(r"^Details$", re.I))
            expect(details_links).to_have_count(1)
            expect(details_links.first).to_have_attribute("href", "/connect")
            self.assertIsNone(details_links.first.get_attribute("target"))

            s.page.evaluate("() => { window.__eventsSpa = 'ok'; }")
            details_links.first.click()
            expect(s.page).to_have_url(re.compile(r"/connect/?$"))
            self.assertEqual(s.page.evaluate("() => window.__eventsSpa"), "ok")
            s.assert_no_runtime_errors()

        # (b) Gallery internal video href renders SPA <Link> while unsafe video href stays non-link.
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "galleryItems": [
                        {
                            "id": 1,
                            "type": "video",
                            "aspect": "aspect-[4/3]",
                            "src": "/og.png",
                            "alt": "Internal Video Teaser",
                            "href": "/services",
                        },
                        {
                            "id": 2,
                            "type": "video",
                            "aspect": "aspect-[4/3]",
                            "src": "/bg.webp",
                            "alt": "Unsafe Video Teaser",
                            "href": "javascript:alert(1)",
                        },
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/gallery")
            expect(s.page.locator('main a[href^="javascript:" i]')).to_have_count(0)
            video_link = s.page.get_by_role("link", name=re.compile(r"Internal Video Teaser", re.I))
            expect(video_link).to_have_count(1)
            expect(video_link).to_have_attribute("href", "/services")
            s.page.evaluate("() => { window.__gallerySpa = 'ok'; }")
            video_link.click()
            expect(s.page).to_have_url(re.compile(r"/services/?$"))
            self.assertEqual(s.page.evaluate("() => window.__gallerySpa"), "ok")
            s.assert_no_runtime_errors()

    def test_05_events_empty_and_whitespace_location_omits_map_pin_row(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "upcomingEvents": [
                        {
                            "title": "Empty Location Night",
                            "date": "Nov 1, 2026",
                            "time": "8:00 PM",
                            "location": "",
                            "description": "Empty location boundary event.",
                            "link": "",
                            "live": True,
                        },
                        {
                            "title": "Whitespace Location Night",
                            "date": "Nov 2, 2026",
                            "time": "9:00 PM",
                            "location": "   ",
                            "description": "Whitespace location boundary event.",
                            "link": "",
                            "live": True,
                        },
                        {
                            "title": "Populated Studio Night",
                            "date": "Nov 3, 2026",
                            "time": "10:00 PM",
                            "location": "Studio North",
                            "description": "Populated location control event.",
                            "link": "",
                            "live": True,
                        },
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/events")
            for text in (
                "Empty Location Night",
                "Whitespace Location Night",
                "Populated Studio Night",
                "Nov 1, 2026",
                "8:00 PM",
                "Nov 2, 2026",
                "9:00 PM",
                "Nov 3, 2026",
                "10:00 PM",
                "Studio North",
            ):
                expect(s.page.get_by_text(text)).to_be_visible()

            cards = s.page.evaluate(
                r"""() => {
                    const out = {};
                    for (const h3 of document.querySelectorAll("main h3")) {
                        const title = (h3.innerText || "").trim();
                        const card = h3.closest("div.p-6") || h3.parentElement;
                        if (!card) continue;
                        const svgs = Array.from(card.querySelectorAll("svg"));
                        const mapPins = svgs.filter((svg) =>
                            (svg.getAttribute("class") || "").includes("lucide-map-pin")
                        );
                        const metaSpans = Array.from(card.querySelectorAll("div.flex.flex-wrap span"))
                            .map((sp) => (sp.innerText || "").trim())
                            .filter(Boolean);
                        out[title] = {
                            svgCount: svgs.length,
                            mapPinCount: mapPins.length,
                            metaItems: metaSpans,
                        };
                    }
                    return out;
                }"""
            )
            self.assertEqual(
                cards.get("Empty Location Night"),
                {"svgCount": 2, "mapPinCount": 0, "metaItems": ["Nov 1, 2026", "8:00 PM"]},
                f"Unexpected Empty Location Night card metadata: {cards}",
            )
            self.assertEqual(
                cards.get("Whitespace Location Night"),
                {"svgCount": 2, "mapPinCount": 0, "metaItems": ["Nov 2, 2026", "9:00 PM"]},
                f"Unexpected Whitespace Location Night card metadata: {cards}",
            )
            self.assertEqual(
                cards.get("Populated Studio Night"),
                {"svgCount": 3, "mapPinCount": 1, "metaItems": ["Nov 3, 2026", "10:00 PM", "Studio North"]},
                f"Unexpected Populated Studio Night card metadata: {cards}",
            )
            expect(s.page.locator("main svg.lucide-map-pin")).to_have_count(1)
            s.assert_no_runtime_errors()


class TestTier2ConnectBoundary(unittest.TestCase):
    """Tier 2 Boundary Cases — Area 10: Connect Hub & Forms (4 tests here + 2 in a11y_visual = 6)."""

    def test_01_connect_contact_validation_short_fields_and_invalid_emails(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/connect")
            form = s.page.locator("#contact-name").locator("xpath=ancestor::form[1]")
            self.assertIsNotNone(form.get_attribute("novalidate"), "Connect contact form must set noValidate")

            s.page.locator("#contact-name").fill("A")
            s.page.locator("#contact-email").fill("not-an-email")
            s.page.locator("#contact-subject").fill("Hi")
            s.page.locator("#contact-message").fill("too short")
            s.page.get_by_role("button", name=re.compile(r"Open email draft|Send message", re.I)).click()

            for field_id in ("#contact-name", "#contact-email", "#contact-subject", "#contact-message"):
                assert_invalid_input_described_by_visible_error(s.page, s.page.locator(field_id))
            self.assertGreaterEqual(form.get_by_role("alert").count(), 4)
            s.assert_no_runtime_errors()

    def test_02_connect_contact_whitespace_padded_email_accepted(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"integrations": {"formspreeFormId": "xcon_trim"}})
            fs = FormspreeMock(status=200).install(s.page)
            goto_route(s.page, rt.dev_url, "/connect")

            s.page.locator("#contact-name").fill("Theo Latex")
            s.page.locator("#contact-email").fill("  theo@example.com  ")
            s.page.locator("#contact-subject").fill("Shoot dates")
            s.page.locator("#contact-message").fill("Checking availability for a custom rubber shoot.")
            s.page.get_by_role("button", name=re.compile(r"Send message", re.I)).click()

            expect(s.page.get_by_text(re.compile(r"Message sent", re.I))).to_be_visible()
            self.assertEqual(len(fs.requests), 1)
            self.assertEqual(fs.requests[0]["payload"]["email"].strip(), "theo@example.com")
            s.assert_no_runtime_errors()

    def test_03_connect_contact_formspree_500_shows_error_alert(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"integrations": {"formspreeFormId": "xcon_500"}})
            FormspreeMock(status=500).install(s.page)
            goto_route(s.page, rt.dev_url, "/connect")

            s.page.locator("#contact-name").fill("Owen Rubber")
            s.page.locator("#contact-email").fill("owen@example.com")
            s.page.locator("#contact-subject").fill("Pricing question")
            s.page.locator("#contact-message").fill("How many edited stills come with a standard shoot?")
            s.page.get_by_role("button", name=re.compile(r"Send message", re.I)).click()

            expect(s.page.get_by_text(re.compile(r"Something went wrong", re.I))).to_be_visible()

    def test_04_connect_newsletter_validation_whitespace_email_and_network_failure(self) -> None:
        rt = get_runtime()
        mc_url = "https://example.us1.list-manage.com/subscribe/post?u=abc&id=def"

        # Invalid + whitespace-padded success
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"integrations": {"mailchimpActionUrl": mc_url}})
            mc = MailchimpMock(status=200).install(s.page)
            goto_route(s.page, rt.dev_url, "/connect")
            nl_input = s.page.get_by_label(re.compile(r"Email address for newsletter", re.I))
            nl_input.scroll_into_view_if_needed()
            nl_form = nl_input.locator("xpath=ancestor::form[1]")
            self.assertIsNotNone(nl_form.get_attribute("novalidate"), "Newsletter form must set noValidate")

            nl_input.fill("bad-email")
            nl_form.get_by_role("button", name=re.compile(r"Subscribe", re.I)).click()
            assert_invalid_input_described_by_visible_error(s.page, nl_input)
            expect(nl_form.get_by_role("alert")).to_be_visible()
            self.assertEqual(len(mc.requests), 0)

            nl_input.fill("  sub.padded@example.com  ")
            nl_form.get_by_role("button", name=re.compile(r"Subscribe", re.I)).click()
            expect(s.page.get_by_text(re.compile(r"Check your inbox", re.I))).to_be_visible()
            self.assertEqual(len(mc.requests), 1)
            s.assert_no_runtime_errors()

        # Network failure surfaces visible error feedback (never silently swallowed!)
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"integrations": {"mailchimpActionUrl": mc_url}})
            MailchimpMock(status="network_error").install(s.page)
            goto_route(s.page, rt.dev_url, "/connect")
            nl_input = s.page.get_by_label(re.compile(r"Email address for newsletter", re.I))
            nl_input.scroll_into_view_if_needed()
            nl_form = nl_input.locator("xpath=ancestor::form[1]")
            nl_input.fill("failtest@example.com")
            nl_form.get_by_role("button", name=re.compile(r"Subscribe", re.I)).click()
            expect(nl_form.get_by_role("alert")).to_be_visible()

    def test_05_unsafe_social_urls_and_empty_twitter_suppressed_at_runtime(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "brand": {"twitterUrl": ""},
                    "integrations": {
                        "formspreeFormId": "https://formspree.io/f/xabcdefg",
                        "gaMeasurementId": "not-a-ga-id<script>",
                    },
                    "socialLinks": [
                        {
                            "name": "OnlyFans",
                            "handle": "@rubber_succubus",
                            "url": "https://onlyfans.com/rubber_succubus",
                            "emoji": "🔞",
                            "live": True,
                            "priority": 1,
                        },
                        {
                            "name": "Twitter / X",
                            "handle": "@Rubber_Succubus",
                            "url": "javascript:alert(1)",
                            "emoji": "𝕏",
                            "live": True,
                            "primary": True,
                            "priority": 2,
                        },
                        {
                            "name": "Instagram",
                            "handle": "@broken_hash",
                            "url": "#",
                            "emoji": "📷",
                            "live": True,
                            "priority": 3,
                        },
                    ],
                },
            )
            goto_route(s.page, rt.dev_url, "/connect")
            # Footer omits X link cleanly when brand.twitterUrl is empty
            expect(s.page.locator('footer a[href=""]')).to_have_count(0)
            expect(s.page.locator("footer").get_by_role("link", name=re.compile(r"on X", re.I))).to_have_count(0)

            # Navigation suppresses unsafe javascript: primary social while preserving Email
            expect(s.page.locator('nav a[href^="javascript:" i]')).to_have_count(0)
            expect(s.page.locator("nav").get_by_role("link", name="Twitter / X")).to_have_count(0)
            expect(s.page.locator("nav").get_by_role("link", name="Email").first).to_be_visible()

            # Connect grid suppresses both '#' and 'javascript:' entries and renders only OnlyFans
            expect(s.page.locator('main a[href="#"]')).to_have_count(0)
            expect(s.page.locator('main a[href^="javascript:" i]')).to_have_count(0)
            social_cards = s.page.locator('main a[target="_blank"]')
            expect(social_cards).to_have_count(1)
            expect(social_cards.first).to_have_attribute("href", "https://onlyfans.com/rubber_succubus")

            # Malformed GA4 ID injects zero gtag scripts; full-URL Formspree ID falls back to mailto draft
            expect(s.page.locator('script[src*="googletagmanager.com/gtag/js"]')).to_have_count(0)
            expect(s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I))).to_be_visible()
            s.assert_no_runtime_errors()

    def test_06_sync_double_submit_sends_one_post_and_unmount_leaks_zero_timers(self) -> None:
        rt = get_runtime()
        mc_url = "https://example.us1.list-manage.com/subscribe/post?u=dbl&id=1"

        # (a) Synchronous double-click on Connect contact + newsletter sends exactly 1 POST each.
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "integrations": {
                        "formspreeFormId": "xdbl_con",
                        "mailchimpActionUrl": mc_url,
                    }
                },
            )
            fs = FormspreeMock(status=200).install(s.page)
            mc = MailchimpMock(status=200).install(s.page)
            goto_route(s.page, rt.dev_url, "/connect")

            s.page.locator("#contact-name").fill("Sync Lock")
            s.page.locator("#contact-email").fill("sync@example.com")
            s.page.locator("#contact-subject").fill("Double click guard")
            s.page.locator("#contact-message").fill("Testing synchronous double-submit lock.")
            s.page.evaluate(
                """() => {
                    const btn = Array.from(document.querySelectorAll('main button[type="submit"]'))
                        .find((b) => /send message/i.test(b.textContent || ''));
                    if (btn) { btn.click(); btn.click(); }
                }"""
            )
            expect(s.page.get_by_text(re.compile(r"Message sent", re.I))).to_be_visible()
            self.assertEqual(len(fs.requests), 1, f"Sync double-click sent {len(fs.requests)} Contact POSTs")

            nl_input = s.page.get_by_label(re.compile(r"Email address for newsletter", re.I))
            nl_input.scroll_into_view_if_needed()
            nl_input.fill("sync-nl@example.com")
            s.page.evaluate(
                """() => {
                    const btn = Array.from(document.querySelectorAll('main button[type="submit"]'))
                        .find((b) => /^subscribe$/i.test((b.textContent || '').trim()));
                    if (btn) { btn.click(); btn.click(); }
                }"""
            )
            expect(s.page.get_by_text(re.compile(r"Check your inbox", re.I))).to_be_visible()
            self.assertEqual(len(mc.requests), 1, f"Sync double-click sent {len(mc.requests)} Newsletter POSTs")
            s.assert_no_runtime_errors()

        # (b) Synchronous double-click on CustomOrder & WelcomeGift sends exactly 1 POST each.
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"integrations": {"formspreeFormId": "xdbl_co"}})
            fs_co = FormspreeMock(status=200).install(s.page)
            goto_route(s.page, rt.dev_url, "/custom-order")
            s.page.get_by_role("button", name=re.compile(r"Photo Set", re.I)).first.click()
            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()
            s.page.locator("#order-brief").fill("Sync double submit custom order brief test.")
            s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()
            s.page.locator("#order-name").fill("Sync Order")
            s.page.locator("#order-email").fill("order@example.com")
            s.page.evaluate(
                """() => {
                    const btn = document.querySelector('main button[type="submit"]');
                    if (btn) { btn.click(); btn.click(); }
                }"""
            )
            expect(s.page.get_by_text(re.compile(r"Brief received", re.I))).to_be_visible()
            self.assertEqual(len(fs_co.requests), 1, f"Sync double-click sent {len(fs_co.requests)} CustomOrder POSTs")
            s.assert_no_runtime_errors()

        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "integrations": {"mailchimpActionUrl": mc_url},
                    "welcomeGift": {
                        "url": "https://example.com/gift-sync",
                        "label": "Free Teaser Set",
                        "blurb": "Exclusive shots.",
                    },
                },
            )
            mc_gift = MailchimpMock(status=200).install(s.page)
            goto_route(s.page, rt.dev_url, "/")
            gift_input = s.page.get_by_label(re.compile(r"Email address for the welcome gift", re.I))
            gift_input.scroll_into_view_if_needed()
            gift_input.fill("gift-sync@example.com")
            s.page.evaluate(
                """() => {
                    const btn = Array.from(document.querySelectorAll('main button[type="submit"]'))
                        .find((b) => /unlock it/i.test(b.textContent || ''));
                    if (btn) { btn.click(); btn.click(); }
                }"""
            )
            expect(s.page.get_by_role("link", name=re.compile(r"Free Teaser Set", re.I))).to_be_visible()
            self.assertEqual(len(mc_gift.requests), 1, f"Sync double-click sent {len(mc_gift.requests)} WelcomeGift POSTs")
            s.assert_no_runtime_errors()

        # (c) Unmounting /connect while Formspree POST is in-flight leaks 0 post-unmount 5000ms timers.
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            s.context.add_init_script(
                """(() => {
                    window.__rsLongTimers = [];
                    const origSet = window.setTimeout;
                    window.setTimeout = function(fn, delay, ...args) {
                        const id = origSet.call(window, fn, delay, ...args);
                        if (Number(delay) >= 4000) {
                            window.__rsLongTimers.push({ id, delay: Number(delay), path: window.location.pathname });
                        }
                        return id;
                    };
                })();"""
            )
            install_site_content_override(s.page, {"integrations": {"formspreeFormId": "xunmount_con"}})
            FormspreeMock(status=200).install(s.page)
            held_routes: list[Route] = []
            armed = True

            def _hold_post(route: Route) -> None:
                nonlocal armed
                if armed and route.request.method.upper() == "POST":
                    armed = False
                    held_routes.append(route)
                    return
                route.fallback()

            s.page.route("https://formspree.io/f/*", _hold_post)
            goto_route(s.page, rt.dev_url, "/connect")
            s.page.locator("#contact-name").fill("Unmount User")
            s.page.locator("#contact-email").fill("unmount@example.com")
            s.page.locator("#contact-subject").fill("Leave mid-flight")
            s.page.locator("#contact-message").fill("Navigating away before POST resolves.")

            try:
                s.page.get_by_role("button", name=re.compile(r"Send message", re.I)).click()
                for _ in range(60):
                    if held_routes:
                        break
                    wait_raf(s.page, 1)
                self.assertEqual(len(held_routes), 1)

                # Navigate away to /faq while POST is still pending.
                s.page.locator("nav").get_by_role("link", name=re.compile(r"^FAQ$", re.I)).first.click()
                expect(s.page).to_have_url(re.compile(r"/faq/?$"))
                expect(s.page.get_by_role("heading", level=1, name=re.compile(r"^FAQ$", re.I))).to_be_visible()
            finally:
                while held_routes:
                    held_routes.pop(0).fallback()
                s.page.unroute("https://formspree.io/f/*", _hold_post)

            wait_raf(s.page, 6)
            leaked = s.page.evaluate(
                "() => (window.__rsLongTimers || []).filter((t) => t.path === '/faq')"
            )
            self.assertEqual(leaked, [], f"Unmounted /connect handler leaked timer(s) on /faq: {leaked}")
            s.assert_no_runtime_errors()

    def test_07_stale_mailto_draft_cleared_on_edit_and_validation_error(self) -> None:
        rt = get_runtime()
        # (a) Connect contact form clears stale mailtoDraft on edit & validation failure
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/connect")
            s.page.locator("#contact-name").fill("Evan Gloss")
            s.page.locator("#contact-email").fill("evan@example.com")
            s.page.locator("#contact-subject").fill("Studio inquiry")
            s.page.locator("#contact-message").fill("Interested in a full latex photo set.")
            s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()
            expect(find_copy_button(s.page)).to_be_visible()

            # Editing email immediately clears stale mailtoDraft
            s.page.locator("#contact-email").fill("bad-email")
            expect(s.page.get_by_text(re.compile(r"Your email draft should open", re.I))).to_have_count(0)

            # Submitting invalid form shows validation error WITHOUT stale confirmation box
            s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()
            assert_invalid_input_described_by_visible_error(s.page, s.page.locator("#contact-email"))
            expect(s.page.get_by_text(re.compile(r"Your email draft should open", re.I))).to_have_count(0)
            s.assert_no_runtime_errors()

        # (b) CustomOrder Step 3 clears stale mailtoDraft on edit & validation failure
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/custom-order")
            s.page.get_by_role("button", name=re.compile(r"Photo Set", re.I)).first.click()
            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()
            s.page.locator("#order-brief").fill("Custom obsidian latex shoot concept.")
            s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()
            s.page.locator("#order-name").fill("Evan Gloss")
            s.page.locator("#order-email").fill("evan@example.com")
            s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()
            expect(find_copy_button(s.page)).to_be_visible()

            s.page.locator("#order-email").fill("bad-email")
            expect(s.page.get_by_text(re.compile(r"Your email draft should open", re.I))).to_have_count(0)
            s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()
            assert_invalid_input_described_by_visible_error(s.page, s.page.locator("#order-email"))
            expect(s.page.get_by_text(re.compile(r"Your email draft should open", re.I))).to_have_count(0)
            s.assert_no_runtime_errors()


class TestTier2LegalAndRoutingBoundary(unittest.TestCase):
    """Tier 2 Boundary Cases — Area 11 (Legal, 2 here + 3 in a11y_visual = 5)
    & Area 12 (SEO/404, 2 here + 2 in admin_config + 1 in a11y_visual = 5).
    """

    def test_01_legal_routes_work_when_localstorage_throws(self) -> None:
        rt = get_runtime()
        for path, h1_re in [("/privacy", r"Privacy Policy"), ("/terms", r"Terms of Service"), ("/2257", r"2257")]:
            with self.subTest(route=path):
                with rt.new_context(age_verified=False, private_storage_throws=True) as s:
                    goto_route(s.page, rt.preview_url, path)
                    expect(s.page.get_by_role("heading", level=1, name=re.compile(h1_re, re.I))).to_be_visible()
                    expect(s.page.get_by_role("dialog")).to_have_count(0)
                    s.assert_no_runtime_errors()

    def test_02_legal_cross_route_transitions_preserve_and_clean_noindex(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/privacy")
            expect(s.page.locator('meta[name="robots"]')).to_have_attribute("content", re.compile(r"noindex", re.I))

            s.page.locator("footer").get_by_role("link", name=re.compile(r"^Terms$", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/terms/?$"))
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Terms of Service", re.I))).to_be_visible()
            expect(s.page.locator('meta[name="robots"]')).to_have_attribute("content", re.compile(r"noindex", re.I))

            s.page.locator("footer").get_by_role("link", name=re.compile(r"^2257$", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/2257/?$"))
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"2257", re.I))).to_be_visible()
            expect(s.page.locator('meta[name="robots"]')).to_have_attribute("content", re.compile(r"noindex", re.I))

            s.page.locator("nav").get_by_role("link", name=re.compile(r"^Services$", re.I)).first.click()
            expect(s.page).to_have_url(re.compile(r"/services/?$"))
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Work with me", re.I))).to_be_visible()
            expect(s.page.locator('meta[name="robots"]')).to_have_count(0)
            s.assert_no_runtime_errors()

    def test_03_unknown_route_and_404_render_not_found_with_main_and_back_home(self) -> None:
        rt = get_runtime()
        for path in ("/nonexistent", "/404"):
            with self.subTest(route=path):
                with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
                    goto_route(s.page, rt.preview_url, path)
                    expect(s.page.locator("main")).to_be_visible()
                    expect(s.page.get_by_role("heading", level=1, name=re.compile(r"tied up at the moment", re.I))).to_be_visible()
                    self.assertIn("Page Not Found", s.page.title())
                    s.page.get_by_role("link", name=re.compile(r"Back to Home", re.I)).click()
                    expect(s.page).to_have_url(re.compile(r"/$"))
                    s.assert_no_runtime_errors()

    def test_04_canonical_url_stays_clean_with_query_params(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/services?utm_source=test&ref=123")
            canonical = s.page.locator('link[rel="canonical"]').get_attribute("href") or ""
            self.assertEqual(canonical, "https://rubbersuccubus.com/services")
            self.assertNotIn("utm_source", canonical)
            self.assertEqual(s.page.title(), "Services — Rubber Succubus")
            s.assert_no_runtime_errors()

    def test_05_noindex_present_on_notfound_public_admin_checkout_and_cleared_on_public_routes(self) -> None:
        rt = get_runtime()
        for path in ("/404", "/does-not-exist", "/admin", "/checkout/photography"):
            with self.subTest(route=path):
                with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
                    goto_route(s.page, rt.preview_url, path)
                    expect(s.page.locator('meta[name="robots"]')).to_have_attribute(
                        "content", re.compile(r"noindex", re.I)
                    )
                    s.assert_no_runtime_errors()

        # Navigating away from noindex routes (/404 -> / and /checkout/photography -> /services) strips noindex.
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/404")
            expect(s.page.locator('meta[name="robots"]')).to_have_attribute("content", re.compile(r"noindex", re.I))
            s.page.get_by_role("link", name=re.compile(r"Back to Home", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/$"))
            expect(s.page.locator('meta[name="robots"]')).to_have_count(0)

            goto_route(s.page, rt.preview_url, "/checkout/photography")
            expect(s.page.locator('meta[name="robots"]')).to_have_attribute("content", re.compile(r"noindex", re.I))
            s.page.get_by_role("link", name=re.compile(r"Back to Services", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/services/?$"))
            expect(s.page.locator('meta[name="robots"]')).to_have_count(0)
            s.assert_no_runtime_errors()


if __name__ == "__main__":
    unittest.main()
