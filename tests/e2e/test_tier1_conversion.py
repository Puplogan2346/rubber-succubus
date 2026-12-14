"""Tier 1 — Conversion Feature Coverage: Services Catalog, Checkout Flow, Custom Order Wizard.

Covers Feature Areas 4–6 with >= 5 distinct genuine tests per area (16 tests total).
"""

from __future__ import annotations

import re
import unittest
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect

from tests.e2e.audits import audit_headings_and_landmarks
from tests.e2e.harness import get_runtime
from tests.e2e.helpers import (
    COPIED_TEXT_RE,
    WAITLIST_CLOSED_CTA_RE,
    find_boundaries_field,
    find_copy_button,
    find_gear_chip_buttons,
    find_service_cta,
    goto_route,
)
from tests.e2e.mocks import (
    FormspreeMock,
    PaymentRedirectMock,
    install_site_content_override,
    load_base_site_content,
)


class TestTier1ServicesCatalog(unittest.TestCase):
    """Feature Area 4: Services Catalog (5 tests)."""

    def test_01_services_renders_all_four_services_with_includes_and_pricing(self) -> None:
        rt = get_runtime()
        base = load_base_site_content()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/services")
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Work with me", re.I))).to_be_visible()
            body_text = s.page.locator("main").inner_text()
            for svc in base["services"]:
                expect(
                    s.page.get_by_role("heading", name=re.compile(rf"^{re.escape(svc['title'])}$", re.I))
                ).to_be_visible()
                if svc.get("audience"):
                    self.assertIn(svc["audience"].lower(), body_text.lower())
                self.assertIn(svc["price"], body_text)
                for bullet in svc["includes"]:
                    self.assertIn(bullet, body_text)
            expect(
                s.page.get_by_role("heading", level=2, name=re.compile(r"What I shoot & hard limits", re.I))
            ).to_be_visible()
            self.assertNotIn("tiktok", body_text.lower(), "Unexpected anti-fetish TikTok reference on /services")
            s.assert_no_runtime_errors()

    def test_02_services_standard_cards_route_to_checkout(self) -> None:
        rt = get_runtime()
        routes = [
            ("Photography", "/checkout/photography", "Photography Session"),
            ("Videography", "/checkout/videography", "Videography Package"),
            ("Social Media Content", "/checkout/social-content", "Social Media Content"),
        ]
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            for title, expected_path, expected_h1 in routes:
                with self.subTest(service=title):
                    goto_route(s.page, rt.preview_url, "/services")
                    cta = find_service_cta(s.page, re.compile(re.escape(title), re.I))
                    expect(cta).to_be_visible()
                    cta.click()
                    expect(s.page).to_have_url(re.compile(rf"{re.escape(expected_path)}/?$"))
                    expect(s.page.get_by_role("heading", level=1, name=re.compile(re.escape(expected_h1), re.I))).to_be_visible()
            s.assert_no_runtime_errors()

    def test_03_services_custom_order_card_routes_to_wizard(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/services")
            cta = find_service_cta(s.page, re.compile(r"custom order|Tell me your idea", re.I))
            expect(cta).to_be_visible()
            cta.click()
            expect(s.page).to_have_url(re.compile(r"/custom-order/?$"))
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Request a custom shoot", re.I))).to_be_visible()
            s.assert_no_runtime_errors()

    def test_04_services_how_booking_works_three_steps_and_headings(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/services")
            heading = s.page.get_by_role("heading", name=re.compile(r"How booking works", re.I))
            heading.scroll_into_view_if_needed()
            expect(heading).to_be_visible()
            section = heading.locator("xpath=ancestor::section[1]")
            step_headings = section.locator("h3")
            self.assertGreaterEqual(step_headings.count(), 3)
            audit = audit_headings_and_landmarks(s.page)
            self.assertTrue(audit["ok"], f"Services heading/landmark violations: {audit['violations']}")
            s.assert_no_runtime_errors()

    def test_05_services_waitlist_and_closed_notices_with_note_and_adapted_ctas(self) -> None:
        rt = get_runtime()
        cases = [
            ("waitlist", "Next studio slots open November 15.", r"waitlist"),
            ("closed", "Returning from European fetish tour in December.", r"closed"),
        ]
        for status, note, notice_re in cases:
            with self.subTest(status=status):
                with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
                    install_site_content_override(
                        s.page,
                        {"commissions": {"status": status, "note": note}},
                    )
                    goto_route(s.page, rt.dev_url, "/services")
                    main_text = s.page.locator("main").inner_text()
                    self.assertRegex(main_text, re.compile(notice_re, re.I))
                    self.assertIn(note, main_text)
                    # Open-mode unconditional "Get a quote" CTA must adapt when waitlist/closed.
                    photo_cta = find_service_cta(s.page, re.compile(r"Photography", re.I))
                    expect(photo_cta).to_be_visible()
                    cta_text = photo_cta.inner_text().strip()
                    self.assertNotEqual(
                        cta_text.lower(),
                        "get a quote",
                        f"Expected Photography CTA to adapt for commissions.status={status!r}",
                    )
                    self.assertRegex(
                        cta_text,
                        WAITLIST_CLOSED_CTA_RE,
                        f"Expected adapted waitlist/closed CTA wording for status={status!r}, got {cta_text!r}",
                    )
                    s.assert_no_runtime_errors()


class TestTier1CheckoutFlow(unittest.TestCase):
    """Feature Area 5: Checkout Flow (6 tests)."""

    def test_01_checkout_renders_each_service_with_lucide_icon_no_raw_emoji(self) -> None:
        rt = get_runtime()
        raw_emojis = ("📸", "🎬", "📱", "✨")
        cases = [
            ("photography", "Photography Session"),
            ("videography", "Videography Package"),
            ("social-content", "Social Media Content"),
        ]
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            for svc_id, expected_h1 in cases:
                with self.subTest(service_id=svc_id):
                    goto_route(s.page, rt.preview_url, f"/checkout/{svc_id}")
                    expect(s.page.get_by_role("heading", level=1, name=re.compile(re.escape(expected_h1), re.I))).to_be_visible()
                    main = s.page.locator("main")
                    main_text = main.inner_text()
                    for em in raw_emojis:
                        self.assertNotIn(em, main_text, f"Raw emoji {em!r} leaked onto /checkout/{svc_id}")
                    self.assertGreaterEqual(main.locator("svg").count(), 1)
            s.assert_no_runtime_errors()

    def test_02_checkout_step1_validates_and_advances_to_step2_review(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/checkout/photography")
            s.page.get_by_role("button", name=re.compile(r"Review inquiry|Continue to payment", re.I)).click()
            expect(s.page.get_by_role("alert").first).to_be_visible()

            s.page.locator("#checkout-name").fill("Marco Latex")
            s.page.locator("#checkout-email").fill("marco@example.com")
            s.page.locator("#checkout-details").fill("Full black heavy rubber catsuit portrait set.")
            s.page.get_by_role("button", name=re.compile(r"Review inquiry|Continue to payment", re.I)).click()

            expect(s.page.get_by_text("Marco Latex")).to_be_visible()
            expect(s.page.get_by_text("marco@example.com")).to_be_visible()
            expect(s.page.get_by_text("Full black heavy rubber catsuit portrait set.")).to_be_visible()
            s.assert_no_runtime_errors()

    def test_03_checkout_edit_details_preserves_step1_inputs(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/checkout/videography")
            s.page.locator("#checkout-name").fill("Devon Shine")
            s.page.locator("#checkout-email").fill("devon@example.com")
            s.page.locator("#checkout-details").fill("3-minute hooded rubber polish clip.")
            s.page.get_by_role("button", name=re.compile(r"Review inquiry|Continue to payment", re.I)).click()
            expect(s.page.get_by_text("Devon Shine")).to_be_visible()

            s.page.get_by_role("button", name=re.compile(r"Edit details", re.I)).click()
            expect(s.page.locator("#checkout-name")).to_have_value("Devon Shine")
            expect(s.page.locator("#checkout-email")).to_have_value("devon@example.com")
            expect(s.page.locator("#checkout-details")).to_have_value("3-minute hooded rubber polish clip.")
            s.assert_no_runtime_errors()

    def test_04_checkout_mailto_fallback_confirmation_and_copy_to_clipboard(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/checkout/photography")
            s.page.locator("#checkout-name").fill("Alex Rubber")
            s.page.locator("#checkout-email").fill("alex@example.com")
            s.page.locator("#checkout-details").fill("Studio latex lighting shoot")
            s.page.get_by_role("button", name=re.compile(r"Review inquiry", re.I)).click()

            s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()
            copy_btn = find_copy_button(s.page)
            expect(copy_btn).to_be_visible()
            copy_btn.click()

            writes = s.clipboard_writes()
            self.assertTrue(len(writes) >= 1, "Expected Copy button to write email & draft to clipboard")
            copied = writes[-1]
            self.assertIn("rubbersuccubusbiz@gmail.com", copied.lower())
            self.assertIn("Alex Rubber", copied)
            self.assertIn("Studio latex lighting shoot", copied)
            expect(s.page.get_by_text(COPIED_TEXT_RE).first).to_be_visible()

    def test_05_checkout_stripe_payment_link_appends_prefilled_email(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "integrations": {
                        "stripePaymentLinks": {
                            "photography": "https://buy.stripe.com/test_photo_123",
                        }
                    }
                },
            )
            pay_mock = PaymentRedirectMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/checkout/photography")

            s.page.locator("#checkout-name").fill("Sam Gloss")
            s.page.locator("#checkout-email").fill("sam.gloss@example.com")
            s.page.get_by_role("button", name=re.compile(r"Continue to payment|Review", re.I)).click()
            # Wait for AnimatePresence mode="wait" to finish mounting Step 2 before clicking payment button.
            expect(s.page.get_by_role("button", name=re.compile(r"Edit details", re.I))).to_be_visible()

            pay_btn = s.page.get_by_role("button", name=re.compile(r"Continue to payment|Pay", re.I))
            expect(pay_btn).to_be_visible()
            with s.page.expect_navigation(url=re.compile(r"buy\.stripe\.com")):
                pay_btn.click()

            self.assertTrue(len(pay_mock.urls) >= 1)
            parsed = urlparse(pay_mock.urls[-1])
            self.assertEqual(parsed.hostname, "buy.stripe.com")
            qs = parse_qs(parsed.query)
            self.assertEqual(qs.get("prefilled_email"), ["sam.gloss@example.com"])

    def test_06_checkout_non_stripe_payment_link_processor_agnostic_no_prefilled_email(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "integrations": {
                        "stripePaymentLinks": {
                            "photography": "https://pay.adultprocessor.example/rubber-session",
                        }
                    }
                },
            )
            pay_mock = PaymentRedirectMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/checkout/photography")

            # Processor-agnostic copy must NOT hardcode "Stripe".
            self.assertNotRegex(s.page.locator("main").inner_text(), re.compile(r"\bStripe\b", re.I))

            s.page.locator("#checkout-name").fill("Jordan Hood")
            s.page.locator("#checkout-email").fill("jordan@example.com")
            s.page.get_by_role("button", name=re.compile(r"Continue to payment|Review", re.I)).click()
            # Wait for Step 2 to finish mounting before checking Step 2 text and clicking Step 2 CTA.
            expect(s.page.get_by_role("button", name=re.compile(r"Edit details", re.I))).to_be_visible()

            self.assertNotRegex(s.page.locator("main").inner_text(), re.compile(r"\bStripe\b", re.I))
            pay_btn = s.page.get_by_role("button", name=re.compile(r"Continue to payment|Pay", re.I))
            expect(pay_btn).to_be_visible()
            with s.page.expect_navigation(url=re.compile(r"pay\.adultprocessor\.example")):
                pay_btn.click()

            self.assertTrue(len(pay_mock.urls) >= 1)
            parsed = urlparse(pay_mock.urls[-1])
            self.assertEqual(parsed.hostname, "pay.adultprocessor.example")
            self.assertNotIn("prefilled_email", parse_qs(parsed.query))


class TestTier1CustomOrderWizard(unittest.TestCase):
    """Feature Area 6: Custom Order Wizard (5 tests)."""

    def test_01_custom_order_step1_format_cards_and_vibe_chips(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/custom-order")
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Request a custom shoot", re.I))).to_be_visible()

            video_btn = s.page.get_by_role("button", name=re.compile(r"Video", re.I)).first
            expect(video_btn).to_have_attribute("aria-pressed", "false")
            video_btn.click()
            expect(video_btn).to_have_attribute("aria-pressed", "true")

            shiny_pill = s.page.get_by_role("button", name=re.compile(r"^Shiny$", re.I))
            dark_pill = s.page.get_by_role("button", name=re.compile(r"^Dark$", re.I))
            shiny_pill.click()
            dark_pill.click()
            expect(shiny_pill).to_have_attribute("aria-pressed", "true")
            expect(dark_pill).to_have_attribute("aria-pressed", "true")

            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()
            expect(s.page.locator("#order-brief")).to_be_visible()
            s.assert_no_runtime_errors()

    def test_02_custom_order_step1_optional_gay_rubber_gear_chips(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/custom-order")
            gear_chips = find_gear_chip_buttons(s.page)
            self.assertGreaterEqual(
                len(gear_chips),
                3,
                f"Expected optional gay-rubber/latex gear chips on CustomOrder Step 1, found: {gear_chips}",
            )
            first_label = gear_chips[0]["label"]
            second_label = gear_chips[1]["label"]
            btn1 = s.page.locator("main button[aria-pressed]").filter(has_text=re.compile(re.escape(first_label), re.I)).first
            btn2 = s.page.locator("main button[aria-pressed]").filter(has_text=re.compile(re.escape(second_label), re.I)).first
            btn1.click()
            btn2.click()
            expect(btn1).to_have_attribute("aria-pressed", "true")
            expect(btn2).to_have_attribute("aria-pressed", "true")
            # Toggling off works cleanly.
            btn2.click()
            expect(btn2).to_have_attribute("aria-pressed", "false")
            s.assert_no_runtime_errors()

    def test_03_custom_order_step2_brief_boundaries_budget_and_timeline(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/custom-order")
            s.page.get_by_role("button", name=re.compile(r"Photo Set", re.I)).first.click()
            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()

            expect(s.page.locator("#order-brief")).to_be_visible()
            boundaries = find_boundaries_field(s.page)
            expect(boundaries).to_be_visible()

            s.page.locator("#order-brief").fill("High-gloss black heavy rubber studio editorial set.")
            boundaries.fill("Keep face masked; solo rubber focus only.")
            s.page.locator("#order-budget").select_option("$250–$500")
            s.page.locator("#order-timeline").select_option("Within 2 weeks")

            s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()
            expect(s.page.locator("#order-name")).to_be_visible()
            s.assert_no_runtime_errors()

    def test_04_custom_order_step3_summary_displays_selections_and_back_preserves_state(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/custom-order")
            s.page.get_by_role("button", name=re.compile(r"Video", re.I)).first.click()
            s.page.get_by_role("button", name=re.compile(r"^Shiny$", re.I)).click()
            gear_chips = find_gear_chip_buttons(s.page)
            self.assertGreaterEqual(len(gear_chips), 1, "Expected gay-rubber gear chips on Step 1")
            chosen_gear = gear_chips[0]["label"]
            s.page.locator("main button[aria-pressed]").filter(has_text=re.compile(re.escape(chosen_gear), re.I)).first.click()

            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()
            expect(s.page.locator("#order-brief")).to_be_visible()
            s.page.locator("#order-brief").fill("Glossy rubber transformation sequence in dark studio.")
            boundaries = find_boundaries_field(s.page)
            boundaries.fill("No outdoor locations; heavy polish preferred.")
            s.page.locator("#order-budget").select_option("$500+")
            s.page.locator("#order-timeline").select_option("Within a month")
            s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()
            # Wait for AnimatePresence mode="wait" to finish mounting Step 3 before reading summary.
            expect(s.page.locator("#order-name")).to_be_visible()

            summary_text = s.page.locator("main").inner_text()
            self.assertIn("video", summary_text.lower())
            self.assertIn("shiny", summary_text.lower())
            self.assertIn(chosen_gear.lower(), summary_text.lower())
            self.assertIn("$500+", summary_text)
            self.assertIn("Within a month", summary_text)

            # Navigate Back to Step 2 and verify preserved fields (including boundaries).
            s.page.get_by_role("button", name=re.compile(r"^Back$", re.I)).click()
            expect(s.page.locator("#order-brief")).to_have_value("Glossy rubber transformation sequence in dark studio.")
            expect(find_boundaries_field(s.page)).to_have_value("No outdoor locations; heavy polish preferred.")
            s.assert_no_runtime_errors()

    def test_05_custom_order_submission_formspree_and_mailto_copy_fallback(self) -> None:
        rt = get_runtime()
        # (a) Configured Formspree mock 200
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"integrations": {"formspreeFormId": "xcustom99"}})
            fs = FormspreeMock(status=200).install(s.page)
            goto_route(s.page, rt.dev_url, "/custom-order")
            s.page.get_by_role("button", name=re.compile(r"Photo Set", re.I)).first.click()
            gear_chips = find_gear_chip_buttons(s.page)
            self.assertGreaterEqual(len(gear_chips), 1)
            chosen_gear = gear_chips[0]["label"]
            s.page.locator("main button[aria-pressed]").filter(has_text=re.compile(re.escape(chosen_gear), re.I)).first.click()
            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()

            expect(s.page.locator("#order-brief")).to_be_visible()
            s.page.locator("#order-brief").fill("Obsidian heavy latex portrait shoot in studio.")
            find_boundaries_field(s.page).fill("Hooded only, strict discretion.")
            s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()

            expect(s.page.locator("#order-name")).to_be_visible()
            s.page.locator("#order-name").fill("Kai Rubber")
            s.page.locator("#order-email").fill("kai@example.com")
            s.page.get_by_role("button", name=re.compile(r"Send my brief", re.I)).click()

            expect(s.page.get_by_text(re.compile(r"Brief received", re.I))).to_be_visible()
            self.assertEqual(len(fs.requests), 1)
            payload = fs.requests[0]["payload"]
            self.assertEqual(payload["name"], "Kai Rubber")
            self.assertEqual(payload["email"], "kai@example.com")
            self.assertIn(chosen_gear.lower(), payload["message"].lower())
            self.assertIn("Hooded only, strict discretion.", payload["message"])
            s.assert_no_runtime_errors()

        # (b) Default mailto fallback confirmation + clipboard copy
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/custom-order")
            s.page.get_by_role("button", name=re.compile(r"Video", re.I)).first.click()
            s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()
            s.page.locator("#order-brief").fill("Latex suit shining tutorial clip for personal archive.")
            find_boundaries_field(s.page).fill("Solo rubber only")
            s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()
            s.page.locator("#order-name").fill("Nico Latex")
            s.page.locator("#order-email").fill("nico@example.com")
            s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()

            copy_btn = find_copy_button(s.page)
            expect(copy_btn).to_be_visible()
            copy_btn.click()
            writes = s.clipboard_writes()
            self.assertTrue(len(writes) >= 1)
            self.assertIn("rubbersuccubusbiz@gmail.com", writes[-1].lower())
            self.assertIn("Solo rubber only", writes[-1])


if __name__ == "__main__":
    unittest.main()
