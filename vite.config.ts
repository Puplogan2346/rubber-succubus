import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import path from "node:path";
import { defineConfig } from "vite";

/**
 * Deterministic package-to-vendor chunk map for long-term browser caching.
 *
 * `@radix-ui/react-accordion` and its 11 exclusive `@radix-ui/*` sub-packages
 * are intentionally omitted so Accordion stays lazy inside the `FAQ` chunk.
 */
const VENDOR_CHUNKS: Readonly<Record<string, string>> = {
  react: "vendor-react",
  "react-dom": "vendor-react",
  scheduler: "vendor-react",
  "framer-motion": "vendor-motion",
  "motion-dom": "vendor-motion",
  "motion-utils": "vendor-motion",
  "lucide-react": "vendor-icons",
  "@radix-ui/react-slot": "vendor-ui",
  "@radix-ui/react-compose-refs": "vendor-ui",
  "class-variance-authority": "vendor-ui",
  clsx: "vendor-ui",
  "tailwind-merge": "vendor-ui",
  wouter: "vendor-router",
  mitt: "vendor-router",
  regexparam: "vendor-router",
  "use-sync-external-store": "vendor-router",
};

function getNodeModulePackageName(id: string): string | null {
  const normalized = id.replace(/\\/g, "/");
  const marker = "/node_modules/";
  const idx = normalized.lastIndexOf(marker);
  if (idx === -1) return null;
  const rest = normalized.slice(idx + marker.length);
  if (rest.startsWith("@")) {
    const parts = rest.split("/");
    return parts.length >= 2 ? `${parts[0]}/${parts[1]}` : null;
  }
  const slash = rest.indexOf("/");
  return slash === -1 ? rest : rest.slice(0, slash);
}

function resolveVendorChunk(id: string): string | undefined {
  const pkg = getNodeModulePackageName(id);
  if (!pkg) return undefined;
  if (pkg.startsWith("@capacitor/")) return "vendor-capacitor";
  if (Object.prototype.hasOwnProperty.call(VENDOR_CHUNKS, pkg)) {
    return VENDOR_CHUNKS[pkg];
  }
  return undefined;
}

export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: "/",
  resolve: {
    alias: {
      "@": path.resolve(import.meta.dirname, "client", "src"),
    },
  },
  envDir: path.resolve(import.meta.dirname),
  root: path.resolve(import.meta.dirname, "client"),
  publicDir: path.resolve(import.meta.dirname, "client", "public"),
  build: {
    outDir: path.resolve(import.meta.dirname, "dist/public"),
    emptyOutDir: true,
    rollupOptions: {
      output: {
        manualChunks: resolveVendorChunk,
        // Merge tiny shared chunks (e.g. validation.ts ~340 B minified) into
        // compatible sibling chunks so Vite emits zero <1 KB micro-chunks.
        experimentalMinChunkSize: 2000,
      },
    },
  },
  server: {
    host: true,
    fs: {
      strict: true,
      deny: ["**/.*"],
    },
  },
});
