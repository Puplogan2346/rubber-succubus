import { describe, it, expect } from "vitest";
import { applyPageMeta, buildCanonicalUrl, clearNoindexMeta } from "./usePageMeta";

interface MockElement {
  tagName: string;
  attrs: Map<string, string>;
  setAttribute(name: string, value: string): void;
  getAttribute(name: string): string | null;
  remove(): void;
}

function createMockDocument(initialPathname = "/") {
  const headChildren: MockElement[] = [];

  const makeEl = (tagName: string): MockElement => {
    const attrs = new Map<string, string>();
    const el: MockElement = {
      tagName: tagName.toLowerCase(),
      attrs,
      setAttribute(name: string, value: string) {
        attrs.set(name, value);
      },
      getAttribute(name: string) {
        return attrs.has(name) ? attrs.get(name)! : null;
      },
      remove() {
        const idx = headChildren.indexOf(el);
        if (idx !== -1) headChildren.splice(idx, 1);
      },
    };
    return el;
  };

  const matches = (el: MockElement, selector: string): boolean => {
    if (selector === "meta[name]") {
      return el.tagName === "meta" && el.attrs.has("name");
    }
    const attrMatch = /^(meta|link)\[(name|property|rel)="([^"]+)"\]$/.exec(selector);
    if (attrMatch) {
      const [, tag, attr, val] = attrMatch;
      return el.tagName === tag && el.attrs.get(attr) === val;
    }
    return false;
  };

  const defaultView = { location: { pathname: initialPathname } };

  const doc = {
    title: "",
    defaultView,
    head: {
      children: headChildren,
      appendChild(el: MockElement) {
        headChildren.push(el);
        return el;
      },
    },
    createElement(tag: string) {
      return makeEl(tag);
    },
    querySelector(selector: string) {
      return headChildren.find((el) => matches(el, selector)) ?? null;
    },
    querySelectorAll(selector: string) {
      return headChildren.filter((el) => matches(el, selector));
    },
  };

  return { doc: doc as unknown as Document, headChildren, defaultView };
}

describe("usePageMeta buildCanonicalUrl", () => {
  it("normalizes root path to origin with trailing slash", () => {
    expect(buildCanonicalUrl("/", "https://rubbersuccubus.com")).toBe(
      "https://rubbersuccubus.com/"
    );
    expect(buildCanonicalUrl("/", "https://rubbersuccubus.com/")).toBe(
      "https://rubbersuccubus.com/"
    );
    expect(buildCanonicalUrl("///", "https://rubbersuccubus.com")).toBe(
      "https://rubbersuccubus.com/"
    );
  });

  it("strips trailing slashes, collapses leading slashes, and removes query/hash on subpaths", () => {
    expect(buildCanonicalUrl("/services", "https://rubbersuccubus.com")).toBe(
      "https://rubbersuccubus.com/services"
    );
    expect(buildCanonicalUrl("/services/", "https://rubbersuccubus.com/")).toBe(
      "https://rubbersuccubus.com/services"
    );
    expect(buildCanonicalUrl("//services", "https://rubbersuccubus.com")).toBe(
      "https://rubbersuccubus.com/services"
    );
    expect(buildCanonicalUrl("///gallery//", "https://rubbersuccubus.com")).toBe(
      "https://rubbersuccubus.com/gallery"
    );
    expect(
      buildCanonicalUrl("/checkout/photography/?utm_source=twitter#top", "https://rubbersuccubus.com")
    ).toBe("https://rubbersuccubus.com/checkout/photography");
  });

  it("prepends a leading slash when omitted", () => {
    expect(buildCanonicalUrl("gallery", "https://rubbersuccubus.com")).toBe(
      "https://rubbersuccubus.com/gallery"
    );
  });

  it("trims whitespace-padded baseUrl before stripping trailing slashes", () => {
    expect(buildCanonicalUrl("/services", "  https://rubbersuccubus.com/  ")).toBe(
      "https://rubbersuccubus.com/services"
    );
    expect(buildCanonicalUrl("/", "  https://rubbersuccubus.com///  ")).toBe(
      "https://rubbersuccubus.com/"
    );
    expect(buildCanonicalUrl("/connect/", "https://rubbersuccubus.com/ ")).toBe(
      "https://rubbersuccubus.com/connect"
    );
  });
});

describe("usePageMeta applyPageMeta & clearNoindexMeta", () => {
  it("inserts noindex on /2257 and completely removes it on navigation back to /", () => {
    const { doc, defaultView } = createMockDocument("/2257");

    const cleanup2257 = applyPageMeta(doc, "/2257", {
      title: "18 U.S.C. § 2257",
      description: "Compliance notice",
      noindex: true,
    });

    const robotsOn2257 = doc.querySelector('meta[name="robots"]');
    expect(robotsOn2257?.getAttribute("content")).toBe("noindex");
    expect(doc.querySelector('link[rel="canonical"]')?.getAttribute("href")).toBe(
      "https://rubbersuccubus.com/2257"
    );

    // Navigate from /2257 -> / (verified SPA transition: cleanup + Home applyPageMeta)
    defaultView.location.pathname = "/";
    cleanup2257();
    expect(doc.querySelector('meta[name="robots"]')).toBeNull();

    applyPageMeta(doc, "/");
    expect(doc.querySelector('meta[name="robots"]')).toBeNull();
    expect(doc.querySelector('link[rel="canonical"]')?.getAttribute("href")).toBe(
      "https://rubbersuccubus.com/"
    );
    expect(doc.querySelector('meta[property="og:url"]')?.getAttribute("content")).toBe(
      "https://rubbersuccubus.com/"
    );
  });

  it("removes noindex and restores defaults on unmount (e.g. unverified /2257 -> / AgeGate)", () => {
    const { doc, defaultView } = createMockDocument("/2257");

    const cleanup = applyPageMeta(doc, "/2257", {
      title: "18 U.S.C. § 2257",
      description: "Compliance notice",
      noindex: true,
    });
    expect(doc.querySelector('meta[name="robots"]')?.getAttribute("content")).toBe("noindex");

    // Simulate unmounting Legal when AgeGate blocks "/" without Home mounting
    defaultView.location.pathname = "/";
    cleanup();

    expect(doc.querySelector('meta[name="robots"]')).toBeNull();
    expect(doc.querySelector('link[rel="canonical"]')?.getAttribute("href")).toBe(
      "https://rubbersuccubus.com/"
    );
    expect(doc.title).toBe("Rubber Succubus");
  });

  it("clears duplicate or differently-cased robots tags when noindex is omitted/false", () => {
    const { doc } = createMockDocument("/");
    const upper = doc.createElement("meta");
    upper.setAttribute("name", "ROBOTS");
    upper.setAttribute("content", "noindex");
    doc.head.appendChild(upper);

    const lower = doc.createElement("meta");
    lower.setAttribute("name", "robots");
    lower.setAttribute("content", "noindex");
    doc.head.appendChild(lower);

    applyPageMeta(doc, "/");
    expect(
      Array.from(doc.querySelectorAll("meta[name]")).filter(
        (m) => m.getAttribute("name")?.toLowerCase() === "robots"
      )
    ).toHaveLength(0);

    // Also verify clearNoindexMeta directly removes all matching tags
    const extra = doc.createElement("meta");
    extra.setAttribute("name", "Robots");
    extra.setAttribute("content", "noindex");
    doc.head.appendChild(extra);
    clearNoindexMeta(doc);
    expect(
      Array.from(doc.querySelectorAll("meta[name]")).filter(
        (m) => m.getAttribute("name")?.toLowerCase() === "robots"
      )
    ).toHaveLength(0);
  });
});
