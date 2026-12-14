import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, it, expect } from "vitest";
import rawSiteContent from "./site-content.json";
import { brand } from "./site";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(HERE, "..", "..", "..");

const TARGET_FILES = [
  "client/src/config/site-content.json",
  "client/index.html",
  "client/src/config/legal.ts",
  "client/src/pages/Home.tsx",
  "client/src/pages/Services.tsx",
  "client/src/pages/Events.tsx",
  "docs/brand_notes.md",
  "docs/research_findings.md",
] as const;

const FORBIDDEN_LOCATION_PATTERNS: ReadonlyArray<{ label: string; re: RegExp }> = [
  { label: "San Francisco", re: /\bsan\s*francisco\b/gi },
  { label: "SF", re: /\bsf\b/gi },
  { label: "SoMa", re: /\bsoma\b/gi },
  { label: "California", re: /\bcalifornia\b/gi },
  { label: "Bay Area", re: /\bbay\s*area\b/gi },
  { label: "Folsom", re: /\bfolsom\b/gi },
  { label: "Dore Alley", re: /\bdore\s*alley\b/gi },
  { label: "Oakland", re: /\boakland\b/gi },
];

interface LocationLeak {
  label: string;
  match: string;
  line: number;
}

function findLocationLeaks(text: string): LocationLeak[] {
  const leaks: LocationLeak[] = [];
  const lines = text.split(/\r?\n/);
  for (let i = 0; i < lines.length; i++) {
    const lineText = lines[i];
    for (const { label, re } of FORBIDDEN_LOCATION_PATTERNS) {
      re.lastIndex = 0;
      let match: RegExpExecArray | null;
      while ((match = re.exec(lineText)) !== null) {
        leaks.push({ label, match: match[0], line: i + 1 });
      }
    }
  }
  return leaks;
}

describe("location privacy regression guard", () => {
  it("detects all forbidden location terms while allowing safe SFW copy", () => {
    const samples: Array<[string, string]> = [
      ["Based in San Francisco", "San Francisco"],
      ["SF studio", "SF"],
      ["Available in sf, weekends", "SF"],
      ["Event (SF) night", "SF"],
      ["SoMa leather bar", "SoMa"],
      ["Northern California", "California"],
      ["Bay Area shoots", "Bay Area"],
      ["Folsom street weekend", "Folsom"],
      ["Dore Alley afterparty", "Dore Alley"],
      ["Oakland warehouse", "Oakland"],
    ];

    for (const [text, expectedLabel] of samples) {
      const leaks = findLocationLeaks(text);
      expect(leaks.map((l) => l.label), text).toContain(expectedLabel);
    }

    expect(findLocationLeaks("SFW teaser sets & promo clips")).toEqual([]);
    expect(findLocationLeaks("Keep email copy SFW and discreet.")).toEqual([]);
  });

  it("keeps brand.location empty in raw site-content.json and exported brand config", () => {
    expect(rawSiteContent.brand.location).toBe("");
    expect(brand.location).toBe("");
  });

  for (const relPath of TARGET_FILES) {
    it(`contains zero forbidden location mentions in ${relPath}`, () => {
      const absPath = path.join(REPO_ROOT, relPath);
      expect(fs.existsSync(absPath)).toBe(true);
      const text = fs.readFileSync(absPath, "utf8");
      expect(text.length).toBeGreaterThan(0);
      expect(findLocationLeaks(text)).toEqual([]);
    });
  }
});
