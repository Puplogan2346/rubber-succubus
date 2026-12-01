"""Shared opaque-box locator and interaction helpers for Rubber Succubus E2E tests.

Uses semantic ARIA roles, labels, and resilient regular expressions (matching both
straight and curly apostrophes) so tests enforce real requirements without brittle
exact-sentence or CSS-class coupling.
"""

from __future__ import annotations

import re
from typing import Any

from playwright.sync_api import Locator, Page, TimeoutError as PlaywrightTimeoutError, expect

AGE_CONFIRM_RE = re.compile(r"I['’]m 18 or older", re.I)
COPY_BTN_RE = re.compile(r"copy", re.I)
COPIED_TEXT_RE = re.compile(r"copied", re.I)
BOUNDARIES_RE = re.compile(r"boundar|limit", re.I)
WAITLIST_CLOSED_CTA_RE = re.compile(
    r"waitlist|join|inquir|closed|notify|request|message|contact|ask|availability|check|interest|touch|email|reach|booking",
    re.I,
)
ADMIN_SAVED_RE = re.compile(
    r"Saved\s*✓|deploying to the website|Deploy should be live",
    re.I,
)

STANDARD_FORMATS = frozenset({"photo set", "video", "social content", "something else"})
STANDARD_VIBES = frozenset(
    {"shiny", "dark", "playful", "sensual", "dominant", "soft", "chaotic", "elegant"}
)


def wait_raf(page: Page, frames: int = 2) -> None:
    """Wait N browser animation frames without artificial wall-clock sleeping."""
    page.evaluate(
        """(n) => new Promise((resolve) => {
            let count = 0;
            const step = () => {
                count += 1;
                if (count >= n) resolve();
                else requestAnimationFrame(step);
            };
            requestAnimationFrame(step);
        })""",
        frames,
    )


def wait_for_animations_settled(page: Page, timeout_ms: int = 2500) -> None:
    """Wait for active Framer Motion entrance/reveal opacity animations and finite running
    Web Animations on visible elements inside `#root` to settle, followed by 2 rAF frames.

    Bounded anti-tautology design:
    - Does NOT match static CSS opacity classes (e.g. Tailwind `opacity-30`), so static
      contrast defects are audited immediately once real entrance fades finish.
    - If `timeout_ms` elapses (e.g. a genuinely stuck or fault-injected inline
      `style="opacity: 0.3"`), catches `PlaywrightTimeoutError` cleanly and returns so
      subsequent `audit_wcag_aa_contrast(page)` STILL executes and fails on the defect.
    """
    try:
        page.wait_for_function(
            """() => {
                const root = document.getElementById('root');
                if (!root) return false;

                const isRelevant = (el) => {
                    if (!(el instanceof Element)) return false;
                    if (!root.contains(el)) return false;
                    if (el.closest('[aria-hidden="true"]')) return false;
                    const cs = getComputedStyle(el);
                    if (
                        cs.display === 'none'
                        || cs.visibility === 'hidden'
                        || cs.pointerEvents === 'none'
                    ) {
                        return false;
                    }
                    const r = el.getBoundingClientRect();
                    return r.width > 0 && r.height > 0;
                };

                const opacityEls = root.querySelectorAll('[style*="opacity"]');
                for (const el of opacityEls) {
                    if (!isRelevant(el)) continue;
                    const op = parseFloat(getComputedStyle(el).opacity || '1');
                    if (Number.isFinite(op) && op < 0.99) {
                        return false;
                    }
                }

                if (typeof document.getAnimations === 'function') {
                    for (const anim of document.getAnimations()) {
                        if (anim.playState !== 'running') continue;
                        const effect = anim.effect;
                        if (!effect) continue;
                        const timing =
                            typeof effect.getTiming === 'function' ? effect.getTiming() : null;
                        if (timing && !Number.isFinite(timing.iterations)) continue;
                        const target = effect.target;
                        if (!target || !isRelevant(target)) continue;
                        return false;
                    }
                }

                return true;
            }""",
            timeout=timeout_ms,
        )
    except PlaywrightTimeoutError:
        pass
    wait_raf(page, 2)


def wait_for_route_ready(page: Page, timeout_ms: int = 15_000) -> None:
    """Wait for a lazy-loaded React <Suspense> route to mount with a visible heading."""
    page.wait_for_function(
        """() => {
            const root = document.getElementById('root');
            if (!root || root.children.length === 0) return false;
            if (document.querySelector('[aria-busy="true"]')) return false;
            const headings = root.querySelectorAll('h1, h2');
            for (const el of headings) {
                const style = getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden') continue;
                const rect = el.getBoundingClientRect();
                if (rect.width > 0 && rect.height > 0) return true;
            }
            return false;
        }""",
        timeout=timeout_ms,
    )
    wait_raf(page, 2)


def goto_route(page: Page, base_url: str, path: str) -> None:
    """Navigate to an app route and wait for lazy route chunks (h1/h2 or dialog) to mount."""
    target = f"{base_url.rstrip('/')}{path}"
    page.goto(target, wait_until="domcontentloaded")
    page.wait_for_function(
        """() => {
            const r = document.getElementById('root');
            if (!r || r.childElementCount === 0) return false;
            if (document.querySelector('[role="dialog"]')) return true;
            if (document.querySelector('[aria-busy="true"]')) return false;
            return Boolean(document.querySelector('h1, h2'));
        }""",
        timeout=12000,
    )
    wait_raf(page, 2)


def pass_age_gate(page: Page) -> None:
    """Confirm the 18+ AgeGate dialog and wait for lazy <Suspense> route chunks to mount."""
    dialog = page.get_by_role("dialog")
    expect(dialog).to_be_visible()
    confirm_btn = dialog.get_by_role("button", name=AGE_CONFIRM_RE)
    expect(confirm_btn).to_be_visible()
    confirm_btn.click()
    expect(dialog).to_be_hidden()
    page.wait_for_function(
        """() => {
            if (document.querySelector('[aria-busy="true"]')) return false;
            return Boolean(document.querySelector('h1, h2'));
        }""",
        timeout=12000,
    )
    wait_raf(page, 2)


def find_service_cta(page: Page, name_re: re.Pattern[str]) -> Locator:
    """Locate a service CTA inside <main> by scoping to the card holding <h2> matching
    name_re (resilient to waitlist/closed CTA wording changes), falling back to link/button name.
    """
    main = page.locator("main")
    heading = main.get_by_role("heading", level=2, name=name_re)
    if heading.count() > 0:
        card = heading.first.locator("xpath=ancestor::*[.//a or .//button][1]")
        cta = card.locator("a[href], button").first
        if cta.count() > 0:
            return cta
    return main.get_by_role("link", name=name_re).or_(main.get_by_role("button", name=name_re)).first


def find_copy_button(page: Page) -> Locator:
    """Find the one-click copy-to-clipboard fallback button rendered after mailto submit."""
    return page.locator("main").get_by_role("button", name=COPY_BTN_RE).first


def find_gear_chip_buttons(page: Page) -> list[dict[str, Any]]:
    """Inspect Step 1 toggle buttons (`aria-pressed`) on `/custom-order` and return those
    representing optional gay-rubber/latex gear chips (distinct from format cards and vibes).

    Extracts distinct DOM text nodes via `document.createTreeWalker` (preserving original
    DOM casing untouched by CSS `text-transform: uppercase`) alongside `btn.innerText`
    first line so multi-`<p>` Format cards split cleanly and are never misclassified.
    """
    raw = page.evaluate(
        r"""({ formats, vibes }) => {
            const buttons = Array.from(document.querySelectorAll('main button[aria-pressed]'));
            const gear = [];
            for (let i = 0; i < buttons.length; i++) {
                const btn = buttons[i];
                const cs = getComputedStyle(btn);
                if (cs.display === "none" || cs.visibility === "hidden") continue;
                const renderedFirst = (btn.innerText || "").trim().split("\n").map((s) => s.trim()).filter(Boolean)[0] || "";
                const textParts = [];
                const tw = document.createTreeWalker(btn, NodeFilter.SHOW_TEXT);
                while (tw.nextNode()) {
                    const part = (tw.currentNode.nodeValue || "").trim();
                    if (part) textParts.push(part);
                }
                const firstLine = textParts[0] || renderedFirst;
                const firstLower = firstLine.toLowerCase();
                const renderedLower = renderedFirst.toLowerCase();
                if (
                    !firstLower
                    || formats.includes(firstLower)
                    || vibes.includes(firstLower)
                    || formats.includes(renderedLower)
                    || vibes.includes(renderedLower)
                ) continue;
                gear.push({ index: i, label: firstLine, pressed: btn.getAttribute("aria-pressed") });
            }
            return gear;
        }""",
        {"formats": sorted(STANDARD_FORMATS), "vibes": sorted(STANDARD_VIBES)},
    )
    return list(raw)


def find_boundaries_field(page: Page) -> Locator:
    """Locate the dedicated boundaries / hard-limits input or textarea on CustomOrder Step 2."""
    by_label = page.get_by_label(BOUNDARIES_RE)
    if by_label.count() > 0:
        return by_label.first
    by_placeholder = page.get_by_placeholder(BOUNDARIES_RE)
    if by_placeholder.count() > 0:
        return by_placeholder.first
    return page.locator(
        'input[id*="boundar" i], textarea[id*="boundar" i], '
        'input[id*="limit" i], textarea[id*="limit" i], '
        'input[name*="boundar" i], textarea[name*="boundar" i]'
    ).first


def assert_invalid_input_described_by_visible_error(page: Page, field: Locator) -> None:
    """Verify an invalid form control has aria-invalid="true" and aria-describedby
    referencing a visible non-empty error message element.
    """
    expect(field).to_have_attribute("aria-invalid", "true")
    described_by = (field.get_attribute("aria-describedby") or "").strip()
    if not described_by:
        raise AssertionError("Invalid form control is missing aria-describedby attribute.")
    ids = [tok for tok in described_by.split() if tok]
    for err_id in ids:
        err_el = page.locator(f'[id="{err_id}"]')
        if err_el.count() > 0 and err_el.first.is_visible() and (err_el.first.inner_text() or "").strip():
            return
    raise AssertionError(
        f"aria-describedby={described_by!r} did not reference a visible non-empty error element."
    )


def expand_admin_section(page: Page, section_name_re: re.Pattern[str]) -> Locator:
    """Expand an accordion/collapsible section inside `<main>` on `/admin`."""
    btn = page.locator("main").get_by_role("button", name=section_name_re).first
    expect(btn).to_be_visible()
    expanded = btn.get_attribute("aria-expanded")
    if expanded != "true":
        btn.click()
        wait_raf(page, 2)
    return btn


def click_admin_tab(page: Page, tab_name_re: re.Pattern[str]) -> Locator:
    """Switch between `Content` and `Raw JSON` tabs inside `<main>` on `/admin`."""
    main = page.locator("main")
    tab = main.get_by_role("tab", name=tab_name_re).or_(main.get_by_role("button", name=tab_name_re)).first
    expect(tab).to_be_visible()
    tab.click()
    wait_raf(page, 2)
    return tab


def assert_focus_trapped_in_dialog(page: Page, dialog_selector: str, steps: int = 8) -> None:
    """Verify Tab and Shift+Tab keep document.activeElement trapped inside dialog_selector."""
    for direction in ("Tab", "Shift+Tab"):
        for _ in range(steps):
            page.keyboard.press(direction)
            inside = page.evaluate(
                """(sel) => {
                    const dlg = document.querySelector(sel);
                    const active = document.activeElement;
                    return Boolean(dlg && active && dlg.contains(active));
                }""",
                dialog_selector,
            )
            if not inside:
                active_desc = page.evaluate(
                    "() => { const a = document.activeElement; return a ? (a.tagName + '#' + a.id + '.' + a.className) : 'null'; }"
                )
                raise AssertionError(
                    f"Focus escaped dialog {dialog_selector!r} after pressing {direction}: "
                    f"activeElement={active_desc}"
                )


def scroll_to_reveal_all(page: Page) -> None:
    """Scroll down the page in viewport-sized increments so Framer Motion whileInView
    sections settle into view, then scroll back to top.
    """
    page.evaluate(
        """async () => {
            const step = Math.max(300, Math.floor(window.innerHeight * 0.7));
            const maxH = document.body.scrollHeight;
            for (let y = 0; y <= maxH; y += step) {
                window.scrollTo({ top: y, behavior: "instant" });
                await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
            }
            window.scrollTo({ top: maxH, behavior: "instant" });
            await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
            window.scrollTo({ top: 0, behavior: "instant" });
            await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
        }"""
    )
    wait_for_animations_settled(page)
