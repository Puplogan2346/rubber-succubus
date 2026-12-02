"""Tier 3 — Cross-Feature Pairwise Combinations.

Verifies genuine interactions across feature boundaries (14 comprehensive pairwise tests):
1. Deep-link through AgeGate -> exact target route unlock + reload persistence
2. Direct /privacy, /terms, /2257 AgeGate bypass + GA4 <Analytics /> gated pre-confirmation
3. Home scrolled >700px (`StickyBookCTA` visible) -> open `#mobile-menu` -> `elementFromPoint` hits `#mobile-menu`
4. Populated Gallery scrolled >700px (`StickyBookCTA` visible) + active `AnnouncementBanner` -> `#mobile-menu` clears top offset & covers `StickyBookCTA`
5. Services -> Checkout Step 1 -> Step 2 scroll reset + Edit details + `mailto:` copy-to-clipboard confirmation
6. Services -> Checkout Stripe (`buy.stripe.com` appends `prefilled_email`) vs non-Stripe processor-agnostic redirect
7. Services -> CustomOrder Steps 1 -> 2 -> 3 scroll reset + gay-rubber gear & boundaries + Formspree 200 & 500
8. Services -> CustomOrder `mailto:` fallback confirmation + one-click copy-to-clipboard
9. Connect social priority order (OnlyFans #1, balanced 2x2 desktop grid) + Contact Formspree 200/500 & `mailto:` copy
10. Connect Newsletter Mailchimp + WelcomeGift persistence past 5s (`page.clock.fast_forward(6000)`) + failure error alert
11. `#mobile-menu` AND Gallery Lightbox keyboard Escape + Tab/Shift+Tab focus traps + return focus + body scroll lock
12. Footer bottom-anchored on short desktop pages (`/privacy`, empty `/gallery`) + present on Checkout & CustomOrder + SPA legal navigation
13. Manual clipboard failure fallback across Checkout, CustomOrder, and Connect on Chromium & WebKit
14. Direct /privacy, /terms, /2257 AgeGate bypass + Plausible <Analytics /> gated pre-confirmation + live `netlify.toml` CSP (`script-src`/`connect-src`) + SPA dedup & malformed-domain guard
"""

from __future__ import annotations

import re
import unittest
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import Route, expect

from tests.e2e import REPO_ROOT
from tests.e2e.audits import audit_wcag_aa_contrast, get_netlify_global_headers
from tests.e2e.harness import get_runtime
from tests.e2e.helpers import (
    COPIED_TEXT_RE,
    assert_focus_trapped_in_dialog,
    find_boundaries_field,
    find_copy_button,
    find_gear_chip_buttons,
    find_service_cta,
    goto_route,
    pass_age_gate,
    wait_for_animations_settled,
    wait_raf,
)
from tests.e2e.mocks import (
    FormspreeMock,
    GA4Mock,
    MailchimpMock,
    PaymentRedirectMock,
    PlausibleMock,
    install_csp_header_injector,
    install_site_content_override,
)


class TestTier3PairwiseCombinations(unittest.TestCase):
    """Cross-feature pairwise verification suite (14 tests)."""

    def test_01_deep_link_through_age_gate_and_reload_persistence(self) -> None:
        rt = get_runtime()
        cases = [
            ("/services", r"Work with me"),
            ("/checkout/photography", r"Photography Session"),
            ("/faq", r"^FAQ$"),
        ]
        for path, h1_re in cases:
            with self.subTest(deep_link=path):
                with rt.new_context(age_verified=False) as s:
                    goto_route(s.page, rt.preview_url, path)
                    expect(s.page.get_by_role("dialog")).to_be_visible()
                    pass_age_gate(s.page)
                    expect(s.page.get_by_role("heading", level=1, name=re.compile(h1_re, re.I))).to_be_visible()
                    self.assertTrue(s.page.url.rstrip("/").endswith(path))

                    # Reload must persist 18+ verification and stay directly on the deep link.
                    s.page.reload(wait_until="domcontentloaded")
                    expect(s.page.get_by_role("heading", level=1, name=re.compile(h1_re, re.I))).to_be_visible()
                    expect(s.page.get_by_role("dialog")).to_have_count(0)
                    s.assert_no_runtime_errors()

    def test_02_legal_bypass_and_ga4_analytics_gated_by_age_gate(self) -> None:
        rt = get_runtime()
        with rt.new_context(age_verified=False) as s:
            install_site_content_override(s.page, {"integrations": {"gaMeasurementId": "G-TEST123456"}})
            ga = GA4Mock().install(s.page)

            # Visiting legal routes directly bypasses AgeGate AND does not fire GA4 pre-gate.
            for path in ("/privacy", "/terms", "/2257"):
                goto_route(s.page, rt.dev_url, path)
                expect(s.page.get_by_role("dialog")).to_have_count(0)
                wait_raf(s.page, 3)
            self.assertEqual(ga.requests, [], f"GA4 fired on legal bypass routes before 18+ confirmation: {ga.requests}")

            # Visiting gated `/` before confirming MUST NOT fire GA4.
            goto_route(s.page, rt.dev_url, "/")
            expect(s.page.get_by_role("dialog")).to_be_visible()
            wait_raf(s.page, 4)
            self.assertEqual(ga.requests, [], f"GA4 fired BEFORE AgeGate confirmation: {ga.requests}")
            has_gtag_script_before = s.page.locator('script[src*="googletagmanager.com/gtag/js"]').count()
            self.assertEqual(has_gtag_script_before, 0, "GA4 script tag injected before AgeGate confirmation")

            # Confirming AgeGate mounts <Analytics /> and loads GA4.
            pass_age_gate(s.page)
            s.page.wait_for_function("() => Boolean(window.__rsGtagScriptLoaded)", timeout=8000)
            self.assertTrue(
                any("G-TEST123456" in u for u in ga.requests),
                f"Expected GA4 request after AgeGate confirmation, saw: {ga.requests}",
            )
            s.assert_no_runtime_errors()

    def _open_mobile_menu_preserving_sticky_cta(self, page) -> tuple[float, float]:
        """Scroll >1200px, wait for StickyBookCTA inside div.fixed to finish sliding into
        the viewport, tap Toggle menu via mouse coordinates (avoiding Playwright scroll reset),
        and assert StickyBookCTA stays mounted with scrollY > 600 while #mobile-menu is open.
        """
        vp = page.viewport_size or {"width": 390, "height": 844}
        vp_w = float(vp["width"])
        vp_h = float(vp["height"])

        page.evaluate("() => window.scrollTo({ top: 1200, behavior: 'instant' })")
        sticky_btn = page.locator("div.fixed").get_by_role("link", name=re.compile(r"See services", re.I))
        expect(sticky_btn).to_be_visible()

        # Wait for Framer Motion slide-up animation (y: 80 -> 0) to settle inside viewport.
        settled_box = None
        prev_y: float | None = None
        for _ in range(35):
            wait_raf(page, 2)
            box = sticky_btn.bounding_box()
            if box is None:
                continue
            in_view = box["y"] >= 0.0 and (box["y"] + box["height"]) <= vp_h + 1.0
            if in_view and prev_y is not None and abs(box["y"] - prev_y) <= 0.5:
                settled_box = box
                break
            prev_y = box["y"]

        self.assertIsNotNone(settled_box, "StickyBookCTA never settled inside the mobile viewport after scrolling")
        assert settled_box is not None
        cx = settled_box["x"] + settled_box["width"] / 2.0
        cy = settled_box["y"] + settled_box["height"] / 2.0
        self.assertTrue(0.0 <= cx <= vp_w and 0.0 <= cy <= vp_h, f"StickyBookCTA center off-screen: ({cx}, {cy})")

        # Tap Toggle menu by viewport coordinates so Playwright does NOT call scrollIntoViewIfNeeded
        # (which would scroll window.scrollY back below 600 and silently unmount StickyBookCTA!).
        toggle = page.get_by_role("button", name=re.compile(r"Toggle menu", re.I))
        toggle_box = toggle.bounding_box()
        self.assertIsNotNone(toggle_box, "Toggle menu button bounding box unavailable")
        assert toggle_box is not None
        tx = toggle_box["x"] + toggle_box["width"] / 2.0
        ty = toggle_box["y"] + toggle_box["height"] / 2.0
        page.mouse.click(tx, ty)

        drawer = page.locator("#mobile-menu")
        expect(drawer).to_be_visible()
        wait_raf(page, 4)

        # Anti-false-pass guard: StickyBookCTA MUST still be mounted at scrollY > 600 behind the drawer!
        scroll_y = page.evaluate("() => window.scrollY")
        self.assertGreater(scroll_y, 600, f"Opening #mobile-menu reset scrollY to {scroll_y} (<= 600)")
        self.assertGreaterEqual(
            sticky_btn.count(),
            1,
            "StickyBookCTA unmounted while #mobile-menu was open; cannot verify stacking order",
        )
        return cx, cy

    def test_03_home_sticky_cta_below_mobile_menu_element_from_point(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 390, "height": 844}) as s:
            goto_route(s.page, rt.preview_url, "/")
            self.assertEqual(
                s.page.locator("main div[tabindex='0']").count(),
                0,
                "Unexpected focusable div[tabindex='0'] wrapper inside / main",
            )
            cx, cy = self._open_mobile_menu_preserving_sticky_cta(s.page)

            hit = s.page.evaluate(
                """({ x, y }) => {
                    const el = document.elementFromPoint(x, y);
                    if (!el) return { found: false };
                    return {
                        found: true,
                        inDrawer: Boolean(el.closest("#mobile-menu")),
                        buttonText: el.closest("a, button") ? el.closest("a, button").innerText.trim() : "",
                        tag: el.tagName.toLowerCase(),
                    };
                }""",
                {"x": cx, "y": cy},
            )
            self.assertTrue(hit.get("inDrawer"), f"StickyBookCTA painted above #mobile-menu on Home: {hit}")
            self.assertNotEqual(hit.get("buttonText", "").lower(), "see services")
            s.assert_no_runtime_errors()

    def test_04_gallery_sticky_cta_below_mobile_menu_and_announcement_top_clearance(self) -> None:
        rt = get_runtime()
        many_photos = [
            {
                "id": i,
                "type": "photo",
                "aspect": "aspect-[3/4]",
                "src": "/bg.webp" if i % 2 else "/og.png",
                "alt": f"Rubber editorial {i}",
            }
            for i in range(1, 9)
        ]
        with rt.new_context(viewport={"width": 390, "height": 844}) as s:
            install_site_content_override(
                s.page,
                {
                    "galleryItems": many_photos,
                    "announcement": {
                        "message": "Studio slots now open for winter rubber shoots",
                        "linkText": "View services",
                        "linkHref": "/services",
                    },
                },
            )
            goto_route(s.page, rt.dev_url, "/gallery")
            cx, cy = self._open_mobile_menu_preserving_sticky_cta(s.page)

            # 1) elementFromPoint over StickyBookCTA hits #mobile-menu (NOT StickyBookCTA)
            hit = s.page.evaluate(
                """({ x, y }) => {
                    const el = document.elementFromPoint(x, y);
                    if (!el) return { found: false };
                    return {
                        found: true,
                        inDrawer: Boolean(el.closest("#mobile-menu")),
                        buttonText: el.closest("a, button") ? el.closest("a, button").innerText.trim() : "",
                        tag: el.tagName.toLowerCase(),
                    };
                }""",
                {"x": cx, "y": cy},
            )
            self.assertTrue(hit.get("inDrawer"), f"StickyBookCTA painted above #mobile-menu on populated /gallery: {hit}")
            self.assertNotEqual(hit.get("buttonText", "").lower(), "see services")

            # 2) First interactive item inside #mobile-menu clears <nav> + AnnouncementBanner bottom
            clearance = s.page.evaluate(
                """() => {
                    const nav = document.querySelector("nav");
                    const drawer = document.querySelector("#mobile-menu");
                    const firstLink = drawer ? drawer.querySelector("a, button") : null;
                    if (!nav || !firstLink) return null;
                    return {
                        navBottom: nav.getBoundingClientRect().bottom,
                        firstTop: firstLink.getBoundingClientRect().top,
                    };
                }"""
            )
            self.assertIsNotNone(clearance)
            assert clearance is not None
            self.assertGreaterEqual(
                clearance["firstTop"],
                clearance["navBottom"] - 1.5,
                f"First #mobile-menu item clipped under <nav>+AnnouncementBanner: {clearance}",
            )
            s.assert_no_runtime_errors()

    def test_05_services_to_checkout_scroll_reset_edit_and_mailto_copy(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 390, "height": 844}) as s:
            goto_route(s.page, rt.preview_url, "/services")
            find_service_cta(s.page, re.compile(r"Photography", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/checkout/photography/?$"))
            expect(s.page.locator("#checkout-name")).to_be_visible()
            self.assertEqual(
                s.page.locator("main div[tabindex='0']").count(),
                0,
                "Unexpected focusable div[tabindex='0'] wrapper on /checkout Step 1",
            )

            s.page.locator("#checkout-name").fill("Cole Latex")
            s.page.locator("#checkout-email").fill("cole@example.com")
            s.page.locator("#checkout-details").fill("Full catsuit editorial with dramatic rim light.")
            # Scroll down well past top before advancing Step 1 -> Step 2
            s.page.evaluate("() => window.scrollTo({ top: 350, behavior: 'instant' })")
            s.page.get_by_role("button", name=re.compile(r"Review inquiry", re.I)).click()
            expect(s.page.get_by_role("button", name=re.compile(r"Edit details", re.I))).to_be_visible()
            self.assertEqual(
                s.page.locator("main div[tabindex='0']").count(),
                0,
                "Unexpected focusable div[tabindex='0'] wrapper on /checkout Step 2",
            )
            wait_raf(s.page, 3)

            scroll_y = s.page.evaluate("() => window.scrollY")
            self.assertLessEqual(scroll_y, 20, f"Checkout Step 1 -> Step 2 did not reset scrollY to top: {scroll_y}")

            # Edit back preserves all values
            s.page.get_by_role("button", name=re.compile(r"Edit details", re.I)).click()
            expect(s.page.locator("#checkout-name")).to_have_value("Cole Latex")
            expect(s.page.locator("#checkout-email")).to_have_value("cole@example.com")
            expect(s.page.locator("#checkout-details")).to_have_value("Full catsuit editorial with dramatic rim light.")

            # Proceed again & trigger mailto fallback + copy
            s.page.get_by_role("button", name=re.compile(r"Review inquiry", re.I)).click()
            s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()
            copy_btn = find_copy_button(s.page)
            expect(copy_btn).to_be_visible()
            copy_btn.click()
            writes = s.clipboard_writes()
            self.assertTrue(len(writes) >= 1)
            self.assertIn("rubbersuccubusbiz@gmail.com", writes[-1].lower())
            self.assertIn("Cole Latex", writes[-1])
            expect(s.page.get_by_text(COPIED_TEXT_RE).first).to_be_visible()

    def test_06_services_to_checkout_stripe_vs_non_stripe_redirects(self) -> None:
        rt = get_runtime()
        # Stripe URL appends prefilled_email
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {"integrations": {"stripePaymentLinks": {"videography": "https://buy.stripe.com/test_vid"}}},
            )
            pay = PaymentRedirectMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/services")
            find_service_cta(s.page, re.compile(r"Videography", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/checkout/videography/?$"))
            s.page.locator("#checkout-name").fill("Max Shine")
            s.page.locator("#checkout-email").fill("max@example.com")
            s.page.get_by_role("button", name=re.compile(r"Continue to payment|Review", re.I)).click()
            expect(s.page.get_by_role("button", name=re.compile(r"Edit details", re.I))).to_be_visible()
            with s.page.expect_navigation(url=re.compile(r"buy\.stripe\.com")):
                s.page.get_by_role("button", name=re.compile(r"Continue to payment|Pay", re.I)).click()
            self.assertEqual(parse_qs(urlparse(pay.urls[-1]).query).get("prefilled_email"), ["max@example.com"])

        # Non-Stripe URL omits prefilled_email and Stripe copy
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {"integrations": {"stripePaymentLinks": {"videography": "https://pay.adultprocessor.example/vid"}}},
            )
            pay = PaymentRedirectMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/services")
            find_service_cta(s.page, re.compile(r"Videography", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/checkout/videography/?$"))
            s.page.locator("#checkout-name").fill("Max Shine")
            s.page.locator("#checkout-email").fill("max@example.com")
            s.page.get_by_role("button", name=re.compile(r"Continue to payment|Review", re.I)).click()
            expect(s.page.get_by_role("button", name=re.compile(r"Edit details", re.I))).to_be_visible()
            self.assertNotRegex(s.page.locator("main").inner_text(), re.compile(r"\bStripe\b", re.I))
            with s.page.expect_navigation(url=re.compile(r"pay\.adultprocessor\.example")):
                s.page.get_by_role("button", name=re.compile(r"Continue to payment|Pay", re.I)).click()
            self.assertNotIn("prefilled_email", parse_qs(urlparse(pay.urls[-1]).query))

    def test_07_services_to_custom_order_steps_scroll_reset_gear_boundaries_formspree(self) -> None:
        rt = get_runtime()
        # 200 OK path with scroll resets
        with rt.new_context(viewport={"width": 390, "height": 844}) as s:
            install_site_content_override(s.page, {"integrations": {"formspreeFormId": "xpair_co"}})
            fs = FormspreeMock(status=200).install(s.page)
            goto_route(s.page, rt.dev_url, "/services")
            find_service_cta(s.page, re.compile(r"custom order|Tell me your idea", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/custom-order/?$"))

            s.page.get_by_role("button", name=re.compile(r"Video", re.I)).first.click()
            s.page.get_by_role("button", name=re.compile(r"^Shiny$", re.I)).click()
            gear = find_gear_chip_buttons(s.page)
            self.assertGreaterEqual(len(gear), 1)
            chosen_gear = gear[0]["label"]
            s.page.locator("main button[aria-pressed]").filter(has_text=re.compile(re.escape(chosen_gear), re.I)).first.click()

            s.page.evaluate("() => window.scrollTo({ top: 450, behavior: 'instant' })")
            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()
            expect(s.page.locator("#order-brief")).to_be_visible()
            wait_raf(s.page, 3)
            self.assertLessEqual(s.page.evaluate("() => window.scrollY"), 20, "CustomOrder Step 1->2 did not reset scroll")

            s.page.locator("#order-brief").fill("Mirror-polish heavy rubber studio clip with dramatic red lighting.")
            find_boundaries_field(s.page).fill("Masked only; solo scene; strict privacy.")
            s.page.locator("#order-budget").select_option("$250–$500")
            s.page.locator("#order-timeline").select_option("Within 2 weeks")

            s.page.evaluate("() => window.scrollTo({ top: 400, behavior: 'instant' })")
            s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()
            expect(s.page.locator("#order-name")).to_be_visible()
            wait_raf(s.page, 3)
            self.assertLessEqual(s.page.evaluate("() => window.scrollY"), 20, "CustomOrder Step 2->3 did not reset scroll")

            summary = s.page.locator("main").inner_text()
            self.assertIn(chosen_gear.lower(), summary.lower())

            s.page.locator("#order-name").fill("Dante Rubber")
            s.page.locator("#order-email").fill("dante@example.com")
            s.page.get_by_role("button", name=re.compile(r"Send my brief", re.I)).click()
            expect(s.page.get_by_text(re.compile(r"Brief received", re.I))).to_be_visible()
            self.assertEqual(len(fs.requests), 1)
            self.assertIn(chosen_gear.lower(), fs.requests[0]["payload"]["message"].lower())
            self.assertIn("Masked only", fs.requests[0]["payload"]["message"])
            s.assert_no_runtime_errors()

        # 500 error path + in-flight Formspree Back/Submit disabled regression check (CHAL-F1)
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"integrations": {"formspreeFormId": "xpair_co_500"}})
            fs_500 = FormspreeMock(status=500).install(s.page)
            held_post_routes: list[Route] = []
            hold_armed = True

            def _hold_first_post(route: Route) -> None:
                nonlocal hold_armed
                if hold_armed and route.request.method.upper() == "POST":
                    hold_armed = False
                    held_post_routes.append(route)
                    return
                route.fallback()

            s.page.route("https://formspree.io/f/*", _hold_first_post)
            goto_route(s.page, rt.dev_url, "/custom-order")
            s.page.get_by_role("button", name=re.compile(r"Photo Set", re.I)).first.click()
            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()
            s.page.locator("#order-brief").fill("Obsidian heavy latex studio set inquiry.")
            s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()
            s.page.locator("#order-name").fill("Dante Rubber")
            s.page.locator("#order-email").fill("dante@example.com")

            back_btn = s.page.get_by_role("button", name=re.compile(r"^Back$", re.I))
            send_btn = s.page.get_by_role("button", name=re.compile(r"Send my brief", re.I))
            expect(back_btn).to_be_enabled()
            expect(send_btn).to_be_enabled()

            try:
                with s.page.expect_request(
                    lambda req: "formspree.io/f/xpair_co_500" in req.url and req.method.upper() == "POST"
                ):
                    send_btn.click()

                for _ in range(60):
                    if held_post_routes:
                        break
                    wait_raf(s.page, 1)
                self.assertEqual(
                    len(held_post_routes),
                    1,
                    "Expected in-flight Formspree POST to be held before asserting disabled controls",
                )

                # While Formspree POST is in flight, both Submit and Step 3 Back MUST be disabled.
                sending_btn = s.page.get_by_role("button", name=re.compile(r"Sending", re.I))
                expect(sending_btn).to_be_visible()
                expect(sending_btn).to_be_disabled()
                expect(back_btn).to_be_disabled()
                expect(s.page.get_by_text(re.compile(r"Something went wrong", re.I))).to_have_count(0)

                # CHAL-F2: No focusable div[tabindex="0"] ghost wrapper around disabled controls while sending.
                self.assertEqual(
                    s.page.locator("main div[tabindex='0']").count(),
                    0,
                    "Unexpected focusable div[tabindex='0'] wrapper on /custom-order while sending",
                )
                s.page.locator("#order-email").focus()
                s.page.keyboard.press("Tab")
                in_flight_active = s.page.evaluate(
                    """() => {
                        const el = document.activeElement;
                        if (!el) return null;
                        return {
                            tag: el.tagName.toUpperCase(),
                            tabIndexAttr: el.getAttribute("tabindex"),
                            text: (el.innerText || el.textContent || "").trim(),
                            containsDisabledBtn: Boolean(el.querySelector && el.querySelector("button:disabled")),
                            isDisabledBtn: el.tagName.toUpperCase() === "BUTTON" && Boolean(el.disabled),
                        };
                    }"""
                )
                self.assertIsNotNone(in_flight_active)
                assert in_flight_active is not None
                self.assertFalse(
                    in_flight_active["tag"] == "DIV" and in_flight_active["tabIndexAttr"] is not None,
                    f"Tab from #order-email while sending landed on a focusable DIV wrapper: {in_flight_active}",
                )
                self.assertFalse(
                    in_flight_active["containsDisabledBtn"] or in_flight_active["isDisabledBtn"],
                    f"Tab from #order-email while sending landed on or wrapped a disabled button: {in_flight_active}",
                )
                self.assertNotRegex(
                    in_flight_active["text"],
                    re.compile(r"^(Back|Sending\.\.\.)$", re.I),
                    f"Tab from #order-email while sending landed on disabled Back/Sending control: {in_flight_active}",
                )
            finally:
                while held_post_routes:
                    held_post_routes.pop(0).fallback()
                s.page.unroute("https://formspree.io/f/*", _hold_first_post)

            expect(s.page.get_by_text(re.compile(r"Something went wrong", re.I))).to_be_visible()
            self.assertEqual(len(fs_500.requests), 1)

            # Once the 500 settles, Back re-enables and returns cleanly to Step 2 while clearing the error.
            expect(back_btn).to_be_enabled()
            expect(send_btn).to_be_enabled()

            # CHAL-F2: Single Tab from #order-email -> Back -> Send my brief (<button type="submit">) with zero ghost div stop.
            self.assertEqual(
                s.page.locator("main div[tabindex='0']").count(),
                0,
                "Unexpected focusable div[tabindex='0'] wrapper on /custom-order after 500 settlement",
            )
            s.page.locator("#order-email").focus()
            s.page.keyboard.press("Tab")
            tab1 = s.page.evaluate(
                """() => {
                    const el = document.activeElement;
                    return el
                        ? {
                              tag: el.tagName.toUpperCase(),
                              type: el.getAttribute("type"),
                              text: (el.innerText || el.textContent || "").trim(),
                          }
                        : null;
                }"""
            )
            self.assertIsNotNone(tab1)
            assert tab1 is not None
            self.assertEqual(tab1["tag"], "BUTTON", f"Tab 1 from #order-email did not focus Back button: {tab1}")
            self.assertRegex(tab1["text"], re.compile(r"^Back$", re.I), f"Tab 1 focused wrong control: {tab1}")

            s.page.keyboard.press("Tab")
            tab2 = s.page.evaluate(
                """() => {
                    const el = document.activeElement;
                    return el
                        ? {
                              tag: el.tagName.toUpperCase(),
                              type: el.getAttribute("type"),
                              text: (el.innerText || el.textContent || "").trim(),
                          }
                        : null;
                }"""
            )
            self.assertIsNotNone(tab2)
            assert tab2 is not None
            self.assertEqual(
                tab2["tag"],
                "BUTTON",
                f"Tab 2 from #order-email did not focus submit button directly (phantom div wrapper?): {tab2}",
            )
            self.assertEqual(tab2["type"], "submit", f"Tab 2 did not focus <button type='submit'>: {tab2}")
            self.assertRegex(tab2["text"], re.compile(r"Send my brief", re.I), f"Tab 2 focused unexpected button: {tab2}")

            back_btn.click()
            expect(s.page.locator("#order-brief")).to_be_visible()
            s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()
            expect(s.page.locator("#order-name")).to_be_visible()
            expect(s.page.get_by_text(re.compile(r"Something went wrong", re.I))).to_have_count(0)
            self.assertEqual(s.page_errors, [])
            unexpected_console = [e for e in s.console_errors if "status of 500" not in e]
            self.assertEqual(unexpected_console, [], f"Unexpected console errors: {unexpected_console}")

    def test_08_services_to_custom_order_mailto_confirmation_and_copy(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/services")
            find_service_cta(s.page, re.compile(r"custom order|Tell me your idea", re.I)).click()
            s.page.get_by_role("button", name=re.compile(r"Photo Set", re.I)).first.click()
            gear = find_gear_chip_buttons(s.page)
            self.assertGreaterEqual(len(gear), 1)
            chosen = gear[0]["label"]
            s.page.locator("main button[aria-pressed]").filter(has_text=re.compile(re.escape(chosen), re.I)).first.click()
            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()
            expect(s.page.locator("#order-brief")).to_be_visible()
            s.page.locator("#order-brief").fill("Heavy rubber portrait session with moody garnet accents.")
            find_boundaries_field(s.page).fill("No face reveal; solo latex only.")
            s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()
            expect(s.page.locator("#order-name")).to_be_visible()
            s.page.locator("#order-name").fill("Julian Shine")
            s.page.locator("#order-email").fill("julian@example.com")
            s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()

            copy_btn = find_copy_button(s.page)
            expect(copy_btn).to_be_visible()
            copy_btn.click()
            writes = s.clipboard_writes()
            self.assertTrue(len(writes) >= 1)
            self.assertIn("rubbersuccubusbiz@gmail.com", writes[-1].lower())
            self.assertIn(chosen.lower(), writes[-1].lower())
            self.assertIn("No face reveal", writes[-1])
            expect(s.page.get_by_text(COPIED_TEXT_RE).first).to_be_visible()

    def test_09_connect_priority_2x2_desktop_grid_and_contact_formspree_and_mailto_copy(self) -> None:
        rt = get_runtime()
        # Priority order + balanced 2x2 desktop grid at 1440x900 + mailto copy
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/connect")
            wait_for_animations_settled(s.page)
            self.assertEqual(
                s.page.locator("main div[tabindex='0']").count(),
                0,
                "Unexpected focusable div[tabindex='0'] wrapper inside /connect main",
            )
            cards = s.page.evaluate(
                r"""() => {
                    const anchors = Array.from(document.querySelectorAll('main a[target="_blank"]'))
                        .filter((a) => !a.closest("footer"))
                        .filter((a) => /onlyfans|justfor\.fans|x\.com|linktr\.ee/i.test(a.getAttribute("href") || ""));
                    return anchors.map((a) => {
                        const r = a.getBoundingClientRect();
                        return { text: (a.innerText || "").trim(), x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width) };
                    });
                }"""
            )
            self.assertEqual(len(cards), 4, f"Expected 4 social cards on /connect, saw {cards}")
            self.assertRegex(cards[0]["text"], re.compile(r"OnlyFans", re.I))
            self.assertRegex(cards[1]["text"], re.compile(r"JustFor\.Fans", re.I))
            # Balanced 2x2 grid: cards 0 & 1 share row 1, cards 2 & 3 share row 2 (NO 3+1 orphan row!)
            self.assertLessEqual(abs(cards[0]["y"] - cards[1]["y"]), 6, f"Cards 0 & 1 not on same row: {cards}")
            self.assertLessEqual(abs(cards[2]["y"] - cards[3]["y"]), 6, f"Cards 2 & 3 not on same row: {cards}")
            self.assertGreater(cards[2]["y"], cards[0]["y"] + 40, f"Cards not arranged in 2 rows: {cards}")

            # mailto fallback copy
            s.page.locator("#contact-name").fill("Leo Gloss")
            s.page.locator("#contact-email").fill("leo@example.com")
            s.page.locator("#contact-subject").fill("Press shoot")
            s.page.locator("#contact-message").fill("Interested in editorial latex stills for zine.")
            s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()
            copy_btn = find_copy_button(s.page)
            expect(copy_btn).to_be_visible()
            copy_btn.click()
            self.assertIn("Press shoot", s.clipboard_writes()[-1])

        # Formspree 200 & 500
        for code, expected_re in ((200, r"Message sent"), (500, r"Something went wrong")):
            with self.subTest(formspree_status=code):
                with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
                    install_site_content_override(s.page, {"integrations": {"formspreeFormId": f"xcon_{code}"}})
                    FormspreeMock(status=code).install(s.page)
                    goto_route(s.page, rt.dev_url, "/connect")
                    s.page.locator("#contact-name").fill("Leo Gloss")
                    s.page.locator("#contact-email").fill("leo@example.com")
                    s.page.locator("#contact-subject").fill("Studio inquiry")
                    s.page.locator("#contact-message").fill("Booking inquiry for a custom rubber session.")
                    s.page.get_by_role("button", name=re.compile(r"Send message", re.I)).click()
                    expect(s.page.get_by_text(re.compile(expected_re, re.I))).to_be_visible()

    def test_10_connect_newsletter_welcome_gift_persists_past_5s_and_error_state(self) -> None:
        rt = get_runtime()
        mc_url = "https://example.us1.list-manage.com/subscribe/post?u=abc&id=def"
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            s.page.clock.install()
            install_site_content_override(
                s.page,
                {
                    "integrations": {"mailchimpActionUrl": mc_url},
                    "welcomeGift": {
                        "url": "https://example.com/secret-rubber-gift-persist",
                        "label": "Free Teaser Set",
                        "blurb": "Five exclusive gloss shots.",
                    },
                },
            )
            MailchimpMock(status=200).install(s.page)
            goto_route(s.page, rt.dev_url, "/connect")
            self.assertEqual(
                s.page.locator("main div[tabindex='0']").count(),
                0,
                "Unexpected focusable div[tabindex='0'] wrapper inside /connect main with newsletter form",
            )

            nl_input = s.page.get_by_label(re.compile(r"Email address for newsletter", re.I))
            nl_input.scroll_into_view_if_needed()
            nl_input.fill("persist@example.com")
            s.page.get_by_role("button", name=re.compile(r"^Subscribe$", re.I)).click()

            gift_link = s.page.locator('a[href="https://example.com/secret-rubber-gift-persist"]')
            expect(gift_link).to_be_visible()

            # Advance fake clock past the legacy 5000ms auto-reset timer!
            s.page.clock.fast_forward(6500)
            expect(gift_link).to_be_visible()
            s.assert_no_runtime_errors()

        # Aborted newsletter submission surfaces visible error alert
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"integrations": {"mailchimpActionUrl": mc_url}})
            MailchimpMock(status="network_error").install(s.page)
            goto_route(s.page, rt.dev_url, "/connect")
            nl_input = s.page.get_by_label(re.compile(r"Email address for newsletter", re.I))
            nl_input.scroll_into_view_if_needed()
            nl_form = nl_input.locator("xpath=ancestor::form[1]")
            nl_input.fill("err@example.com")
            nl_form.get_by_role("button", name=re.compile(r"^Subscribe$", re.I)).click()
            expect(nl_form.get_by_role("alert")).to_be_visible()

    def test_11_mobile_drawer_and_gallery_lightbox_focus_traps_escape_and_return_focus(self) -> None:
        rt = get_runtime()
        # (a) Mobile drawer focus trap + Escape return focus to Toggle menu button
        with rt.new_context(viewport={"width": 390, "height": 844}) as s:
            goto_route(s.page, rt.preview_url, "/")
            toggle = s.page.get_by_role("button", name=re.compile(r"Toggle menu", re.I))
            toggle.click()
            expect(s.page.locator("#mobile-menu")).to_be_visible()
            wait_raf(s.page, 3)

            assert_focus_trapped_in_dialog(s.page, "#mobile-menu", steps=10)
            s.page.keyboard.press("Escape")
            expect(s.page.locator("#mobile-menu")).to_be_hidden()
            returned_to_toggle = toggle.evaluate("(el) => document.activeElement === el")
            self.assertTrue(returned_to_toggle, "Closing #mobile-menu with Escape did not return focus to Toggle menu button")
            s.assert_no_runtime_errors()

        # (b) Populated Gallery Lightbox focus trap + Arrow scroll lock + Escape return focus to photo button
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "galleryItems": [
                        {"id": 1, "type": "photo", "aspect": "aspect-[3/4]", "src": "/bg.webp", "alt": "Focus Trap Shot 1"},
                        {"id": 2, "type": "photo", "aspect": "aspect-square", "src": "/og.png", "alt": "Focus Trap Shot 2"},
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/gallery")
            photo_btn = s.page.get_by_role("button", name=re.compile(r"View Focus Trap Shot 1", re.I))
            photo_btn.click()
            dialog = s.page.locator('[role="dialog"]').first
            expect(dialog).to_be_visible()
            wait_raf(s.page, 3)

            assert_focus_trapped_in_dialog(s.page, '[role="dialog"]', steps=8)
            s.page.keyboard.press("ArrowRight")
            expect(dialog.get_by_text("2 / 2")).to_be_visible()
            self.assertEqual(s.page.evaluate("() => document.body.style.overflow"), "hidden")

            s.page.keyboard.press("Escape")
            expect(dialog).to_be_hidden()
            returned_to_photo = photo_btn.evaluate("(el) => document.activeElement === el")
            self.assertTrue(returned_to_photo, "Closing Gallery Lightbox with Escape did not return focus to triggering photo button")
            s.assert_no_runtime_errors()

    def test_12_footer_anchored_bottom_short_pages_and_present_on_funnels(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce") as s:
            # Anchored to bottom of 900px viewport on short pages (/privacy, empty /gallery)
            for path in ("/privacy", "/gallery"):
                with self.subTest(short_page=path):
                    goto_route(s.page, rt.preview_url, path)
                    footer = s.page.locator("footer")
                    expect(footer).to_be_visible()
                    box = footer.bounding_box()
                    self.assertIsNotNone(box)
                    assert box is not None
                    self.assertGreaterEqual(
                        box["y"] + box["height"],
                        896.0,
                        f"Footer floating mid-page instead of bottom-anchored on {path}: {box}",
                    )

            # Present on both conversion funnel routes (/checkout/photography, /custom-order)
            for funnel_path in ("/checkout/photography", "/custom-order"):
                with self.subTest(funnel_page=funnel_path):
                    goto_route(s.page, rt.preview_url, funnel_path)
                    footer = s.page.locator("footer")
                    footer.scroll_into_view_if_needed()
                    expect(footer).to_be_visible()

            # Hover legal link in footer & verify WCAG contrast + SPA nav
            s.page.evaluate("() => { window.__footerSpa = 'ok'; }")
            privacy_link = s.page.locator("footer").get_by_role("link", name=re.compile(r"^Privacy$", re.I))
            privacy_link.hover()
            wait_for_animations_settled(s.page)
            contrast_viols = audit_wcag_aa_contrast(s.page)
            self.assertEqual(contrast_viols, [], f"Footer hover contrast issue: {contrast_viols[:5]}")
            privacy_link.click()
            expect(s.page).to_have_url(re.compile(r"/privacy/?$"))
            self.assertEqual(s.page.evaluate("() => window.__footerSpa"), "ok")
            s.assert_no_runtime_errors()

    def test_13_manual_clipboard_failure_fallback_across_checkout_custom_order_and_connect(self) -> None:
        rt = get_runtime()
        failing_clipboard_script = r"""
        (() => {
          const failingClipboard = {
            writeText: async () => {
              throw new DOMException("Clipboard denied", "NotAllowedError");
            },
          };
          try {
            Object.defineProperty(navigator, "clipboard", {
              value: failingClipboard,
              configurable: true,
              writable: true,
            });
          } catch {
            try {
              if (navigator.clipboard) {
                navigator.clipboard.writeText = failingClipboard.writeText;
              }
            } catch {}
          }
          document.execCommand = () => false;
        })();
        """

        for engine in ("chromium", "webkit"):
            with self.subTest(engine=engine):
                with rt.new_context(
                    viewport={"width": 360, "height": 800},
                    engine=engine,
                    install_clipboard_spy=False,
                ) as s:
                    s.context.add_init_script(failing_clipboard_script)

                    # 1. Checkout manual fallback
                    goto_route(s.page, rt.preview_url, "/checkout/photography")
                    s.page.locator("#checkout-name").fill("Fallback Client")
                    s.page.locator("#checkout-email").fill("fallback@example.com")
                    s.page.get_by_role("button", name=re.compile(r"Review inquiry", re.I)).click()
                    s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()
                    find_copy_button(s.page).click()
                    expect(s.page.get_by_role("alert").filter(has_text=re.compile(r"Clipboard access is unavailable", re.I))).to_be_visible()
                    ta = s.page.locator('main textarea[readonly]').first
                    expect(ta).to_be_visible()
                    self.assertIn("Fallback Client", ta.input_value())
                    ta.focus()
                    sel = ta.evaluate("(el) => ({ start: el.selectionStart, end: el.selectionEnd, len: el.value.length })")
                    self.assertEqual((sel["start"], sel["end"]), (0, sel["len"]))

                    # 2. CustomOrder manual fallback
                    goto_route(s.page, rt.preview_url, "/custom-order")
                    s.page.get_by_role("button", name=re.compile(r"Photo Set", re.I)).first.click()
                    s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()
                    s.page.locator("#order-brief").fill("Heavy rubber manual clipboard fallback test.")
                    s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()
                    s.page.locator("#order-name").fill("Fallback Order")
                    s.page.locator("#order-email").fill("fallback-co@example.com")
                    s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()
                    find_copy_button(s.page).click()
                    expect(s.page.get_by_role("alert").filter(has_text=re.compile(r"Clipboard access is unavailable", re.I))).to_be_visible()
                    ta_co = s.page.locator('main textarea[readonly]').first
                    expect(ta_co).to_be_visible()
                    self.assertIn("Fallback Order", ta_co.input_value())

                    # 3. Connect manual fallback
                    goto_route(s.page, rt.preview_url, "/connect")
                    s.page.locator("#contact-name").fill("Fallback Contact")
                    s.page.locator("#contact-email").fill("fallback-con@example.com")
                    s.page.locator("#contact-subject").fill("Manual copy test")
                    s.page.locator("#contact-message").fill("Checking manual clipboard fallback on Connect.")
                    s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()
                    find_copy_button(s.page).click()
                    expect(s.page.get_by_role("alert").filter(has_text=re.compile(r"Clipboard access is unavailable", re.I))).to_be_visible()
                    ta_con = s.page.locator('main textarea[readonly]').first
                    expect(ta_con).to_be_visible()
                    self.assertIn("Manual copy test", ta_con.input_value())
                    s.assert_no_runtime_errors()

    def test_14_legal_bypass_and_plausible_analytics_gated_by_age_gate_and_live_csp(self) -> None:
        rt = get_runtime()
        csp = get_netlify_global_headers(REPO_ROOT).get("Content-Security-Policy", "").strip()
        self.assertTrue(csp, "Missing Content-Security-Policy in netlify.toml")

        dev_url = rt.dev_url
        dev_port = urlparse(dev_url).port
        self.assertIsNotNone(dev_port, f"Unable to parse port from dev_url={dev_url!r}")
        assert dev_port is not None

        # (a) Valid plausibleDomain under live unmodified netlify.toml CSP
        with rt.new_context(age_verified=False, collect_csp_violations=True) as s:
            install_csp_header_injector(s.page, csp, externalize_vite_react_refresh_port=dev_port)
            install_site_content_override(
                s.page, {"integrations": {"plausibleDomain": "rubbersuccubus.com"}}
            )
            plausible = PlausibleMock().install(s.page)

            # Legal bypass routes pre-confirmation: no dialog, no Plausible script/events, 0 CSP violations
            for path in ("/privacy", "/terms", "/2257"):
                goto_route(s.page, dev_url, path)
                expect(s.page.get_by_role("dialog")).to_have_count(0)
                wait_raf(s.page, 3)
                self.assertEqual(
                    s.page.locator('script[data-plausible-analytics="true"]').count(),
                    0,
                    f"Plausible script injected on pre-gate legal route {path}",
                )
                self.assertEqual(
                    s.page.locator('script[src*="plausible.io"]').count(),
                    0,
                    f"Plausible src script injected on pre-gate legal route {path}",
                )
                self.assertEqual(s.csp_violations(), [], f"CSP violations on {path}: {s.csp_violations()}")

            self.assertEqual(plausible.requests, [], f"Plausible fired on legal bypass routes: {plausible.requests}")
            self.assertEqual(plausible.script_requests, [])
            self.assertEqual(plausible.event_requests, [])

            # Gated '/' pre-confirmation: dialog visible, 0 Plausible script/requests, 0 CSP violations
            goto_route(s.page, dev_url, "/")
            expect(s.page.get_by_role("dialog")).to_be_visible()
            wait_raf(s.page, 4)
            self.assertEqual(s.page.locator('script[data-plausible-analytics="true"]').count(), 0)
            self.assertEqual(s.page.locator('script[src*="plausible.io"]').count(), 0)
            self.assertEqual(plausible.requests, [], f"Plausible fired BEFORE AgeGate confirmation: {plausible.requests}")
            self.assertEqual(s.csp_violations(), [], f"CSP violations on pre-gate /: {s.csp_violations()}")

            # Post-18+ confirmation: script + /api/event beacon fire cleanly with 0 CSP violations
            pass_age_gate(s.page)
            s.page.wait_for_function(
                "() => Boolean(window.__rsPlausibleScriptLoaded && window.__rsPlausibleEventOk)",
                timeout=8000,
            )
            script_meta = s.page.evaluate(
                """() => {
                    const els = Array.from(document.querySelectorAll('script[data-plausible-analytics="true"]'));
                    const first = els[0] || null;
                    return {
                        count: els.length,
                        src: first ? first.getAttribute("src") : null,
                        defer: first ? Boolean(first.defer) : false,
                        dataDomain: first ? first.getAttribute("data-domain") : null,
                        marker: first ? first.getAttribute("data-plausible-analytics") : null,
                    };
                }"""
            )
            self.assertEqual(script_meta["count"], 1, f"Expected 1 Plausible script tag: {script_meta}")
            self.assertEqual(script_meta["src"], "https://plausible.io/js/script.js")
            self.assertTrue(script_meta["defer"], f"Plausible script must set defer=true: {script_meta}")
            self.assertEqual(script_meta["dataDomain"], "rubbersuccubus.com")
            self.assertEqual(script_meta["marker"], "true")

            self.assertEqual(plausible.script_requests, ["https://plausible.io/js/script.js"])
            self.assertEqual(len(plausible.event_requests), 1, f"Expected 1 Plausible event beacon: {plausible.event_requests}")
            self.assertEqual(plausible.event_requests[0]["method"], "POST")
            self.assertEqual(plausible.event_requests[0]["url"], "https://plausible.io/api/event")
            self.assertEqual(plausible.event_requests[0]["payload"]["d"], "rubbersuccubus.com")
            self.assertEqual(plausible.event_requests[0]["payload"]["n"], "pageview")
            self.assertEqual(
                s.csp_violations(),
                [],
                f"Live netlify.toml CSP violated during Plausible script/event execution: {s.csp_violations()}",
            )

            # SPA navigation deduplication: navigating to /services keeps exactly 1 script tag & 1 script load
            s.page.locator("nav").get_by_role("link", name=re.compile(r"^Services$", re.I)).first.click()
            expect(s.page).to_have_url(re.compile(r"/services/?$"))
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Work with me", re.I))).to_be_visible()
            wait_raf(s.page, 3)
            self.assertEqual(s.page.locator('script[data-plausible-analytics="true"]').count(), 1)
            self.assertEqual(len(plausible.script_requests), 1)
            self.assertEqual(s.csp_violations(), [])
            s.assert_no_runtime_errors()

        # (b) Malformed plausibleDomain is suppressed even after 18+ confirmation
        with rt.new_context(age_verified=True) as s:
            install_site_content_override(
                s.page, {"integrations": {"plausibleDomain": "https://rubbersuccubus.com/bad"}}
            )
            plausible_bad = PlausibleMock().install(s.page)
            goto_route(s.page, dev_url, "/")
            wait_raf(s.page, 4)
            self.assertEqual(s.page.locator('script[data-plausible-analytics="true"]').count(), 0)
            self.assertEqual(plausible_bad.requests, [], f"Malformed plausibleDomain fired requests: {plausible_bad.requests}")
            s.assert_no_runtime_errors()


if __name__ == "__main__":
    unittest.main()
