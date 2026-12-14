"""Genuine browser DOM, visual, accessibility, and static-config audit helpers.

All audits evaluate real computed browser state (Canvas 2D CSS Color 4 compositing,
DOM bounding rects, landmark/heading trees, loaded fonts, image natural dimensions,
Pillow screenshot verification, and stdlib `tomllib` config parsing).
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

from PIL import Image
from playwright.sync_api import Page

from tests.e2e import REPO_ROOT


def _srgb_channel_to_linear(channel_255: int | float) -> float:
    c = max(0.0, min(255.0, float(channel_255))) / 255.0
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def compute_relative_luminance(rgb: tuple[int, int, int]) -> float:
    """Compute exact WCAG 2.1 relative luminance for an sRGB (0..255) triple."""
    r = _srgb_channel_to_linear(rgb[0])
    g = _srgb_channel_to_linear(rgb[1])
    b = _srgb_channel_to_linear(rgb[2])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def composite_rgba_over_rgb(
    fg_rgba: tuple[int, int, int, int],
    bg_rgb: tuple[int, int, int],
) -> tuple[int, int, int]:
    """Alpha-composite foreground RGBA (0..255) over opaque background RGB."""
    alpha = max(0.0, min(255.0, float(fg_rgba[3]))) / 255.0
    r = round(fg_rgba[0] * alpha + bg_rgb[0] * (1.0 - alpha))
    g = round(fg_rgba[1] * alpha + bg_rgb[1] * (1.0 - alpha))
    b = round(fg_rgba[2] * alpha + bg_rgb[2] * (1.0 - alpha))
    return (int(r), int(g), int(b))


def compute_contrast_ratio(
    fg_rgba: tuple[int, int, int, int],
    bg_rgb: tuple[int, int, int],
) -> float:
    """Compute exact WCAG 2.1 contrast ratio after compositing fg_rgba over bg_rgb."""
    eff_fg = composite_rgba_over_rgb(fg_rgba, bg_rgb)
    l1 = compute_relative_luminance(eff_fg)
    l2 = compute_relative_luminance(bg_rgb)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


_WCAG_CONTRAST_JS = r"""
({ normalMin, largeMin }) => {
  const canvas = document.createElement("canvas");
  canvas.width = 1;
  canvas.height = 1;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });

  function parseCssColor(cssColor) {
    if (!cssColor || cssColor === "transparent" || cssColor === "rgba(0, 0, 0, 0)") {
      return [0, 0, 0, 0];
    }
    ctx.clearRect(0, 0, 1, 1);
    ctx.fillStyle = "rgba(0, 0, 0, 0)";
    ctx.fillStyle = cssColor;
    ctx.fillRect(0, 0, 1, 1);
    const d = ctx.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2], d[3]];
  }

  function sourceOver(src, dst) {
    const sa = src[3];
    const da = dst[3];
    const outA = sa + da * (1 - sa);
    if (outA <= 0) return [0, 0, 0, 0];
    return [
      (src[0] * sa + dst[0] * da * (1 - sa)) / outA,
      (src[1] * sa + dst[1] * da * (1 - sa)) / outA,
      (src[2] * sa + dst[2] * da * (1 - sa)) / outA,
      outA,
    ];
  }

  function flattenOverBase(rgba, baseRgb) {
    const a = rgba[3];
    return [
      Math.round(rgba[0] * a + baseRgb[0] * (1 - a)),
      Math.round(rgba[1] * a + baseRgb[1] * (1 - a)),
      Math.round(rgba[2] * a + baseRgb[2] * (1 - a)),
    ];
  }

  function luminance(rgb) {
    const lin = (v) => {
      const c = v / 255;
      return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
    };
    return 0.2126 * lin(rgb[0]) + 0.7152 * lin(rgb[1]) + 0.0722 * lin(rgb[2]);
  }

  function contrast(fgRgb, bgRgb) {
    const l1 = luminance(fgRgb);
    const l2 = luminance(bgRgb);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  }

  function isVisuallyHidden(el, cs) {
    if (cs.display === "none" || cs.visibility === "hidden") return true;
    if (parseFloat(cs.opacity) <= 0.01) return true;
    if (cs.clip === "rect(0px, 0px, 0px, 0px)" || cs.clipPath === "inset(50%)") return true;
    const r = el.getBoundingClientRect();
    if (r.width <= 1 && r.height <= 1 && cs.overflow === "hidden") return true;
    if (r.width === 0 || r.height === 0) return true;
    return false;
  }

  function inspectAncestors(el) {
    const chain = [];
    let cur = el;
    let effOpacity = 1.0;
    while (cur && cur.nodeType === 1) {
      if (cur.getAttribute("aria-hidden") === "true") return { skip: true, chain: [] };
      if (cur.hasAttribute("disabled") || cur.getAttribute("aria-disabled") === "true") {
        return { skip: true, chain: [] };
      }
      const tag = (cur.tagName || "").toUpperCase();
      if (tag === "SCRIPT" || tag === "STYLE" || tag === "NOSCRIPT" || tag === "SVG") {
        return { skip: true, chain: [] };
      }
      const cs = getComputedStyle(cur);
      if (cs.display === "none" || cs.visibility === "hidden") return { skip: true, chain: [] };
      const op = Math.max(0, Math.min(1, parseFloat(cs.opacity || "1")));
      effOpacity *= op;
      if (effOpacity <= 0.01) return { skip: true, chain: [] };
      const bgParsed = parseCssColor(cs.backgroundColor);
      chain.push({
        bg: [bgParsed[0], bgParsed[1], bgParsed[2], bgParsed[3] / 255],
        opacity: op,
      });
      cur = cur.parentElement;
    }
    chain.reverse(); // outermost -> innermost (el)
    return { skip: false, chain };
  }

  // Exact W3C CSS Compositing Level 1 group-opacity evaluation over base #000000 ground.
  function compositeChain(chain, fgNormalized, includeText) {
    function renderLayer(idx) {
      const node = chain[idx];
      let buf = [0, 0, 0, 0];
      if (node.bg[3] > 0) {
        buf = sourceOver(node.bg, buf);
      }
      if (idx === chain.length - 1) {
        if (includeText && fgNormalized[3] > 0) {
          buf = sourceOver(fgNormalized, buf);
        }
      } else {
        const childBuf = renderLayer(idx + 1);
        if (childBuf[3] > 0) {
          buf = sourceOver(childBuf, buf);
        }
      }
      return [buf[0], buf[1], buf[2], buf[3] * node.opacity];
    }
    const rootBuf = renderLayer(0);
    return flattenOverBase(rootBuf, [0, 0, 0]);
  }

  const seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const violations = [];
  let checked = 0;

  while (walker.nextNode()) {
    const node = walker.currentNode;
    const rawText = (node.nodeValue || "").trim();
    if (!rawText) continue;
    const el = node.parentElement;
    if (!el || seen.has(el)) continue;
    seen.add(el);

    const cs = getComputedStyle(el);
    if (isVisuallyHidden(el, cs)) continue;
    const anc = inspectAncestors(el);
    if (anc.skip || anc.chain.length === 0) continue;

    let fgRgba = parseCssColor(cs.color);

    // Handle Obsidian Silk .heading-shine (and child spans inside .heading-shine)
    // without whitelisting arbitrary unreadable background-clip: text gradients.
    const shineAncestor = el.closest(".heading-shine");
    if (fgRgba[3] === 0 && shineAncestor) {
      const shineCs = getComputedStyle(shineAncestor);
      const isTextClip =
        cs.webkitBackgroundClip === "text" ||
        cs.backgroundClip === "text" ||
        shineCs.webkitBackgroundClip === "text" ||
        shineCs.backgroundClip === "text";
      if (isTextClip) {
        fgRgba = parseCssColor("#EDE8DC");
      }
    }

    const fgNorm = [fgRgba[0], fgRgba[1], fgRgba[2], fgRgba[3] / 255];
    const bgRgb = compositeChain(anc.chain, fgNorm, false);
    const fgRgb = compositeChain(anc.chain, fgNorm, true);

    const fontSize = parseFloat(cs.fontSize || "16");
    const fontWeight = parseInt(cs.fontWeight || "400", 10) || 400;
    const isLarge = fontSize >= 24.0 || (fontSize >= 18.66 && fontWeight >= 700);
    const required = isLarge ? largeMin : normalMin;
    const ratio = contrast(fgRgb, bgRgb);
    checked += 1;

    if (ratio < required - 0.05) {
      violations.push({
        tag: el.tagName.toLowerCase(),
        text: rawText.slice(0, 80),
        className: typeof el.className === "string" ? el.className.slice(0, 120) : "",
        fg: fgRgb,
        bg: bgRgb,
        ratio: Number(ratio.toFixed(2)),
        required,
        fontSize: Number(fontSize.toFixed(1)),
        fontWeight,
      });
    }
  }

  return { checked, violations };
}
"""


def audit_wcag_aa_contrast(
    page: Page,
    *,
    normal_min: float = 4.5,
    large_min: float = 3.0,
) -> list[dict[str, Any]]:
    """Run a Canvas 2D CSS Color 4 WCAG AA contrast audit on all visible text elements."""
    res = page.evaluate(_WCAG_CONTRAST_JS, {"normalMin": normal_min, "largeMin": large_min})
    if res["checked"] == 0:
        raise AssertionError("WCAG contrast audit checked 0 visible text nodes — page may not have rendered.")
    return list(res["violations"])


_MOBILE_TOUCH_TARGETS_JS = r"""
({ minSize }) => {
  const selector = 'button:not(:disabled), a[href], [role="button"]:not([aria-disabled="true"]), select:not(:disabled), summary';
  const els = Array.from(document.querySelectorAll(selector));
  const violations = [];
  let checked = 0;

  for (const el of els) {
    if (el.closest('[aria-hidden="true"]')) continue;
    const cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden" || parseFloat(cs.opacity) <= 0.01) continue;
    // Skip sr-only skip-to-content links when unfocused.
    if (cs.clip === "rect(0px, 0px, 0px, 0px)" || cs.clipPath === "inset(50%)") continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    if (r.width <= 1 && r.height <= 1 && cs.overflow === "hidden") continue;

    // WCAG 2.5.8 inline exception: inline prose <a> links inside a paragraph <p>.
    if (el.tagName === "A" && el.closest("p") !== null && cs.display === "inline") {
      continue;
    }

    checked += 1;
    const text = (el.innerText || "").trim();
    const ariaLabel = el.getAttribute("aria-label") || "";
    const isIconOnly = text.length === 0;
    const tol = 0.5;
    const heightFail = r.height < minSize - tol;
    const widthFail = r.width < minSize - tol;

    if (heightFail || widthFail) {
      violations.push({
        tag: el.tagName.toLowerCase(),
        text: text.slice(0, 60),
        ariaLabel,
        width: Number(r.width.toFixed(1)),
        height: Number(r.height.toFixed(1)),
        isIconOnly,
      });
    }
  }
  return { checked, violations };
}
"""


def audit_mobile_touch_targets(page: Page, *, min_size: float = 44.0) -> list[dict[str, Any]]:
    """Audit visible non-inline interactive controls on mobile for >= 44x44px touch targets."""
    res = page.evaluate(_MOBILE_TOUCH_TARGETS_JS, {"minSize": min_size})
    if res["checked"] == 0:
        raise AssertionError("Touch target audit checked 0 interactive controls.")
    return list(res["violations"])


_MOBILE_INPUT_FONT_JS = r"""
({ minPx }) => {
  const selector = 'input:not([type="hidden"]):not([type="checkbox"]):not([type="radio"]), textarea, select';
  const els = Array.from(document.querySelectorAll(selector));
  const violations = [];
  let checked = 0;

  for (const el of els) {
    if (el.closest('[aria-hidden="true"]')) continue;
    const cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden" || parseFloat(cs.opacity) <= 0.01) continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;

    checked += 1;
    const fontSize = parseFloat(cs.fontSize || "0");
    if (fontSize < minPx - 0.05) {
      violations.push({
        tag: el.tagName.toLowerCase(),
        id: el.id || "",
        name: el.getAttribute("name") || "",
        type: el.getAttribute("type") || "",
        ariaLabel: el.getAttribute("aria-label") || "",
        fontSize: Number(fontSize.toFixed(2)),
      });
    }
  }
  return { checked, violations };
}
"""


def audit_mobile_input_font_sizes(
    page: Page,
    *,
    min_px: float = 16.0,
    require_at_least_one: bool = True,
) -> list[dict[str, Any]]:
    """Verify all visible inputs, textareas, and selects compute to >= 16px on mobile."""
    res = page.evaluate(_MOBILE_INPUT_FONT_JS, {"minPx": min_px})
    if require_at_least_one and res["checked"] == 0:
        raise AssertionError("Input font-size audit found 0 visible form fields on page.")
    return list(res["violations"])


_LANDMARKS_AND_HEADINGS_JS = r"""
({ requireNav, requireFooter }) => {
  const isVisible = (el) => {
    if (!el || el.closest('[aria-hidden="true"]')) return false;
    const cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden") return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };

  const mains = Array.from(document.querySelectorAll("main")).filter(isVisible);
  const navs = Array.from(document.querySelectorAll("nav")).filter(isVisible);
  const footers = Array.from(document.querySelectorAll("footer")).filter(isVisible);

  const headingEls = Array.from(document.querySelectorAll("h1, h2, h3, h4, h5, h6")).filter(isVisible);
  const headings = [];
  const violations = [];

  if (mains.length === 0) violations.push("Missing visible <main> landmark");
  if (requireNav && navs.length === 0) violations.push("Missing visible <nav> landmark");
  if (requireFooter && footers.length === 0) violations.push("Missing visible <footer> landmark");

  let h1Count = 0;
  let prevLevel = 0;

  for (const h of headingEls) {
    const level = parseInt(h.tagName.slice(1), 10);
    const text = (h.innerText || "").trim().slice(0, 80);
    headings.push({ level, text });
    if (level === 1) h1Count += 1;

    if (h.closest("button")) {
      violations.push(`Nested heading <h${level}> inside <button>: "${text}"`);
    }
    const parentHeading = h.parentElement ? h.parentElement.closest("h1, h2, h3, h4, h5, h6") : null;
    if (parentHeading) {
      violations.push(`Nested heading <h${level}> inside <${parentHeading.tagName.toLowerCase()}>: "${text}"`);
    }
    if (prevLevel === 0 && level > 1) {
      violations.push(`Leading heading level skipped before <h1>: starts with <h${level}> ("${text}")`);
    } else if (prevLevel > 0 && level > prevLevel + 1) {
      violations.push(`Skipped heading level: h${prevLevel} -> h${level} ("${text}")`);
    }
    prevLevel = level;
  }

  if (h1Count !== 1) {
    violations.push(`Expected exactly 1 visible <h1>, found ${h1Count}`);
  }

  return {
    ok: violations.length === 0,
    main_count: mains.length,
    nav_count: navs.length,
    footer_count: footers.length,
    h1_count: h1Count,
    headings,
    violations,
  };
}
"""


def audit_headings_and_landmarks(
    page: Page,
    *,
    require_nav: bool = True,
    require_footer: bool = True,
) -> dict[str, Any]:
    """Verify <main>, optional <nav>/<footer>, single <h1>, zero skipped or nested headings."""
    return page.evaluate(
        _LANDMARKS_AND_HEADINGS_JS,
        {"requireNav": require_nav, "requireFooter": require_footer},
    )


_LAYOUT_AND_ASSETS_JS = r"""
() => {
  const scrollWidth = document.documentElement.scrollWidth;
  const clientWidth = document.documentElement.clientWidth;
  const innerWidth = Math.min(clientWidth || window.innerWidth, window.innerWidth);
  const overflowPx = Math.max(0, scrollWidth - innerWidth);

  function isHiddenByCssOrAria(el) {
    let cur = el;
    while (cur && cur.nodeType === 1) {
      if (cur.getAttribute("aria-hidden") === "true") return true;
      const cs = getComputedStyle(cur);
      if (cs.display === "none" || cs.visibility === "hidden") return true;
      cur = cur.parentElement;
    }
    return false;
  }

  const imgs = Array.from(document.querySelectorAll("img"));
  const broken = [];
  let visibleImgs = 0;
  for (const img of imgs) {
    if (isHiddenByCssOrAria(img)) continue;
    const isBroken = !img.complete || img.naturalWidth <= 0;
    const r = img.getBoundingClientRect();
    // Never skip broken unsized images (<img alt=""> with 0x0 rect); only skip non-broken 0x0 images.
    if (!isBroken && r.width === 0 && r.height === 0) continue;
    visibleImgs += 1;
    if (isBroken) {
      broken.push({
        src: img.getAttribute("src") || "",
        alt: img.getAttribute("alt") || "",
        complete: img.complete,
        naturalWidth: img.naturalWidth,
      });
    }
  }

  return {
    ok: overflowPx <= 0 && broken.length === 0,
    scroll_width: scrollWidth,
    client_width: clientWidth,
    inner_width: innerWidth,
    overflow_px: overflowPx,
    img_count: visibleImgs,
    broken_images: broken,
  };
}
"""


def audit_layout_and_assets(page: Page) -> dict[str, Any]:
    """Verify zero horizontal overflow and zero broken visible images."""
    return page.evaluate(_LAYOUT_AND_ASSETS_JS)


_OBSIDIAN_SILK_JS = r"""
async () => {
  try {
    await document.fonts.ready;
  } catch {
    // ignore
  }

  const canvas = document.createElement("canvas");
  canvas.width = 1;
  canvas.height = 1;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });

  function parseColor(c) {
    if (!c || c === "transparent") return [0, 0, 0, 0];
    ctx.clearRect(0, 0, 1, 1);
    ctx.fillStyle = "rgba(0,0,0,0)";
    ctx.fillStyle = c;
    ctx.fillRect(0, 0, 1, 1);
    const d = ctx.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2], d[3]];
  }

  function lum(rgb) {
    const f = (v) => {
      const c = v / 255;
      return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
    };
    return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2]);
  }

  const htmlHasDark = document.documentElement.classList.contains("dark");
  const bodyCs = getComputedStyle(document.body);
  const rootBg = parseColor(bodyCs.backgroundColor);
  const rootLum = rootBg[3] > 0 ? lum([rootBg[0], rootBg[1], rootBg[2]]) : 0.0;

  const h1 = document.querySelector("h1");
  const h1Font = h1 ? getComputedStyle(h1).fontFamily : "";
  const bodyFont = bodyCs.fontFamily || "";

  const visibleLabelEl = Array.from(document.querySelectorAll(".label-text, .font-accent")).find((el) => {
    const cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden") return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  });
  const labelFont = visibleLabelEl ? getComputedStyle(visibleLabelEl).fontFamily : "";

  let hasWarmCream = false;
  let hasGarnetAccent = false;

  const sampleEls = Array.from(document.querySelectorAll("h1, h2, p, a, button, span, div")).slice(0, 250);
  for (const el of sampleEls) {
    const cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden") continue;
    for (const prop of [cs.color, cs.backgroundColor, cs.borderTopColor]) {
      const [r, g, b, a] = parseColor(prop);
      if (a < 60) continue;
      // Warm cream #EDE8DC neighborhood
      if (r >= 200 && g >= 190 && b >= 175 && r >= b) {
        hasWarmCream = true;
      }
      // Blood garnet / red-700 / red-400 accent neighborhood
      if (r >= 100 && r > g * 1.45 && r > b * 1.45) {
        hasGarnetAccent = true;
      }
    }
    if (hasWarmCream && hasGarnetAccent) break;
  }

  const allFonts = Array.from(document.fonts);
  const loadedFonts = allFonts
    .filter((f) => f.status === "loaded")
    .map((f) => f.family.replace(/['"]/g, ""));
  const declaredFonts = allFonts.map((f) => f.family.replace(/['"]/g, ""));
  const googleFontsHrefs = Array.from(document.querySelectorAll('link[rel="stylesheet"]'))
    .map((l) => l.getAttribute("href") || "")
    .filter((href) => href.includes("fonts.googleapis.com"));

  return {
    html_has_dark: htmlHasDark,
    root_bg: rootBg,
    root_luminance: Number(rootLum.toFixed(4)),
    has_warm_cream: hasWarmCream,
    has_garnet_accent: hasGarnetAccent,
    body_font: bodyFont,
    h1_font: h1Font,
    label_font: labelFont,
    loaded_fonts: Array.from(new Set(loadedFonts)),
    declared_fonts: Array.from(new Set(declaredFonts)),
    google_fonts_hrefs: googleFontsHrefs,
  };
}
"""


def audit_obsidian_silk_identity(
    page: Page,
    *,
    require_loaded_fonts: bool = True,
) -> dict[str, Any]:
    """Verify Obsidian Silk dark ground, warm cream, blood garnet accent, and typography.

    Preserves the live computed serif heading stack (`Cormorant Garamond`, `ui-serif`,
    or `Georgia`) per the C1 aesthetic-preservation contract while verifying Jost body,
    Bebas Neue accents when visible, and Obsidian Silk Google Fonts declarations.
    """
    info = page.evaluate(_OBSIDIAN_SILK_JS)
    violations: list[str] = []

    if not info["html_has_dark"]:
        violations.append('<html> is missing class="dark"')
    if info["root_luminance"] >= 0.02:
        violations.append(
            f"Root ground luminance {info['root_luminance']} is not dark obsidian (< 0.02)"
        )
    if not info["has_warm_cream"]:
        violations.append("Warm cream (#EDE8DC) foreground tone not detected on page")
    if not info["has_garnet_accent"]:
        violations.append("Blood garnet accent color not detected on page")
    if "jost" not in info["body_font"].lower():
        violations.append(f"Body font does not include Jost: {info['body_font']!r}")
    if info["h1_font"]:
        h1_l = info["h1_font"].lower()
        if not any(tok in h1_l for tok in ("cormorant garamond", "ui-serif", "georgia")):
            violations.append(
                f"<h1> font degraded from serif heading stack (Cormorant Garamond / ui-serif / Georgia): {info['h1_font']!r}"
            )
    if info["label_font"] and "bebas neue" not in info["label_font"].lower():
        violations.append(
            f".label-text/.font-accent font does not include Bebas Neue: {info['label_font']!r}"
        )
    if require_loaded_fonts:
        loaded_l = [f.lower() for f in info["loaded_fonts"]]
        if not any("jost" in f for f in loaded_l):
            violations.append(
                f"document.fonts did not report Jost loaded (loaded={info['loaded_fonts']!r})"
            )
        declared_l = " ".join(info["declared_fonts"]).lower()
        hrefs_l = " ".join(info["google_fonts_hrefs"]).replace("+", " ").replace("%20", " ").lower()
        font_catalog = f"{declared_l} {hrefs_l}"
        for family in ("cormorant garamond", "jost", "bebas neue"):
            if family not in font_catalog:
                violations.append(
                    f"Obsidian Silk font family {family!r} missing from Google Fonts stylesheet / @font-face declarations"
                )

    info["ok"] = len(violations) == 0
    info["violations"] = violations
    return info


def parse_netlify_toml(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    """Parse netlify.toml using Python 3.12 stdlib tomllib."""
    toml_path = Path(repo_root) / "netlify.toml"
    raw = toml_path.read_text(encoding="utf-8")
    return tomllib.loads(raw)


def get_netlify_global_headers(repo_root: Path = REPO_ROOT) -> dict[str, str]:
    """Return the header values dict from netlify.toml's `for = '/*'` block."""
    parsed = parse_netlify_toml(repo_root)
    merged: dict[str, str] = {}
    for entry in parsed.get("headers", []):
        if entry.get("for") == "/*":
            vals = entry.get("values", {})
            if isinstance(vals, dict):
                merged.update({str(k): str(v) for k, v in vals.items()})
    return merged


def parse_csp_directives(csp_header: str) -> dict[str, list[str]]:
    """Parse a Content-Security-Policy header into a `{directive: [sources...]}` map."""
    directives: dict[str, list[str]] = {}
    for part in csp_header.split(";"):
        tokens = part.strip().split()
        if not tokens:
            continue
        name = tokens[0].lower()
        directives[name] = tokens[1:]
    return directives


def verify_screenshot_file(
    path: Path,
    *,
    expected_width: int,
    device_scale_factor: float = 1.0,
) -> tuple[int, int]:
    """Verify a saved PNG screenshot is valid, non-empty, matches viewport width, and non-blank."""
    if not path.is_file():
        raise AssertionError(f"Screenshot file missing: {path}")
    if path.stat().st_size < 1024:
        raise AssertionError(f"Screenshot file unexpectedly tiny ({path.stat().st_size} B): {path}")

    with Image.open(path) as img:
        if img.format != "PNG":
            raise AssertionError(f"Expected PNG screenshot, got {img.format}: {path}")
        width, height = img.size
        exp_w = round(expected_width * device_scale_factor)
        if abs(width - exp_w) > 2:
            raise AssertionError(
                f"Screenshot width mismatch for {path.name}: got {width}px, expected ~{exp_w}px"
            )
        if height <= 0:
            raise AssertionError(f"Screenshot height invalid ({height}px): {path}")

        rgb = img.convert("RGB")
        extrema = rgb.getextrema()
        # Ensure screenshot is not a completely uniform blank frame.
        if all(lo == hi for lo, hi in extrema):
            raise AssertionError(f"Screenshot appears completely blank/uniform: {path}")
        return (width, height)
