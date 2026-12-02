"""Tier 2 — Accessibility, Reduced-Motion, Mobile Ergonomics & WCAG AA Contrast Audits.

Covers:
- `prefers-reduced-motion: reduce` (AgeGate immediate render, commissions ping, ticker,
  heading-shine, smooth scroll)
- Mobile viewport (`360x800`, `390x844`) `>= 16px` input/textarea/select font-size audits
  (preventing iOS Safari auto-zoom)
- Mobile viewport (`360x800`, `390x844`) `>= 44px` touch-target audits across all routes,
  drawer, announcement dismiss, and lightbox
- Canvas 2D CSS Color 4 WCAG AA `>= 4.5:1` contrast audits across every public route

Completes the >= 5 Tier 2 test guarantee across Feature Areas 1–12 (25 tests here).
"""

from __future__ import annotations

import io
import re
import unittest

from PIL import Image, ImageChops
from playwright.sync_api import Route, expect

from tests.e2e.audits import (
    audit_headings_and_landmarks,
    audit_layout_and_assets,
    audit_mobile_input_font_sizes,
    audit_mobile_touch_targets,
    audit_wcag_aa_contrast,
    compute_contrast_ratio,
)
from tests.e2e.harness import get_runtime
from tests.e2e.helpers import (
    AGE_CONFIRM_RE,
    goto_route,
    scroll_to_reveal_all,
    wait_for_animations_settled,
    wait_raf,
)
from tests.e2e.mocks import MailchimpMock, install_site_content_override


class TestTier2ReducedMotion(unittest.TestCase):
    """Tier 2 Reduced-Motion Audits (Areas 1, 2, 3 — 3 tests)."""

    def test_01_age_gate_reduced_motion_renders_immediately_without_stagger_delay(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 390, "height": 844},
            reduced_motion="reduce",
            age_verified=False,
        ) as s:
            goto_route(s.page, rt.preview_url, "/")
            dialog = s.page.get_by_role("dialog")
            expect(dialog).to_be_visible()
            confirm_btn = dialog.get_by_role("button", name=AGE_CONFIRM_RE)
            expect(confirm_btn).to_be_visible()
            # Button must already be fully opaque (not stuck behind a 0.8s entrance delay).
            opacity = confirm_btn.evaluate("(el) => parseFloat(getComputedStyle(el).opacity || '0')")
            self.assertGreaterEqual(opacity, 0.9, f"AgeGate confirm button still hidden/faded under reduced-motion: opacity={opacity}")
            s.assert_no_runtime_errors()

    def test_02_nav_reduced_motion_disables_commissions_ping_and_smooth_scroll(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1440, "height": 900},
            reduced_motion="reduce",
        ) as s:
            goto_route(s.page, rt.preview_url, "/")
            scroll_behavior = s.page.evaluate("() => getComputedStyle(document.documentElement).scrollBehavior")
            self.assertNotEqual(
                scroll_behavior,
                "smooth",
                f"Expected html scroll-behavior != 'smooth' under reduced motion, got {scroll_behavior!r}",
            )
            nav_pings = s.page.evaluate(
                """() => {
                    const nav = document.querySelector("nav");
                    if (!nav) return [];
                    return Array.from(nav.querySelectorAll("*"))
                        .map((el) => getComputedStyle(el).animationName)
                        .filter((name) => name && name !== "none" && name.includes("ping"));
                }"""
            )
            self.assertEqual(
                nav_pings,
                [],
                f"Commissions ping animation still active under prefers-reduced-motion: reduce: {nav_pings}",
            )
            s.assert_no_runtime_errors()

    def test_03_home_reduced_motion_pauses_ticker_and_disables_heading_shine(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1440, "height": 900},
            reduced_motion="reduce",
        ) as s:
            goto_route(s.page, rt.preview_url, "/")
            ticker_state = s.page.evaluate(
                """() => {
                    const el = document.querySelector(".animate-ticker");
                    return el ? {
                        playState: getComputedStyle(el).animationPlayState,
                        animName: getComputedStyle(el).animationName,
                    } : null;
                }"""
            )
            self.assertIsNotNone(ticker_state)
            assert ticker_state is not None
            self.assertTrue(
                ticker_state["playState"] == "paused" or ticker_state["animName"] == "none",
                f"Ticker not paused under reduced motion: {ticker_state}",
            )

            shine_info = s.page.evaluate(
                """() => {
                    const h1 = document.querySelector(".heading-shine, h1");
                    if (!h1) return null;
                    const cs = getComputedStyle(h1);
                    const c = document.createElement("canvas");
                    c.width = 1; c.height = 1;
                    const ctx = c.getContext("2d", { willReadFrequently: true });
                    ctx.fillStyle = cs.color;
                    ctx.fillRect(0, 0, 1, 1);
                    const rgba = Array.from(ctx.getImageData(0, 0, 1, 1).data);
                    return {
                        animName: cs.animationName,
                        bgImage: cs.backgroundImage,
                        rgba,
                    };
                }"""
            )
            self.assertIsNotNone(shine_info)
            assert shine_info is not None
            self.assertEqual(shine_info["animName"], "none", f".heading-shine still animates: {shine_info}")
            self.assertGreater(shine_info["rgba"][3], 200, f".heading-shine text transparent under reduced motion: {shine_info}")
            s.assert_no_runtime_errors()

    def test_04_reduced_motion_hover_transforms_accordion_animation_and_disabled_welcome_gift(self) -> None:
        rt = get_runtime()
        # (a) Fresh reduced-motion context: hover on Magnetic, VaultTeaser, Connect cards, Events cards, and FAQ accordion.
        with rt.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce") as s:
            install_site_content_override(
                s.page,
                {
                    "vault": {"url": "https://onlyfans.com/rubber_succubus", "label": "Unlock Vault"},
                    "galleryItems": [
                        {
                            "id": 1,
                            "type": "photo",
                            "aspect": "aspect-[3/4]",
                            "src": "/bg.webp",
                            "alt": "Reduced Motion Shot",
                        }
                    ],
                    "upcomingEvents": [
                        {
                            "title": "Reduced Motion Event",
                            "date": "Nov 15, 2026",
                            "time": "8 PM",
                            "location": "Private Studio",
                            "description": "Checking reduced-motion hover.",
                            "link": "https://example.com/rm-event",
                            "live": True,
                        }
                    ],
                },
            )
            goto_route(s.page, rt.dev_url, "/")
            wait_for_animations_settled(s.page)

            # Magnetic hero CTA stays stationary on hover and .btn-sheen::after is suppressed
            hero_cta = s.page.locator("main").get_by_role("link", name=re.compile(r"See what I shoot", re.I)).first
            hero_cta.hover()
            wait_raf(s.page, 4)
            mag_motion = hero_cta.evaluate(
                """(a) => {
                    const wrap = a.parentElement;
                    const csA = getComputedStyle(a);
                    const csW = wrap ? getComputedStyle(wrap) : null;
                    const csAfter = getComputedStyle(a, "::after");
                    return {
                        aTransform: csA.transform,
                        aTranslate: csA.translate,
                        wTransform: csW ? csW.transform : "none",
                        wTranslate: csW ? csW.translate : "none",
                        sheenDisplay: csAfter.display,
                    };
                }"""
            )
            self.assertEqual(mag_motion["wTransform"], "none", f"Magnetic wrapper transformed under reduced motion: {mag_motion}")
            self.assertEqual(mag_motion["aTransform"], "none", f"Hero CTA transformed under reduced motion: {mag_motion}")
            self.assertEqual(mag_motion["sheenDisplay"], "none", f".btn-sheen::after still active under reduced motion: {mag_motion}")

            # Nav social-icon stays transform === "none" on hover
            nav_social = s.page.locator("nav a.social-icon").first
            expect(nav_social).to_be_visible()
            nav_social.hover()
            wait_raf(s.page, 4)
            nav_social_tf = nav_social.evaluate("(el) => getComputedStyle(el).transform")
            self.assertEqual(nav_social_tf, "none", f"nav a.social-icon transformed on hover under reduced motion: {nav_social_tf!r}")

            # VaultTeaser CTA stays stationary on hover
            vault_cta = s.page.get_by_role("link", name=re.compile(r"Unlock Vault", re.I))
            vault_cta.scroll_into_view_if_needed()
            vault_cta.hover()
            wait_raf(s.page, 4)
            vault_tf = vault_cta.evaluate("(el) => ({ t: getComputedStyle(el).transform, s: getComputedStyle(el).scale })")
            self.assertEqual(vault_tf["t"], "none", f"VaultTeaser scaled under reduced motion: {vault_tf}")
            self.assertIn(vault_tf["s"], ("none", ""), f"VaultTeaser CSS scale set under reduced motion: {vault_tf}")

            # Gallery tile img stays unscaled on hover
            goto_route(s.page, rt.dev_url, "/gallery")
            wait_for_animations_settled(s.page)
            gallery_tile = s.page.get_by_role("button", name=re.compile(r"View Reduced Motion Shot", re.I))
            expect(gallery_tile).to_be_visible()
            gallery_tile.hover()
            wait_raf(s.page, 6)
            gallery_img_tf = gallery_tile.locator("img").first.evaluate(
                "(img) => ({ t: getComputedStyle(img).transform, s: getComputedStyle(img).scale })"
            )
            self.assertEqual(gallery_img_tf["t"], "none", f"Gallery img transformed under reduced motion: {gallery_img_tf}")
            self.assertIn(gallery_img_tf["s"], ("none", "1", ""), f"Gallery img scaled under reduced motion: {gallery_img_tf}")

            # Checkout & CustomOrder Back arrows stay untranslated on hover
            for route_path in ("/checkout/photography", "/custom-order"):
                goto_route(s.page, rt.dev_url, route_path)
                wait_for_animations_settled(s.page)
                back_link = s.page.locator("main").get_by_role("link", name=re.compile(r"Back to Services", re.I)).first
                expect(back_link).to_be_visible()
                back_link.hover()
                wait_raf(s.page, 4)
                arrow_tf = back_link.locator("svg").first.evaluate(
                    "(svg) => ({ t: getComputedStyle(svg).transform, tr: getComputedStyle(svg).translate })"
                )
                self.assertEqual(arrow_tf["t"], "none", f"{route_path} Back arrow transformed under reduced motion: {arrow_tf}")
                self.assertIn(arrow_tf["tr"], ("none", ""), f"{route_path} Back arrow translated under reduced motion: {arrow_tf}")

            # Connect social card stays stationary on hover
            goto_route(s.page, rt.dev_url, "/connect")
            wait_for_animations_settled(s.page)
            social_card = s.page.locator('main a[target="_blank"]').first
            social_card.hover()
            wait_raf(s.page, 4)
            card_tf = social_card.evaluate("(el) => ({ t: getComputedStyle(el).transform, tr: getComputedStyle(el).translate })")
            self.assertEqual(card_tf["t"], "none", f"Connect social card transformed under reduced motion: {card_tf}")
            self.assertIn(card_tf["tr"], ("none", ""), f"Connect social card translated under reduced motion: {card_tf}")

            # Events card stays stationary on hover
            goto_route(s.page, rt.dev_url, "/events")
            wait_for_animations_settled(s.page)
            event_card = s.page.locator("main").get_by_text("Reduced Motion Event").locator("xpath=ancestor::div[contains(@class,'group')][1]")
            event_card.hover()
            wait_raf(s.page, 4)
            ev_tf = event_card.evaluate("(el) => ({ t: getComputedStyle(el).transform, tr: getComputedStyle(el).translate })")
            self.assertEqual(ev_tf["t"], "none", f"Event card transformed under reduced motion: {ev_tf}")
            self.assertIn(ev_tf["tr"], ("none", ""), f"Event card translated under reduced motion: {ev_tf}")

            # FAQ accordion content has animationName === "none" under reduced motion
            goto_route(s.page, rt.dev_url, "/faq")
            wait_for_animations_settled(s.page)
            s.page.locator('[data-slot="accordion-trigger"]').first.click()
            acc_anim = s.page.locator('[data-slot="accordion-content"]').first.evaluate(
                "(el) => getComputedStyle(el).animationName"
            )
            self.assertEqual(acc_anim, "none", f"FAQ accordion played keyframe animation under reduced motion: {acc_anim!r}")
            s.assert_no_runtime_errors()

        # (b) WelcomeGift disabled submit button stays stationary (no Magnetic pull/scale) during in-flight POST.
        mc_url = "https://example.us1.list-manage.com/subscribe/post?u=wg&id=hold"
        with rt.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="no-preference") as s:
            install_site_content_override(
                s.page,
                {
                    "integrations": {"mailchimpActionUrl": mc_url},
                    "welcomeGift": {
                        "url": "https://example.com/gift-disabled-hover",
                        "label": "Free Teaser Set",
                        "blurb": "Exclusive shots.",
                    },
                },
            )
            MailchimpMock(status=200).install(s.page)
            held_mc: list[Route] = []
            armed = True

            def _hold_mc(route: Route) -> None:
                nonlocal armed
                if armed:
                    armed = False
                    held_mc.append(route)
                    return
                route.fallback()

            s.page.route("*://*.list-manage.com/**", _hold_mc)
            goto_route(s.page, rt.dev_url, "/")
            gift_input = s.page.get_by_label(re.compile(r"Email address for the welcome gift", re.I))
            gift_input.scroll_into_view_if_needed()
            gift_input.fill("disabled-hover@example.com")
            submit_btn = s.page.get_by_role("button", name=re.compile(r"Unlock It", re.I))

            try:
                submit_btn.click()
                for _ in range(60):
                    if held_mc:
                        break
                    wait_raf(s.page, 1)
                self.assertEqual(len(held_mc), 1)
                sending_btn = s.page.get_by_role("button", name=re.compile(r"Unlocking", re.I))
                expect(sending_btn).to_be_disabled()
                box = sending_btn.bounding_box()
                self.assertIsNotNone(box)
                assert box is not None
                s.page.mouse.move(box["x"] + box["width"] * 0.85, box["y"] + box["height"] * 0.5)
                wait_raf(s.page, 6)
                tf = sending_btn.evaluate(
                    """(b) => ({
                        btnT: getComputedStyle(b).transform,
                        btnS: getComputedStyle(b).scale,
                        wrapT: b.parentElement ? getComputedStyle(b.parentElement).transform : "none",
                    })"""
                )
                self.assertEqual(tf["wrapT"], "none", f"Disabled WelcomeGift wrapper pulled on hover: {tf}")
                self.assertEqual(tf["btnT"], "none", f"Disabled WelcomeGift button transformed on hover: {tf}")
                self.assertIn(tf["btnS"], ("none", "1", ""), f"Disabled WelcomeGift button scaled on hover: {tf}")
            finally:
                while held_mc:
                    held_mc.pop(0).fallback()
                s.page.unroute("*://*.list-manage.com/**", _hold_mc)
            s.assert_no_runtime_errors()


class TestTier2MobileTouchAndInputs(unittest.TestCase):
    """Tier 2 Mobile Ergonomics: >= 16px Input Font Sizes & >= 44px Touch Targets (12 tests)."""

    def test_01_age_gate_mobile_360_touch_targets_and_wcag_contrast(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 360, "height": 800}, age_verified=False, reduced_motion="reduce") as s:
            goto_route(s.page, rt.preview_url, "/")
            expect(s.page.get_by_role("dialog")).to_be_visible()
            touch_viols = audit_mobile_touch_targets(s.page, min_size=44.0)
            self.assertEqual(touch_viols, [], f"AgeGate touch target violations at 360x800: {touch_viols}")
            contrast_viols = audit_wcag_aa_contrast(s.page)
            self.assertEqual(contrast_viols, [], f"AgeGate WCAG AA contrast violations: {contrast_viols}")
            s.assert_no_runtime_errors()

    def test_02_nav_mobile_drawer_and_banner_dismiss_touch_targets_44px(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 360, "height": 800}) as s:
            install_site_content_override(
                s.page,
                {
                    "announcement": {
                        "message": "Mobile banner spacing check",
                        "linkText": "Book now",
                        "linkHref": "/services",
                    }
                },
            )
            goto_route(s.page, rt.dev_url, "/")
            dismiss = s.page.get_by_role("button", name=re.compile(r"Dismiss announcement", re.I))
            expect(dismiss).to_be_visible()
            d_box = dismiss.bounding_box()
            self.assertIsNotNone(d_box)
            assert d_box is not None
            self.assertGreaterEqual(d_box["width"], 43.5, f"Announcement dismiss width < 44px: {d_box}")
            self.assertGreaterEqual(d_box["height"], 43.5, f"Announcement dismiss height < 44px: {d_box}")

            layout = audit_layout_and_assets(s.page)
            self.assertEqual(layout["overflow_px"], 0, f"Announcement banner overflowed at 360px: {layout}")

            s.page.get_by_role("button", name=re.compile(r"Toggle menu", re.I)).click()
            expect(s.page.locator("#mobile-menu")).to_be_visible()
            wait_raf(s.page, 3)
            touch_viols = audit_mobile_touch_targets(s.page, min_size=44.0)
            self.assertEqual(touch_viols, [], f"Mobile nav/drawer/banner touch target violations: {touch_viols}")
            s.assert_no_runtime_errors()

    def test_03_home_welcome_gift_mobile_16px_input_and_44px_touch_targets(self) -> None:
        rt = get_runtime()
        for vp in ({"width": 360, "height": 800}, {"width": 390, "height": 844}):
            with self.subTest(viewport=vp):
                with rt.new_context(viewport=vp) as s:
                    install_site_content_override(
                        s.page,
                        {
                            "welcomeGift": {
                                "url": "https://example.com/gift-mobile",
                                "label": "Free Teaser Set",
                                "blurb": "Exclusive shots.",
                            }
                        },
                    )
                    goto_route(s.page, rt.dev_url, "/")
                    scroll_to_reveal_all(s.page)
                    input_viols = audit_mobile_input_font_sizes(s.page, min_px=16.0)
                    self.assertEqual(input_viols, [], f"Home WelcomeGift input < 16px at {vp}: {input_viols}")
                    touch_viols = audit_mobile_touch_targets(s.page, min_size=44.0)
                    self.assertEqual(touch_viols, [], f"Home mobile touch target violations at {vp}: {touch_viols}")
                    s.assert_no_runtime_errors()

    def test_04_services_mobile_touch_targets_44px(self) -> None:
        rt = get_runtime()
        for vp in ({"width": 360, "height": 800}, {"width": 390, "height": 844}):
            with self.subTest(viewport=vp):
                with rt.new_context(viewport=vp) as s:
                    goto_route(s.page, rt.preview_url, "/services")
                    scroll_to_reveal_all(s.page)
                    touch_viols = audit_mobile_touch_targets(s.page, min_size=44.0)
                    self.assertEqual(touch_viols, [], f"/services touch target violations at {vp}: {touch_viols}")
                    s.assert_no_runtime_errors()

    def test_05_checkout_mobile_inputs_16px_and_touch_targets_44px(self) -> None:
        rt = get_runtime()
        for vp in ({"width": 360, "height": 800}, {"width": 390, "height": 844}):
            with self.subTest(viewport=vp):
                with rt.new_context(viewport=vp) as s:
                    goto_route(s.page, rt.preview_url, "/checkout/photography")
                    input_viols = audit_mobile_input_font_sizes(s.page, min_px=16.0)
                    self.assertEqual(input_viols, [], f"/checkout inputs < 16px at {vp}: {input_viols}")
                    touch_viols = audit_mobile_touch_targets(s.page, min_size=44.0)
                    self.assertEqual(touch_viols, [], f"/checkout Step 1 touch targets < 44px at {vp}: {touch_viols}")

                    s.page.locator("#checkout-name").fill("Sam Rubber")
                    s.page.locator("#checkout-email").fill("sam@example.com")
                    s.page.get_by_role("button", name=re.compile(r"Review inquiry|Continue to payment", re.I)).click()
                    expect(s.page.get_by_role("button", name=re.compile(r"Edit details", re.I))).to_be_visible()
                    step2_viols = audit_mobile_touch_targets(s.page, min_size=44.0)
                    self.assertEqual(step2_viols, [], f"/checkout Step 2 touch targets < 44px at {vp}: {step2_viols}")
                    s.assert_no_runtime_errors()

    def test_06_custom_order_mobile_inputs_16px_and_touch_targets_44px_all_steps(self) -> None:
        rt = get_runtime()
        for vp in ({"width": 360, "height": 800}, {"width": 390, "height": 844}):
            with self.subTest(viewport=vp):
                with rt.new_context(viewport=vp) as s:
                    goto_route(s.page, rt.preview_url, "/custom-order")
                    # Step 1: format cards, vibe pills, gear chips, Next button
                    s1_touch = audit_mobile_touch_targets(s.page, min_size=44.0)
                    self.assertEqual(s1_touch, [], f"/custom-order Step 1 touch targets < 44px at {vp}: {s1_touch}")

                    s.page.get_by_role("button", name=re.compile(r"Photo Set", re.I)).first.click()
                    s.page.get_by_role("button", name=re.compile(r"Next: The Brief", re.I)).click()
                    expect(s.page.locator("#order-brief")).to_be_visible()

                    # Step 2: brief textarea, boundaries input, budget/timeline selects >= 16px
                    s2_inputs = audit_mobile_input_font_sizes(s.page, min_px=16.0)
                    self.assertEqual(s2_inputs, [], f"/custom-order Step 2 inputs/selects < 16px at {vp}: {s2_inputs}")
                    s2_touch = audit_mobile_touch_targets(s.page, min_size=44.0)
                    self.assertEqual(s2_touch, [], f"/custom-order Step 2 touch targets < 44px at {vp}: {s2_touch}")

                    s.page.locator("#order-brief").fill("Obsidian heavy latex studio photography shoot.")
                    s.page.get_by_role("button", name=re.compile(r"Next: Contact", re.I)).click()
                    expect(s.page.locator("#order-name")).to_be_visible()

                    # Step 3: name/email inputs >= 16px, Back/Submit >= 44px
                    s3_inputs = audit_mobile_input_font_sizes(s.page, min_px=16.0)
                    self.assertEqual(s3_inputs, [], f"/custom-order Step 3 inputs < 16px at {vp}: {s3_inputs}")
                    s3_touch = audit_mobile_touch_targets(s.page, min_size=44.0)
                    self.assertEqual(s3_touch, [], f"/custom-order Step 3 touch targets < 44px at {vp}: {s3_touch}")
                    s.assert_no_runtime_errors()

    def test_07_gallery_mobile_touch_targets_44px_empty_and_lightbox(self) -> None:
        rt = get_runtime()
        # Empty state
        with rt.new_context(viewport={"width": 390, "height": 844}) as s:
            goto_route(s.page, rt.preview_url, "/gallery")
            empty_viols = audit_mobile_touch_targets(s.page, min_size=44.0)
            self.assertEqual(empty_viols, [], f"/gallery empty touch targets < 44px: {empty_viols}")
            s.assert_no_runtime_errors()

        # Populated lightbox icon buttons >= 44x44px
        with rt.new_context(viewport={"width": 390, "height": 844}) as s:
            install_site_content_override(
                s.page,
                {
                    "galleryItems": [
                        {"id": 1, "type": "photo", "aspect": "aspect-[3/4]", "src": "/bg.webp", "alt": "Shot A"},
                        {"id": 2, "type": "photo", "aspect": "aspect-square", "src": "/og.png", "alt": "Shot B"},
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/gallery")
            s.page.get_by_role("button", name=re.compile(r"View Shot A", re.I)).click()
            dialog = s.page.get_by_role("dialog")
            expect(dialog).to_be_visible()
            for btn_name in (r"Close", r"Next photo", r"Previous photo"):
                btn = dialog.get_by_role("button", name=re.compile(btn_name, re.I))
                expect(btn).to_be_visible()
                box = btn.bounding_box()
                self.assertIsNotNone(box)
                assert box is not None
                self.assertGreaterEqual(box["width"], 43.5, f"Lightbox {btn_name} width < 44px: {box}")
                self.assertGreaterEqual(box["height"], 43.5, f"Lightbox {btn_name} height < 44px: {box}")
            s.assert_no_runtime_errors()

    def test_08_faq_mobile_touch_targets_44px(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 360, "height": 800}) as s:
            goto_route(s.page, rt.preview_url, "/faq")
            touch_viols = audit_mobile_touch_targets(s.page, min_size=44.0)
            self.assertEqual(touch_viols, [], f"/faq touch target violations at 360x800: {touch_viols}")
            s.assert_no_runtime_errors()

    def test_09_events_mobile_touch_targets_44px_and_zero_overflow(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 360, "height": 800}) as s:
            install_site_content_override(
                s.page,
                {
                    "upcomingEvents": [
                        {
                            "title": "Obsidian Fetish Ball",
                            "date": "Oct 10, 2026",
                            "time": "9 PM",
                            "location": "Private Studio",
                            "description": "Heavy rubber showcase.",
                            "link": "https://example.com/fetish-ball",
                            "live": True,
                        }
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/events")
            layout = audit_layout_and_assets(s.page)
            self.assertEqual(layout["overflow_px"], 0, f"/events overflow at 360px: {layout}")
            touch_viols = audit_mobile_touch_targets(s.page, min_size=44.0)
            self.assertEqual(touch_viols, [], f"/events touch target violations at 360x800: {touch_viols}")
            s.assert_no_runtime_errors()

    def test_10_connect_mobile_inputs_16px_and_touch_targets_44px(self) -> None:
        rt = get_runtime()
        for vp in ({"width": 360, "height": 800}, {"width": 390, "height": 844}):
            with self.subTest(viewport=vp):
                with rt.new_context(viewport=vp) as s:
                    install_site_content_override(
                        s.page,
                        {
                            "integrations": {
                                "mailchimpActionUrl": "https://example.us1.list-manage.com/subscribe/post?u=a&id=b"
                            }
                        },
                    )
                    goto_route(s.page, rt.dev_url, "/connect")
                    scroll_to_reveal_all(s.page)
                    input_viols = audit_mobile_input_font_sizes(s.page, min_px=16.0)
                    self.assertEqual(input_viols, [], f"/connect inputs/textarea < 16px at {vp}: {input_viols}")
                    touch_viols = audit_mobile_touch_targets(s.page, min_size=44.0)
                    self.assertEqual(touch_viols, [], f"/connect touch targets < 44px at {vp}: {touch_viols}")
                    s.assert_no_runtime_errors()

    def test_11_legal_mobile_zero_overflow_and_touch_targets_44px(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 360, "height": 800}) as s:
            for path in ("/privacy", "/terms", "/2257"):
                with self.subTest(route=path):
                    goto_route(s.page, rt.preview_url, path)
                    layout = audit_layout_and_assets(s.page)
                    self.assertEqual(layout["overflow_px"], 0, f"{path} overflow at 360px: {layout}")
                    landmarks = audit_headings_and_landmarks(s.page)
                    self.assertTrue(landmarks["ok"], f"{path} landmark violations: {landmarks['violations']}")
                    touch_viols = audit_mobile_touch_targets(s.page, min_size=44.0)
                    self.assertEqual(touch_viols, [], f"{path} mobile touch targets < 44px at 360x800: {touch_viols}")
            s.assert_no_runtime_errors()

    def test_12_legal_mobile_390_touch_targets_44px(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 390, "height": 844}) as s:
            goto_route(s.page, rt.preview_url, "/privacy")
            touch_viols = audit_mobile_touch_targets(s.page, min_size=44.0)
            self.assertEqual(touch_viols, [], f"/privacy mobile touch targets < 44px: {touch_viols}")
            s.assert_no_runtime_errors()

    def test_13_checkout_320px_step1_and_step2_cta_no_internal_clipping(self) -> None:
        rt = get_runtime()
        for engine in ("chromium", "webkit"):
            with self.subTest(engine=engine):
                with rt.new_context(
                    viewport={"width": 320, "height": 568},
                    engine=engine,
                    has_touch=True,
                    is_mobile=True,
                ) as s:
                    install_site_content_override(
                        s.page,
                        {
                            "integrations": {
                                "stripePaymentLinks": {
                                    "photography": "https://pay.adultprocessor.example/photo-320"
                                }
                            }
                        },
                    )
                    goto_route(s.page, rt.dev_url, "/checkout/photography")
                    step1_cta = s.page.get_by_role("button", name=re.compile(r"Continue to payment", re.I))
                    expect(step1_cta).to_be_visible()
                    s1_dims = step1_cta.evaluate("(b) => ({ scrollW: b.scrollWidth, clientW: b.clientWidth })")
                    self.assertLessEqual(
                        s1_dims["scrollW"],
                        s1_dims["clientW"],
                        f"Checkout Step 1 CTA clipped internally at 320px ({engine}): {s1_dims}",
                    )

                    s.page.locator("#checkout-name").fill("Tiny Viewport")
                    s.page.locator("#checkout-email").fill("tiny@example.com")
                    step1_cta.click()

                    step2_cta = s.page.get_by_role("button", name=re.compile(r"Continue to payment", re.I))
                    expect(s.page.get_by_role("button", name=re.compile(r"Edit details", re.I))).to_be_visible()
                    expect(step2_cta).to_be_visible()
                    s2_dims = step2_cta.evaluate("(b) => ({ scrollW: b.scrollWidth, clientW: b.clientWidth })")
                    self.assertLessEqual(
                        s2_dims["scrollW"],
                        s2_dims["clientW"],
                        f"Checkout Step 2 CTA clipped internally at 320px ({engine}): {s2_dims}",
                    )
                    layout = audit_layout_and_assets(s.page)
                    self.assertEqual(layout["overflow_px"], 0, f"Checkout Step 2 overflowed at 320px ({engine}): {layout}")
                    s.assert_no_runtime_errors()


class TestTier2WcagAAContrast(unittest.TestCase):
    """Tier 2 WCAG AA >= 4.5:1 Canvas CSS Color 4 Contrast Audits across ALL routes (10 tests)."""

    def _run_contrast_audit(self, path: str) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce") as s:
            goto_route(s.page, rt.preview_url, path)
            scroll_to_reveal_all(s.page)
            violations = audit_wcag_aa_contrast(s.page, normal_min=4.5, large_min=3.0)
            self.assertEqual(
                violations,
                [],
                f"WCAG AA contrast violations on {path} ({len(violations)} found): {violations[:8]}",
            )
            s.assert_no_runtime_errors()

    def test_01_home_wcag_aa_contrast(self) -> None:
        self._run_contrast_audit("/")

    def test_02_services_wcag_aa_contrast(self) -> None:
        self._run_contrast_audit("/services")

    def test_03_checkout_wcag_aa_contrast_step1_and_step2(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce") as s:
            goto_route(s.page, rt.preview_url, "/checkout/photography")
            wait_for_animations_settled(s.page)
            v1 = audit_wcag_aa_contrast(s.page)
            self.assertEqual(v1, [], f"WCAG AA contrast violations on /checkout Step 1: {v1[:8]}")

            s.page.locator("#checkout-name").fill("Alex Rubber")
            s.page.locator("#checkout-email").fill("alex@example.com")
            s.page.get_by_role("button", name=re.compile(r"Review inquiry|Continue to payment", re.I)).click()
            expect(s.page.get_by_text("Alex Rubber")).to_be_visible()
            wait_for_animations_settled(s.page)
            v2 = audit_wcag_aa_contrast(s.page)
            self.assertEqual(v2, [], f"WCAG AA contrast violations on /checkout Step 2: {v2[:8]}")
            s.assert_no_runtime_errors()

    def test_04_custom_order_wcag_aa_contrast(self) -> None:
        self._run_contrast_audit("/custom-order")

    def test_05_gallery_wcag_aa_contrast(self) -> None:
        self._run_contrast_audit("/gallery")

    def test_06_faq_wcag_aa_contrast_with_expanded_answer(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce") as s:
            goto_route(s.page, rt.preview_url, "/faq")
            s.page.locator("main button[aria-expanded]").first.click()
            scroll_to_reveal_all(s.page)
            violations = audit_wcag_aa_contrast(s.page)
            self.assertEqual(violations, [], f"WCAG AA contrast violations on /faq: {violations[:8]}")
            s.assert_no_runtime_errors()

    def test_07_events_wcag_aa_contrast(self) -> None:
        self._run_contrast_audit("/events")

    def test_08_connect_wcag_aa_contrast(self) -> None:
        self._run_contrast_audit("/connect")

    def test_09_legal_pages_wcag_aa_contrast(self) -> None:
        for path in ("/privacy", "/terms", "/2257"):
            with self.subTest(route=path):
                self._run_contrast_audit(path)

    def test_10_404_page_wcag_aa_contrast_and_mobile_touch_targets(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 360, "height": 800}, reduced_motion="reduce") as s:
            goto_route(s.page, rt.preview_url, "/404")
            wait_for_animations_settled(s.page)
            contrast_viols = audit_wcag_aa_contrast(s.page)
            self.assertEqual(contrast_viols, [], f"WCAG AA contrast violations on /404: {contrast_viols[:8]}")
            touch_viols = audit_mobile_touch_targets(s.page, min_size=44.0)
            self.assertEqual(touch_viols, [], f"Touch target violations on /404 at 360x800: {touch_viols}")
            s.assert_no_runtime_errors()

    def test_11_faq_accordion_and_global_button_keyboard_focus_visible_and_contrast(self) -> None:
        rt = get_runtime()
        # (a) FAQ AccordionTrigger inset keyboard focus indicator visible on Chromium & WebKit (WCAG 2.4.7 + 1.4.11)
        for engine in ("chromium", "webkit"):
            with self.subTest(faq_focus_engine=engine):
                with rt.new_context(
                    viewport={"width": 1440, "height": 900},
                    engine=engine,
                    reduced_motion="reduce",
                ) as s:
                    goto_route(s.page, rt.preview_url, "/faq")
                    wait_for_animations_settled(s.page)

                    triggers = s.page.locator('[data-slot="accordion-trigger"]')
                    items = s.page.locator('[data-slot="accordion-item"]')
                    target_idx = 0 if engine == "chromium" else 1
                    target_trigger = triggers.nth(target_idx)
                    target_item = items.nth(target_idx)
                    expect(target_trigger).to_be_visible()

                    box = target_item.bounding_box()
                    self.assertIsNotNone(box)
                    assert box is not None
                    clip = {
                        "x": max(0.0, box["x"] - 4.0),
                        "y": max(0.0, box["y"] - 4.0),
                        "width": box["width"] + 8.0,
                        "height": box["height"] + 8.0,
                    }
                    before_png = s.page.screenshot(clip=clip)

                    if engine == "chromium":
                        # Keyboard Tab onto the first FAQ trigger
                        for _ in range(25):
                            s.page.keyboard.press("Tab")
                            is_target = target_trigger.evaluate("(el) => document.activeElement === el")
                            if is_target:
                                break
                    else:
                        # WebKit: focus first trigger then ArrowDown to second trigger via keyboard
                        triggers.nth(0).focus()
                        s.page.keyboard.press("ArrowDown")

                    wait_for_animations_settled(s.page)
                    focus_info = target_trigger.evaluate(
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
                                hasInset: shadow.toLowerCase().includes("inset"),
                                samples,
                            };
                        }"""
                    )
                    self.assertTrue(focus_info["isActive"], f"Target FAQ trigger not focused ({engine}): {focus_info}")
                    self.assertTrue(focus_info["matchesFV"], f"Target FAQ trigger missing :focus-visible ({engine}): {focus_info}")
                    self.assertTrue(focus_info["hasInset"], f"FAQ focus ring must be inset inside overflow-hidden item ({engine}): {focus_info}")
                    faq_ratios = [
                        compute_contrast_ratio(tuple(rgba), (0, 0, 0))
                        for rgba in focus_info["samples"]
                        if rgba[3] > 0
                    ]
                    self.assertTrue(faq_ratios, f"No visible FAQ focus ring color sampled ({engine}): {focus_info}")
                    self.assertGreaterEqual(
                        max(faq_ratios),
                        3.0,
                        f"FAQ focus ring contrast {max(faq_ratios):.2f}:1 < 3.0:1 ({engine}): {focus_info}",
                    )

                    after_png = s.page.screenshot(clip=clip)
                    with Image.open(io.BytesIO(before_png)) as im1, Image.open(io.BytesIO(after_png)) as im2:
                        diff = ImageChops.difference(im1.convert("RGB"), im2.convert("RGB"))
                        bbox = diff.getbbox()
                        self.assertIsNotNone(
                            bbox,
                            f"FAQ AccordionTrigger keyboard focus produced 0 changed pixels ({engine})!",
                        )
                    s.assert_no_runtime_errors()

        # (b) Global <Button> :focus-visible ring passes WCAG 1.4.11 >= 3.0:1 contrast vs #000000
        with rt.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce") as s:
            goto_route(s.page, rt.preview_url, "/checkout/photography")
            wait_for_animations_settled(s.page)
            s.page.locator("#checkout-details").focus()
            s.page.keyboard.press("Tab")
            wait_for_animations_settled(s.page)

            btn = s.page.get_by_role("button", name=re.compile(r"Review inquiry", re.I))
            btn_focus = btn.evaluate(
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
            self.assertTrue(btn_focus["isActive"], f"Tab from #checkout-details did not focus Review inquiry button: {btn_focus}")
            self.assertTrue(btn_focus["matchesFV"], f"Button missing :focus-visible after keyboard Tab: {btn_focus}")
            ratios = [compute_contrast_ratio(tuple(rgba), (0, 0, 0)) for rgba in btn_focus["samples"] if rgba[3] > 0]
            self.assertTrue(ratios, f"No opaque box-shadow ring colors sampled on focused Button: {btn_focus}")
            self.assertGreaterEqual(
                max(ratios),
                3.0,
                f"Focused <Button> ring contrast {max(ratios):.2f}:1 < 3.0:1: {btn_focus}",
            )
            s.assert_no_runtime_errors()

        # (c) Home Explore card link :focus-visible ring passes WCAG 1.4.11 >= 3.0:1 contrast vs #000000
        with rt.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce") as s:
            goto_route(s.page, rt.preview_url, "/")
            wait_for_animations_settled(s.page)
            explore_card = s.page.locator('main a[href="/services"]').filter(
                has_text=re.compile(r"Photography, video, custom orders", re.I)
            ).first
            expect(explore_card).to_be_visible()

            # Focus preceding Hero CTA and Tab onto the Explore Services card to trigger keyboard :focus-visible
            s.page.locator("main section").first.get_by_role("link").last.focus()
            for _ in range(10):
                s.page.keyboard.press("Tab")
                if explore_card.evaluate("(el) => document.activeElement === el"):
                    break
            wait_for_animations_settled(s.page)

            card_focus = explore_card.evaluate(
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
            self.assertTrue(card_focus["isActive"], f"Keyboard Tab did not focus Home Explore card: {card_focus}")
            self.assertTrue(card_focus["matchesFV"], f"Home Explore card missing :focus-visible: {card_focus}")
            card_ratios = [
                compute_contrast_ratio(tuple(rgba), (0, 0, 0))
                for rgba in card_focus["samples"]
                if rgba[3] > 0
            ]
            self.assertTrue(card_ratios, f"No visible focus ring color sampled on Home Explore card: {card_focus}")
            self.assertGreaterEqual(
                max(card_ratios),
                3.0,
                f"Home Explore card focus ring contrast {max(card_ratios):.2f}:1 < 3.0:1: {card_focus}",
            )
            s.assert_no_runtime_errors()


if __name__ == "__main__":
    unittest.main()
