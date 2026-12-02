import { m } from "framer-motion";
import { brand } from "@/config/site";
import PageWrapper from "@/components/PageWrapper";
import Footer from "@/components/Footer";
import { legalDocs, legalReviewed, type LegalDocKey } from "@/config/legal";
import { usePageMeta } from "@/hooks/usePageMeta";

/**
 * Shared renderer for the legal pages (/privacy, /terms, /2257). Content
 * lives in config/legal.ts; only approved documents are displayed publicly.
 */
export default function Legal({ doc }: { doc: LegalDocKey }) {
  const page = legalDocs[doc];
  usePageMeta({
    title: page.title,
    description: page.description,
    noindex: !legalReviewed,
  });

  return (
    <PageWrapper>
      <div className="pb-20 px-6">
        <div className="max-w-3xl mx-auto">
          <m.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="pt-12 mb-12"
          >
            <h1 className="heading-shine text-4xl md:text-5xl font-serif italic mb-4">
              {page.title}
            </h1>
            <div className="garnet-rule max-w-[50px] mb-6" />
            {legalReviewed && (
              <p className="text-xs uppercase tracking-widest text-cream/55">
                Last updated: {page.lastUpdated}
              </p>
            )}
          </m.div>

          {!legalReviewed ? (
            <p className="text-cream/65">
              This notice is under review. For questions, contact{" "}
              <a
                className="text-red-300 underline"
                href={`mailto:${brand.email}`}
              >
                {brand.email}
              </a>
              .
            </p>
          ) : (
            <m.div
              initial={{ opacity: 0, y: 15 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.1, duration: 0.5 }}
              className="space-y-10"
            >
              {page.sections.map((section, i) => (
                <section key={i}>
                  {section.heading && (
                    <h2 className="font-serif italic text-xl md:text-2xl mb-3">
                      {section.heading}
                    </h2>
                  )}
                  <div className="space-y-4">
                    {section.body.map((paragraph, j) => (
                      <p
                        key={j}
                        className="text-sm md:text-base text-cream/65 font-light leading-relaxed whitespace-pre-line"
                      >
                        {paragraph}
                      </p>
                    ))}
                  </div>
                </section>
              ))}
            </m.div>
          )}
        </div>
      </div>

      <Footer />
    </PageWrapper>
  );
}
