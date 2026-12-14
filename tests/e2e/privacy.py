"""Dedicated negative-assertion location-privacy guard for Rubber Succubus E2E tests.

Mirrors `client/src/config/privacy.test.ts` at rendered-DOM runtime while keeping
`tests/e2e/audits.py` untouched and isolating negative-assertion detector regexes
in a single dedicated module (never used as display copy or test fixtures).
"""

from __future__ import annotations

import re
from typing import Any

from playwright.sync_api import Page

# ---------------------------------------------------------------------------
# Negative-Assertion Location-Privacy Guard (mirrors client/src/config/privacy.test.ts)
# AUDIT NOTE: These regex patterns and self-check test vectors exist EXCLUSIVELY
# as negative-assertion detectors proving rendered public pages contain ZERO
# forbidden location mentions. They are NEVER rendered or used as fixtures.
# ---------------------------------------------------------------------------
FORBIDDEN_LOCATION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("San Francisco", re.compile(r"\bsan\s*francisco\b", re.I)),
    ("SF", re.compile(r"\bsf\b", re.I)),
    ("SoMa", re.compile(r"\bsoma\b", re.I)),
    ("California", re.compile(r"\bcalifornia\b", re.I)),
    ("Bay Area", re.compile(r"\bbay\s*area\b", re.I)),
    ("Folsom", re.compile(r"\bfolsom\b", re.I)),
    ("Dore Alley", re.compile(r"\bdore(?:\s*alley)?\b", re.I)),
    ("Up Your Alley", re.compile(r"\bup\s+your\s+alley\b", re.I)),
    ("Oakland", re.compile(r"\boakland\b", re.I)),
)

PUBLIC_LEGAL_ROUTES: tuple[str, ...] = ("/privacy", "/terms", "/2257")
PUBLIC_GATED_ROUTES: tuple[str, ...] = (
    "/",
    "/services",
    "/gallery",
    "/faq",
    "/events",
    "/connect",
    "/custom-order",
    "/checkout/photography",
)
ALL_PUBLIC_ROUTES: tuple[str, ...] = PUBLIC_GATED_ROUTES + PUBLIC_LEGAL_ROUTES


def find_forbidden_location_mentions(text: str) -> list[dict[str, str]]:
    """Return every forbidden location regex match found in `text` (preserving harmless 'SFW')."""
    if not text:
        return []
    findings: list[dict[str, str]] = []
    for label, pattern in FORBIDDEN_LOCATION_PATTERNS:
        for match in pattern.finditer(text):
            start = max(0, match.start() - 25)
            end = min(len(text), match.end() + 25)
            findings.append(
                {
                    "label": label,
                    "match": match.group(0),
                    "snippet": text[start:end].strip(),
                }
            )
    return findings


def audit_rendered_location_privacy(page: Page) -> dict[str, Any]:
    """Audit rendered title, body text, head meta, canonical link, JSON-LD blocks,
    and visible DOM attributes on the current page for forbidden location mentions.

    Intentionally excludes `<script src>`, `<link rel="modulepreload" href>`, and
    `<link rel="stylesheet" href>` so Rollup content hashes never cause false positives.
    """
    snapshot = page.evaluate(
        r"""() => {
            const isVisible = (el) => {
                let cur = el;
                while (cur && cur.nodeType === 1) {
                    const cs = getComputedStyle(cur);
                    if (cs.display === "none" || cs.visibility === "hidden") return false;
                    cur = cur.parentElement;
                }
                return true;
            };

            const meta = [];
            for (const el of document.querySelectorAll("meta[content]")) {
                const content = (el.getAttribute("content") || "").trim();
                if (!content) continue;
                const key =
                    el.getAttribute("name")
                    || el.getAttribute("property")
                    || el.getAttribute("http-equiv")
                    || "meta";
                meta.push({ key, content });
            }

            const canonicalEl = document.querySelector('link[rel="canonical"]');
            const canonical = canonicalEl ? (canonicalEl.getAttribute("href") || "").trim() : "";

            const jsonld = Array.from(document.querySelectorAll('script[type="application/ld+json"]'))
                .map((el) => (el.textContent || "").trim())
                .filter(Boolean);

            const attributes = [];
            const pushAttr = (el, attrName) => {
                if (!isVisible(el)) return;
                const val = (el.getAttribute(attrName) || "").trim();
                if (!val) return;
                attributes.push({
                    surface: `${el.tagName.toLowerCase()}[${attrName}]`,
                    value: val,
                });
            };

            for (const el of document.querySelectorAll("a[href], area[href]")) {
                pushAttr(el, "href");
            }
            for (const el of document.querySelectorAll("img[alt]")) {
                pushAttr(el, "alt");
            }
            for (const el of document.querySelectorAll("[aria-label]")) {
                pushAttr(el, "aria-label");
            }
            for (const el of document.querySelectorAll("input[placeholder], textarea[placeholder]")) {
                pushAttr(el, "placeholder");
            }

            return {
                title: document.title || "",
                body_text: document.body ? (document.body.innerText || "") : "",
                meta,
                canonical,
                jsonld,
                attributes,
            };
        }"""
    )

    violations: list[dict[str, str]] = []

    def _scan(surface: str, value: str) -> None:
        for finding in find_forbidden_location_mentions(value):
            violations.append(
                {
                    "surface": surface,
                    "label": finding["label"],
                    "match": finding["match"],
                    "snippet": finding["snippet"],
                }
            )

    _scan("document.title", snapshot["title"])
    _scan("body.innerText", snapshot["body_text"])
    for entry in snapshot["meta"]:
        _scan(f"meta[{entry['key']}]", entry["content"])
    if snapshot["canonical"]:
        _scan("link[canonical]", snapshot["canonical"])
    for idx, block in enumerate(snapshot["jsonld"]):
        _scan(f"jsonld[{idx}]", block)
    for attr in snapshot["attributes"]:
        _scan(attr["surface"], attr["value"])

    return {
        "ok": len(violations) == 0,
        "violations": violations,
        "title": snapshot["title"],
        "body_text": snapshot["body_text"],
        "meta_count": len(snapshot["meta"]),
        "jsonld_count": len(snapshot["jsonld"]),
        "attr_count": len(snapshot["attributes"]),
    }


def verify_location_privacy_matcher() -> tuple[bool, str]:
    """Self-check verifying every forbidden pattern rejects its target while allowing 'SFW'."""
    positive_vectors: tuple[tuple[str, str], ...] = (
        ("Based in San Francisco", "San Francisco"),
        ("SF studio", "SF"),
        ("Available in sf, weekends", "SF"),
        ("Event (SF) night", "SF"),
        ("SoMa leather bar", "SoMa"),
        ("Northern California", "California"),
        ("Bay Area shoots", "Bay Area"),
        ("Folsom street weekend", "Folsom"),
        ("Dore Alley afterparty", "Dore Alley"),
        ("https://example.com/dore", "Dore Alley"),
        ("Up Your Alley weekend", "Up Your Alley"),
        ("Oakland warehouse", "Oakland"),
    )
    allowed_vectors: tuple[str, ...] = (
        "SFW teaser sets & promo clips",
        "Keep email copy SFW and discreet.",
        "Rubber Succubus — custom latex studio",
        "Adore high-gloss black latex.",
    )

    errors: list[str] = []
    covered_labels: set[str] = set()

    for sample, expected_label in positive_vectors:
        matches = find_forbidden_location_mentions(sample)
        labels = [m["label"] for m in matches]
        if expected_label not in labels:
            errors.append(f"positive missed {expected_label!r} for {sample!r} (got {labels})")
        else:
            covered_labels.add(expected_label)

    for sample in allowed_vectors:
        matches = find_forbidden_location_mentions(sample)
        if matches:
            errors.append(f"false positive on {sample!r}: {matches}")

    expected_all_labels = {label for label, _ in FORBIDDEN_LOCATION_PATTERNS}
    uncovered = sorted(expected_all_labels - covered_labels)
    if uncovered:
        errors.append(f"patterns without self-check vector: {uncovered}")

    if errors:
        return False, "; ".join(errors)
    return (
        True,
        f"{len(FORBIDDEN_LOCATION_PATTERNS)} patterns, {len(positive_vectors)} positive + "
        f"{len(allowed_vectors)} allowed vectors (SFW preserved)",
    )
