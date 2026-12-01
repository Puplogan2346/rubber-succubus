import { Button } from "@/components/ui/button";
import { Home } from "lucide-react";
import { Link } from "wouter";
import { m } from "framer-motion";
import Magnetic from "@/components/Magnetic";
import { prefetchRoute } from "@/lib/routes";
import { usePageMeta } from "@/hooks/usePageMeta";

export default function NotFound() {
  usePageMeta({ title: "Page Not Found", noindex: true });

  return (
    <main
      id="main-content"
      tabIndex={-1}
      className="min-h-svh w-full flex items-center justify-center bg-black text-cream relative overflow-hidden focus:outline-none"
    >
      {/* Background glow */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[400px] h-[400px] bg-red-900/5 rounded-full blur-[100px]"
      />

      <m.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="relative z-10 text-center px-6 max-w-md"
      >
        <div className="mb-6">
          <span className="text-7xl md:text-8xl font-serif italic text-red-400">404</span>
        </div>

        <h1 className="text-2xl font-serif italic mb-3">This page is tied up at the moment</h1>

        <p className="text-cream/65 text-sm mb-8 leading-relaxed">
          Whatever you were looking for isn't here — it either escaped or never existed.
          Head back and try something shinier.
        </p>

        <Magnetic className="inline-block">
          <Button
            asChild
            className="btn-sheen h-auto min-h-11 bg-red-700 hover:bg-red-600 text-white px-8 py-3 uppercase tracking-wider font-semibold inline-flex items-center gap-2 mx-auto"
          >
            <Link
              href="/"
              onMouseEnter={() => prefetchRoute("/")}
              onFocus={() => prefetchRoute("/")}
            >
              <Home aria-hidden="true" className="w-4 h-4" />
              Back to Home
            </Link>
          </Button>
        </Magnetic>
      </m.div>
    </main>
  );
}
