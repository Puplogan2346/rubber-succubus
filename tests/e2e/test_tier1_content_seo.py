"""Tier 1 — Content, Legal & SEO Feature Coverage.

Covers Feature Areas 7–12 (Gallery & Lightbox, FAQ Accordion + JSON-LD, Events,
Connect Hub & Forms, Legal Pages, SEO/Meta & Static Assets) with 31 distinct genuine
tests across the 6 areas.
"""

from __future__ import annotations

import io
import json
import re
import unittest
import urllib.request

from PIL import Image
from playwright.sync_api import expect

from tests.e2e.audits import audit_headings_and_landmarks, audit_layout_and_assets
from tests.e2e.harness import get_runtime
from tests.e2e.helpers import (
    COPIED_TEXT_RE,
    find_copy_button,
    goto_route,
    pass_age_gate,
    wait_raf,
)
from tests.e2e.mocks import (
    CalendarEmbedMock,
    FormspreeMock,
    MailchimpMock,
    install_site_content_override,
    load_base_site_content,
)
from tests.e2e.privacy import (
    ALL_PUBLIC_ROUTES,
    PUBLIC_LEGAL_ROUTES,
    audit_rendered_location_privacy,
)

POPULATED_GALLERY_FIXTURE = [
    {
        "id": 1,
        "type": "photo",
        "aspect": "aspect-[3/4]",
        "src": "/bg.webp",
        "alt": "Obsidian rubber suit portrait",
        "caption": "Heavy gloss studio portrait",
    },
    {
        "id": 2,
        "type": "photo",
        "aspect": "aspect-square",
        "src": "/og.png",
        "alt": "Garnet latex editorial",
        "caption": "Obsidian latex editorial",
    },
    {
        "id": 3,
        "type": "video",
        "aspect": "aspect-[4/3]",
        "src": "/bg.webp",
        "alt": "Rubber shine clip",
        "caption": "Behind the scenes gloss clip",
        "href": "https://onlyfans.com/rubber_succubus",
    },
]


class TestTier1GalleryAndLightbox(unittest.TestCase):
    """Feature Area 7: Gallery & Lightbox (5 tests)."""

    def test_01_gallery_default_empty_state_with_ctas(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/gallery")
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Portfolio", re.I))).to_be_visible()
            expect(s.page.get_by_text(re.compile(r"You can see my work on my socials", re.I))).to_be_visible()

            s.page.get_by_role("link", name=re.compile(r"My links", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/connect/?$"))

            goto_route(s.page, rt.preview_url, "/gallery")
            s.page.get_by_role("link", name=re.compile(r"See services", re.I)).click()
            expect(s.page).to_have_url(re.compile(r"/services/?$"))
            s.assert_no_runtime_errors()

    def test_02_gallery_populated_renders_photo_and_video_tiles(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"galleryItems": POPULATED_GALLERY_FIXTURE})
            goto_route(s.page, rt.dev_url, "/gallery")
            expect(s.page.get_by_role("button", name=re.compile(r"View Obsidian rubber suit portrait", re.I))).to_be_visible()
            expect(s.page.get_by_role("button", name=re.compile(r"View Garnet latex editorial", re.I))).to_be_visible()
            expect(s.page.get_by_role("link", name=re.compile(r"Rubber shine clip", re.I))).to_be_visible()

            layout = audit_layout_and_assets(s.page)
            self.assertTrue(layout["ok"], f"Populated gallery asset/layout error: {layout}")
            self.assertGreaterEqual(layout["img_count"], 3)
            s.assert_no_runtime_errors()

    def test_03_gallery_photo_click_opens_lightbox_with_counter_and_caption(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"galleryItems": POPULATED_GALLERY_FIXTURE})
            goto_route(s.page, rt.dev_url, "/gallery")
            s.page.get_by_role("button", name=re.compile(r"View Obsidian rubber suit portrait", re.I)).click()

            dialog = s.page.get_by_role("dialog")
            expect(dialog).to_be_visible()
            self.assertEqual(dialog.get_attribute("aria-modal"), "true")
            expect(dialog.get_by_text("1 / 2")).to_be_visible()
            expect(dialog.get_by_text("Heavy gloss studio portrait")).to_be_visible()
            s.assert_no_runtime_errors()

    def test_04_gallery_lightbox_next_prev_buttons_and_arrow_keys(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"galleryItems": POPULATED_GALLERY_FIXTURE})
            goto_route(s.page, rt.dev_url, "/gallery")
            s.page.get_by_role("button", name=re.compile(r"View Obsidian rubber suit portrait", re.I)).click()
            dialog = s.page.get_by_role("dialog")
            expect(dialog.get_by_text("1 / 2")).to_be_visible()

            dialog.get_by_role("button", name=re.compile(r"Next photo", re.I)).click()
            expect(dialog.get_by_text("2 / 2")).to_be_visible()
            expect(dialog.get_by_text("Obsidian latex editorial")).to_be_visible()

            dialog.get_by_role("button", name=re.compile(r"Previous photo", re.I)).click()
            expect(dialog.get_by_text("1 / 2")).to_be_visible()

            s.page.keyboard.press("ArrowRight")
            expect(dialog.get_by_text("2 / 2")).to_be_visible()
            s.page.keyboard.press("ArrowLeft")
            expect(dialog.get_by_text("1 / 2")).to_be_visible()
            s.assert_no_runtime_errors()

    def test_05_gallery_video_tile_external_link_and_touch_visible_play_badge(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True) as s:
            install_site_content_override(s.page, {"galleryItems": POPULATED_GALLERY_FIXTURE})
            goto_route(s.page, rt.dev_url, "/gallery")
            video_link = s.page.get_by_role("link", name=re.compile(r"Rubber shine clip", re.I))
            expect(video_link).to_be_visible()
            self.assertEqual(video_link.get_attribute("target"), "_blank")
            rel = (video_link.get_attribute("rel") or "").lower()
            self.assertIn("noopener", rel)
            self.assertIn("noreferrer", rel)

            # Play badge SVG inside video tile must be visible without desktop hover.
            play_eff_opacity = video_link.evaluate(
                """(anchor) => {
                    const svg = anchor.querySelector("svg");
                    if (!svg) return 0;
                    let op = 1;
                    let cur = svg;
                    while (cur && cur !== anchor) {
                        op *= parseFloat(getComputedStyle(cur).opacity || "1");
                        cur = cur.parentElement;
                    }
                    return op;
                }"""
            )
            self.assertGreater(
                play_eff_opacity,
                0.2,
                f"Video tile Play badge is invisible on mobile touch without hover (effective opacity={play_eff_opacity})",
            )
            s.assert_no_runtime_errors()


class TestTier1FAQAndJsonLD(unittest.TestCase):
    """Feature Area 8: FAQ Accordion + JSON-LD (5 tests)."""

    def test_01_faq_renders_all_seven_questions_from_site_content(self) -> None:
        rt = get_runtime()
        base = load_base_site_content()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/faq")
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"^FAQ$", re.I))).to_be_visible()
            for item in base["faqItems"]:
                expect(s.page.get_by_role("button", name=item["question"])).to_be_visible()
            s.assert_no_runtime_errors()

    def test_02_faq_accordion_single_expand_and_collapse(self) -> None:
        rt = get_runtime()
        base = load_base_site_content()
        first = base["faqItems"][0]
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/faq")
            trigger = s.page.get_by_role("button", name=first["question"])
            expect(trigger).to_have_attribute("aria-expanded", "false")
            expect(trigger).to_have_attribute("data-state", "closed")

            trigger.click()
            expect(trigger).to_have_attribute("aria-expanded", "true")
            expect(trigger).to_have_attribute("data-state", "open")
            expect(s.page.get_by_text(first["answer"])).to_be_visible()

            trigger.click()
            expect(trigger).to_have_attribute("aria-expanded", "false")
            expect(trigger).to_have_attribute("data-state", "closed")
            s.assert_no_runtime_errors()

    def test_03_faq_opening_second_item_collapses_first(self) -> None:
        rt = get_runtime()
        base = load_base_site_content()
        q1, q2 = base["faqItems"][0], base["faqItems"][1]
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/faq")
            t1 = s.page.get_by_role("button", name=q1["question"])
            t2 = s.page.get_by_role("button", name=q2["question"])
            t1.click()
            expect(t1).to_have_attribute("aria-expanded", "true")

            t2.click()
            expect(t2).to_have_attribute("aria-expanded", "true")
            expect(t1).to_have_attribute("aria-expanded", "false")
            s.assert_no_runtime_errors()

    def test_04_faq_no_nested_heading_inside_accordion_button_and_clean_hierarchy(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/faq")
            nested_count = s.page.locator("main button h1, main button h2, main button h3, main button h4, main button h5, main button h6").count()
            self.assertEqual(nested_count, 0, "Found nested heading element inside FAQ accordion <button>")
            audit = audit_headings_and_landmarks(s.page)
            self.assertTrue(audit["ok"], f"FAQ heading/landmark violations: {audit['violations']}")
            s.assert_no_runtime_errors()

    def test_05_faq_injects_valid_faqpage_jsonld_and_cleans_up_on_leave(self) -> None:
        rt = get_runtime()
        base = load_base_site_content()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/faq")
            scripts = s.page.evaluate(
                """() => Array.from(document.querySelectorAll('script[type="application/ld+json"]')).map((el) => el.textContent || "")"""
            )
            faq_schema = None
            for raw in scripts:
                parsed = json.loads(raw)
                if isinstance(parsed, dict) and parsed.get("@type") == "FAQPage":
                    faq_schema = parsed
                    break
            self.assertIsNotNone(faq_schema, "Expected FAQPage JSON-LD script on /faq")
            assert faq_schema is not None
            entities = faq_schema.get("mainEntity", [])
            self.assertEqual(len(entities), len(base["faqItems"]))
            for expected_item, entity in zip(base["faqItems"], entities):
                self.assertEqual(entity.get("name"), expected_item["question"])
                self.assertEqual(entity.get("acceptedAnswer", {}).get("text"), expected_item["answer"])

            # Navigate away and verify FAQPage JSON-LD is cleaned up after React commits route change.
            s.page.locator("nav").get_by_role("link", name=re.compile(r"^Services$", re.I)).first.click()
            expect(s.page).to_have_url(re.compile(r"/services/?$"))
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Work with me", re.I))).to_be_visible()
            s.page.wait_for_function(
                """() => Array.from(document.querySelectorAll('script[type="application/ld+json"]')).filter((el) => (el.textContent || "").includes('"FAQPage"')).length === 0""",
                timeout=8000,
            )
            s.assert_no_runtime_errors()


class TestTier1EventsPage(unittest.TestCase):
    """Feature Area 9: Events Page (5 tests)."""

    def test_01_events_default_empty_state_and_follow_on_x(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/events")
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"^Events$", re.I))).to_be_visible()
            expect(s.page.get_by_text(re.compile(r"No public dates on the calendar yet", re.I))).to_be_visible()
            x_link = s.page.get_by_role("link", name=re.compile(r"Follow me on X", re.I)).first
            expect(x_link).to_be_visible()
            self.assertIn("x.com", x_link.get_attribute("href") or "")
            self.assertEqual(x_link.get_attribute("target"), "_blank")
            self.assertIn("noopener", (x_link.get_attribute("rel") or "").lower())
            s.assert_no_runtime_errors()

    def test_02_events_renders_only_live_events_when_configured(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "upcomingEvents": [
                        {
                            "title": "Heavy Rubber Night",
                            "date": "Nov 14, 2026",
                            "time": "9:00 PM",
                            "location": "Main Studio",
                            "description": "Latex & shine meetup.",
                            "link": "https://example.com/rubber-night",
                            "live": True,
                        },
                        {
                            "title": "Hidden Draft Appearance",
                            "date": "Dec 01, 2026",
                            "time": "8:00 PM",
                            "location": "Secret",
                            "description": "Should stay hidden.",
                            "link": "https://example.com/draft",
                            "live": False,
                        },
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/events")
            expect(s.page.get_by_text("Heavy Rubber Night")).to_be_visible()
            expect(s.page.get_by_text("Main Studio")).to_be_visible()
            expect(s.page.get_by_role("link", name=re.compile(r"Details", re.I))).to_have_attribute(
                "href", "https://example.com/rubber-night"
            )
            expect(s.page.get_by_text("Hidden Draft Appearance")).to_have_count(0)
            s.assert_no_runtime_errors()

    def test_03_events_renders_themed_days_chips(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "themedDays": [
                        {"day": "Monday", "theme": "Matte Monday"},
                        {"day": "Friday", "theme": "Fetish Friday"},
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/events")
            expect(s.page.get_by_text("Matte Monday")).to_be_visible()
            expect(s.page.get_by_text("Fetish Friday")).to_be_visible()
            s.assert_no_runtime_errors()

    def test_04_events_renders_google_calendar_iframe_when_configured(self) -> None:
        rt = get_runtime()
        cal_url = "https://calendar.google.com/calendar/embed?src=rubber_test%40group.calendar.google.com"
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {"integrations": {"googleCalendarEmbedSrc": cal_url}},
            )
            CalendarEmbedMock().install(s.page)
            goto_route(s.page, rt.dev_url, "/events")
            iframe = s.page.locator('iframe[title="Rubber Succubus Events Calendar"]')
            expect(iframe).to_be_visible()
            self.assertEqual(iframe.get_attribute("src"), cal_url)
            s.assert_no_runtime_errors()

    def test_05_events_heading_hierarchy_with_live_events_and_cta(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "upcomingEvents": [
                        {
                            "title": "Rubber Social",
                            "date": "Jul 26, 2026",
                            "time": "2:00 PM",
                            "location": "Private Studio",
                            "description": "Rubber showcase and photo walk.",
                            "link": "https://example.com/rubber-social",
                            "live": True,
                        }
                    ]
                },
            )
            goto_route(s.page, rt.dev_url, "/events")
            audit = audit_headings_and_landmarks(s.page)
            self.assertTrue(audit["ok"], f"Events heading/landmark violations: {audit['violations']}")
            s.assert_no_runtime_errors()


class TestTier1ConnectHubAndForms(unittest.TestCase):
    """Feature Area 10: Connect Hub & Forms (5 tests)."""

    def test_01_connect_renders_four_live_socials_in_priority_order(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/connect")
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Find me", re.I))).to_be_visible()

            links_info = s.page.evaluate(
                r"""() => {
                    const anchors = Array.from(document.querySelectorAll('main a[target="_blank"]'))
                        .filter((a) => !a.closest("footer"));
                    return anchors.map((a) => ({
                        text: (a.innerText || "").trim(),
                        href: a.getAttribute("href") || "",
                        rel: (a.getAttribute("rel") || "").toLowerCase(),
                    })).filter((x) => /onlyfans|justfor\.fans|x\.com|linktr\.ee/i.test(x.href));
                }"""
            )
            self.assertEqual(len(links_info), 4, f"Expected 4 live social links, saw: {links_info}")
            names = [item["text"] for item in links_info]
            self.assertRegex(names[0], re.compile(r"OnlyFans", re.I))
            self.assertRegex(names[1], re.compile(r"JustFor\.Fans", re.I))
            self.assertRegex(names[2], re.compile(r"Twitter|X", re.I))
            self.assertRegex(names[3], re.compile(r"Linktree", re.I))
            for item in links_info:
                self.assertIn("noopener", item["rel"])
                self.assertIn("noreferrer", item["rel"])
            s.assert_no_runtime_errors()

    def test_02_connect_direct_email_card_and_response_time(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/connect")
            mail_link = s.page.locator('main a[href="mailto:rubbersuccubusbiz@gmail.com"]').first
            expect(mail_link).to_be_visible()
            expect(s.page.get_by_text(re.compile(r"usually reply within 48 hours", re.I))).to_be_visible()
            s.assert_no_runtime_errors()

    def test_03_connect_contact_form_mailto_fallback_confirmation_and_copy(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/connect")
            s.page.locator("#contact-name").fill("Riley Gloss")
            s.page.locator("#contact-email").fill("riley@example.com")
            s.page.locator("#contact-subject").fill("Collab inquiry")
            s.page.locator("#contact-message").fill("Would love to collaborate on a heavy rubber shoot in studio.")
            s.page.get_by_role("button", name=re.compile(r"Open email draft", re.I)).click()

            copy_btn = find_copy_button(s.page)
            expect(copy_btn).to_be_visible()
            copy_btn.click()

            writes = s.clipboard_writes()
            self.assertTrue(len(writes) >= 1, "Expected clipboard write from Connect copy button")
            self.assertIn("rubbersuccubusbiz@gmail.com", writes[-1].lower())
            self.assertIn("Collab inquiry", writes[-1])
            expect(s.page.get_by_text(COPIED_TEXT_RE).first).to_be_visible()

    def test_04_connect_contact_form_formspree_mock_200(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(s.page, {"integrations": {"formspreeFormId": "xconnect88"}})
            fs = FormspreeMock(status=200).install(s.page)
            goto_route(s.page, rt.dev_url, "/connect")

            s.page.locator("#contact-name").fill("Marcus Shine")
            s.page.locator("#contact-email").fill("marcus@example.com")
            s.page.locator("#contact-subject").fill("Studio booking")
            s.page.locator("#contact-message").fill("Looking for a two-hour rubber photography session.")
            s.page.get_by_role("button", name=re.compile(r"Send message", re.I)).click()

            expect(s.page.get_by_text(re.compile(r"Message sent", re.I))).to_be_visible()
            self.assertEqual(len(fs.requests), 1)
            self.assertEqual(fs.requests[0]["payload"]["email"], "marcus@example.com")
            self.assertEqual(fs.requests[0]["payload"]["subject"], "Studio booking")
            s.assert_no_runtime_errors()

    def test_05_connect_newsletter_mailchimp_subscribes_and_reveals_welcome_gift(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            install_site_content_override(
                s.page,
                {
                    "integrations": {
                        "mailchimpActionUrl": "https://example.us1.list-manage.com/subscribe/post?u=abc&id=def"
                    },
                    "welcomeGift": {
                        "url": "https://example.com/welcome-latex-pack",
                        "label": "Free Teaser Set",
                        "blurb": "Exclusive shots.",
                    },
                },
            )
            mc = MailchimpMock(status=200).install(s.page)
            goto_route(s.page, rt.dev_url, "/connect")

            nl_input = s.page.get_by_label(re.compile(r"Email address for newsletter", re.I))
            nl_input.scroll_into_view_if_needed()
            nl_input.fill("subscriber@example.com")
            s.page.get_by_role("button", name=re.compile(r"^Subscribe$", re.I)).click()

            expect(s.page.get_by_text(re.compile(r"Check your inbox", re.I))).to_be_visible()
            gift_link = s.page.get_by_role("link", name=re.compile(r"Free Teaser Set", re.I))
            expect(gift_link).to_be_visible()
            self.assertEqual(gift_link.get_attribute("href"), "https://example.com/welcome-latex-pack")
            self.assertEqual(len(mc.requests), 1)
            s.assert_no_runtime_errors()


class TestTier1LegalPages(unittest.TestCase):
    """Feature Area 11: Legal Pages (5 tests)."""

    def test_01_legal_privacy_renders_heading_title_and_review_contact(self) -> None:
        rt = get_runtime()
        with rt.new_context(age_verified=False) as s:
            goto_route(s.page, rt.preview_url, "/privacy")
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Privacy Policy", re.I))).to_be_visible()
            self.assertEqual(s.page.title(), "Privacy Policy — Rubber Succubus")
            expect(s.page.locator('main a[href="mailto:rubbersuccubusbiz@gmail.com"]').first).to_be_visible()
            s.assert_no_runtime_errors()

    def test_02_legal_terms_renders_heading_title_and_review_contact(self) -> None:
        rt = get_runtime()
        with rt.new_context(age_verified=False) as s:
            goto_route(s.page, rt.preview_url, "/terms")
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Terms of Service", re.I))).to_be_visible()
            self.assertEqual(s.page.title(), "Terms of Service — Rubber Succubus")
            expect(s.page.locator('main a[href="mailto:rubbersuccubusbiz@gmail.com"]').first).to_be_visible()
            s.assert_no_runtime_errors()

    def test_03_legal_2257_renders_heading_title_and_review_contact(self) -> None:
        rt = get_runtime()
        with rt.new_context(age_verified=False) as s:
            goto_route(s.page, rt.preview_url, "/2257")
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"18 U\.S\.C\. § 2257 Statement", re.I))).to_be_visible()
            self.assertEqual(s.page.title(), "18 U.S.C. § 2257 Statement — Rubber Succubus")
            expect(s.page.locator('main a[href="mailto:rubbersuccubusbiz@gmail.com"]').first).to_be_visible()
            s.assert_no_runtime_errors()

    def test_04_legal_pages_emit_noindex_meta_and_remove_on_navigation(self) -> None:
        rt = get_runtime()
        with rt.new_context(age_verified=True) as s:
            for path in ("/privacy", "/terms", "/2257"):
                goto_route(s.page, rt.preview_url, path)
                robots = s.page.locator('meta[name="robots"]').get_attribute("content") or ""
                self.assertIn("noindex", robots.lower(), f"Expected noindex on {path}, got {robots!r}")

            s.page.locator("nav").get_by_text(re.compile(r"Rubber Succubus", re.I)).first.click()
            expect(s.page).to_have_url(re.compile(r"/$"))
            expect(s.page.get_by_role("heading", level=1, name=re.compile(r"Rubber Succubus", re.I))).to_be_visible()
            expect(s.page.locator('meta[name="robots"]')).to_have_count(0)
            s.assert_no_runtime_errors()

    def test_05_footer_legal_links_navigate_spa_to_all_three_routes(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/")
            s.page.evaluate("() => { window.__spaMarker = 'legal-nav-ok'; }")
            legal_routes = [
                ("Privacy", "/privacy", re.compile(r"Privacy Policy", re.I)),
                ("Terms", "/terms", re.compile(r"Terms of Service", re.I)),
                ("2257", "/2257", re.compile(r"18 U\.S\.C\. § 2257 Statement", re.I)),
            ]
            for label, expected_path, expected_heading in legal_routes:
                footer = s.page.locator("footer")
                footer.scroll_into_view_if_needed()
                footer.get_by_role("link", name=re.compile(rf"^{re.escape(label)}$", re.I)).click()
                expect(s.page).to_have_url(re.compile(rf"{re.escape(expected_path)}/?$"))
                expect(s.page.locator('[aria-busy="true"]')).to_have_count(0)
                expect(s.page.get_by_role("heading", level=1, name=expected_heading)).to_be_visible()
                self.assertEqual(s.page.evaluate("() => window.__spaMarker"), "legal-nav-ok")
            s.assert_no_runtime_errors()


class TestTier1SeoMetaAndAssets(unittest.TestCase):
    """Feature Area 12: SEO, Meta & Static Assets (6 tests)."""

    def test_01_index_html_dark_class_rta_adult_meta_and_apple_touch_icon(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/")
            info = s.page.evaluate(
                """() => ({
                    lang: document.documentElement.getAttribute("lang"),
                    hasDark: document.documentElement.classList.contains("dark"),
                    ratings: Array.from(document.querySelectorAll('meta[name="rating"]')).map((m) => m.getAttribute("content")),
                    appleIcon: document.querySelector('link[rel="apple-touch-icon"]')?.getAttribute("href") || null,
                })"""
            )
            self.assertEqual(info["lang"], "en")
            self.assertTrue(info["hasDark"], '<html class="dark"> missing')
            self.assertIn("adult", [str(r).lower() for r in info["ratings"]])
            self.assertTrue(any("RTA-5042-1996-1400-1577-RTA" in str(r) for r in info["ratings"]))
            self.assertEqual(info["appleIcon"], "/apple-touch-icon.png")
            s.assert_no_runtime_errors()

    def test_02_index_html_og_twitter_and_jsonld_sameas_includes_onlyfans_and_jff(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/")
            meta = s.page.evaluate(
                """() => {
                    const getMeta = (sel) => document.querySelector(sel)?.getAttribute("content") || "";
                    const ld = Array.from(document.querySelectorAll('script[type="application/ld+json"]'))
                        .map((el) => { try { return JSON.parse(el.textContent || "{}"); } catch { return {}; } });
                    return {
                        ogTitle: getMeta('meta[property="og:title"]'),
                        ogDesc: getMeta('meta[property="og:description"]'),
                        ogImage: getMeta('meta[property="og:image"]'),
                        ogImageAlt: getMeta('meta[property="og:image:alt"]'),
                        twCard: getMeta('meta[name="twitter:card"]'),
                        twTitle: getMeta('meta[name="twitter:title"]'),
                        twDesc: getMeta('meta[name="twitter:description"]'),
                        twImage: getMeta('meta[name="twitter:image"]'),
                        ld,
                    };
                }"""
            )
            self.assertTrue(meta["ogTitle"])
            self.assertTrue(meta["ogDesc"])
            self.assertIn("/og.png", meta["ogImage"])
            self.assertTrue(meta["ogImageAlt"], "Missing meta[property='og:image:alt']")
            self.assertEqual(meta["twCard"], "summary_large_image")
            self.assertTrue(meta["twTitle"], "Missing twitter:title")
            self.assertTrue(meta["twDesc"], "Missing twitter:description")
            self.assertIn("/og.png", meta["twImage"], "Missing twitter:image")

            same_as_urls: list[str] = []
            for block in meta["ld"]:
                graph = block.get("@graph", [block]) if isinstance(block, dict) else []
                for node in graph:
                    if isinstance(node, dict) and isinstance(node.get("sameAs"), list):
                        same_as_urls.extend(str(u) for u in node["sameAs"])
            self.assertTrue(any("onlyfans.com" in u.lower() for u in same_as_urls), f"OnlyFans missing from JSON-LD sameAs: {same_as_urls}")
            self.assertTrue(any("justfor.fans" in u.lower() for u in same_as_urls), f"JustFor.Fans missing from JSON-LD sameAs: {same_as_urls}")
            s.assert_no_runtime_errors()

    def test_03_per_route_use_page_meta_updates_title_description_canonical_and_og_url(self) -> None:
        rt = get_runtime()
        routes = [
            ("/", "Rubber Succubus", "https://rubbersuccubus.com/"),
            ("/services", "Services — Rubber Succubus", "https://rubbersuccubus.com/services"),
            ("/gallery", "Portfolio — Rubber Succubus", "https://rubbersuccubus.com/gallery"),
            ("/faq", "FAQ — Rubber Succubus", "https://rubbersuccubus.com/faq"),
            ("/events", "Events — Rubber Succubus", "https://rubbersuccubus.com/events"),
            ("/connect", "Connect — Rubber Succubus", "https://rubbersuccubus.com/connect"),
            ("/custom-order", "Custom Order — Rubber Succubus", "https://rubbersuccubus.com/custom-order"),
        ]
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            for path, expected_title, expected_url in routes:
                with self.subTest(route=path):
                    goto_route(s.page, rt.preview_url, path)
                    expect(s.page).to_have_title(expected_title)
                    desc = s.page.locator('meta[name="description"]').get_attribute("content") or ""
                    canonical = s.page.locator('link[rel="canonical"]').get_attribute("href") or ""
                    og_url = s.page.locator('meta[property="og:url"]').get_attribute("content") or ""
                    self.assertTrue(len(desc.strip()) >= 20, f"Meta description too short on {path}: {desc!r}")
                    self.assertEqual(canonical.rstrip("/"), expected_url.rstrip("/"))
                    self.assertEqual(og_url.rstrip("/"), expected_url.rstrip("/"))
            s.assert_no_runtime_errors()

    def test_04_public_static_assets_serve_200_with_valid_dimensions(self) -> None:
        rt = get_runtime()
        base_url = rt.preview_url

        # Raster image assets decoded with Pillow
        for asset, min_w, min_h in [
            ("/bg.webp", 800, 400),
            ("/og.png", 1200, 630),
            ("/apple-touch-icon.png", 180, 180),
        ]:
            with self.subTest(asset=asset):
                with urllib.request.urlopen(f"{base_url}{asset}", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    raw = resp.read()
                with Image.open(io.BytesIO(raw)) as img:
                    w, h = img.size
                    self.assertGreaterEqual(w, min_w, f"{asset} width {w} < {min_w}")
                    self.assertGreaterEqual(h, min_h, f"{asset} height {h} < {min_h}")

        # Vector favicon
        with urllib.request.urlopen(f"{base_url}/favicon.svg", timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            svg_text = resp.read().decode("utf-8")
            self.assertIn("<svg", svg_text.lower())

    def test_05_public_footer_never_exposes_native_admin_button(self) -> None:
        rt = get_runtime()
        with rt.new_context(viewport={"width": 1440, "height": 900}) as s:
            goto_route(s.page, rt.preview_url, "/")
            footer = s.page.locator("footer")
            expect(footer).to_be_visible()
            expect(footer.get_by_role("button", name=re.compile(r"^Admin$", re.I))).to_have_count(0)
            expect(footer.get_by_role("link", name=re.compile(r"^Admin$", re.I))).to_have_count(0)
            s.assert_no_runtime_errors()

    def test_06_rendered_public_routes_contain_zero_location_mentions_while_allowing_sfw(self) -> None:
        rt = get_runtime()
        with rt.new_context(
            viewport={"width": 1440, "height": 900},
            reduced_motion="reduce",
            age_verified=False,
        ) as s:
            # Phase A: Pre-AgeGate legal bypass routes (/privacy, /terms, /2257)
            for path in PUBLIC_LEGAL_ROUTES:
                with self.subTest(phase="pre_age_gate_legal", route=path):
                    goto_route(s.page, rt.preview_url, path)
                    expect(s.page.get_by_role("dialog")).to_have_count(0)
                    res = audit_rendered_location_privacy(s.page)
                    self.assertGreaterEqual(
                        len(res["body_text"].strip()),
                        40,
                        f"Unexpectedly empty body text on pre-gate {path}: {res['body_text']!r}",
                    )
                    self.assertGreaterEqual(
                        res["meta_count"],
                        5,
                        f"Expected >= 5 head <meta> tags on pre-gate {path}, saw {res['meta_count']}",
                    )
                    self.assertTrue(
                        res["ok"],
                        f"Forbidden location mention(s) on pre-gate {path}: {res['violations']}",
                    )

            # Phase B: Pre-AgeGate '/' (AgeGate modal copy + head meta + JSON-LD)
            with self.subTest(phase="pre_age_gate_dialog", route="/"):
                goto_route(s.page, rt.preview_url, "/")
                expect(s.page.get_by_role("dialog")).to_be_visible()
                gate_res = audit_rendered_location_privacy(s.page)
                self.assertGreaterEqual(len(gate_res["body_text"].strip()), 40)
                self.assertGreaterEqual(gate_res["meta_count"], 5)
                self.assertTrue(
                    gate_res["ok"],
                    f"Forbidden location mention(s) on pre-gate /: {gate_res['violations']}",
                )

            pass_age_gate(s.page)

            # Phase C: Post-AgeGate all 11 public routes
            for path in ALL_PUBLIC_ROUTES:
                with self.subTest(phase="post_age_gate", route=path):
                    if path != "/":
                        goto_route(s.page, rt.preview_url, path)
                    s.page.evaluate(
                        """async () => {
                            const step = Math.max(300, Math.floor(window.innerHeight * 0.7));
                            const maxH = document.body.scrollHeight;
                            for (let y = 0; y <= maxH; y += step) {
                                window.scrollTo({ top: y, behavior: "instant" });
                                await new Promise((r) => requestAnimationFrame(r));
                            }
                            window.scrollTo({ top: maxH, behavior: "instant" });
                            await new Promise((r) => requestAnimationFrame(r));
                            window.scrollTo({ top: 0, behavior: "instant" });
                            await new Promise((r) => requestAnimationFrame(r));
                        }"""
                    )
                    wait_raf(s.page, 2)
                    res = audit_rendered_location_privacy(s.page)
                    self.assertGreaterEqual(
                        len(res["body_text"].strip()),
                        40,
                        f"Unexpectedly empty body text on {path}: {res['body_text']!r}",
                    )
                    self.assertGreaterEqual(
                        res["meta_count"],
                        5,
                        f"Expected >= 5 head <meta> tags on {path}, saw {res['meta_count']}",
                    )
                    if path == "/services":
                        self.assertRegex(
                            res["body_text"],
                            re.compile(r"\bSFW\b"),
                            "Expected harmless 'SFW' copy rendered on /services to confirm zero false positive",
                        )
                    if path == "/faq":
                        self.assertGreaterEqual(
                            res["jsonld_count"],
                            2,
                            f"Expected WebSite/Person + FAQPage JSON-LD scripts on /faq, saw {res['jsonld_count']}",
                        )
                    self.assertTrue(
                        res["ok"],
                        f"Forbidden location mention(s) on {path}: {res['violations']}",
                    )

            s.assert_no_runtime_errors()


if __name__ == "__main__":
    unittest.main()
