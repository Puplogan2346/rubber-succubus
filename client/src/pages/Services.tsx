import { Button } from "@/components/ui/button";
import { Link } from "wouter";
import { ArrowRight } from "lucide-react";
import { m } from "framer-motion";
import PageWrapper from "@/components/PageWrapper";
import Footer from "@/components/Footer";
import TiltCard from "@/components/TiltCard";
import { commissions, services } from "@/config/site";
import { usePageMeta } from "@/hooks/usePageMeta";

const PROCESS_STEPS = [
  {
    title: "Tell me what you want",
    copy: "Send me the idea, your budget, and when you need it.",
  },
  {
    title: "I’ll send you a quote",
    copy: "We’ll agree on what you’re getting, what it costs, and when it’s due.",
  },
  {
    title: "I’ll make it",
    copy: "Once we’ve agreed on the details, I’ll get to work.",
  },
];

export default function Services() {
  usePageMeta({ title: "Services", description: "Book a shoot or request custom photos and video from Rubber Succubus." });

  return (
    <PageWrapper>
      <div className="px-4 pb-16 sm:px-6 sm:pb-20">
        <div className="max-w-6xl mx-auto">
          <m.header
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            className="pt-8 mb-8 sm:pt-12 sm:mb-12"
          >
            <h1 className="heading-shine text-4xl md:text-5xl font-serif italic mb-4">Work with me</h1>
            <div className="garnet-rule max-w-[50px] mb-5" />
            <p className="text-cream/75 max-w-xl text-base md:text-lg leading-relaxed">
              Got a shoot in mind? I make photos, videos, and custom sets. Tell me what you want to see.
            </p>
            {commissions.status !== "open" && (
              <p className="mt-4 text-sm text-red-300">
                {commissions.status === "waitlist" ? "I’m taking requests for the waitlist." : "Commissions are closed for now."}
                {commissions.note ? ` · ${commissions.note}` : ""}
              </p>
            )}
          </m.header>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 md:gap-6">
            {services.map((service) => {
              const isCustom = service.id === "custom-order";
              const path = isCustom ? "/custom-order" : `/checkout/${service.id}`;

              return (
                <TiltCard
                  key={service.id}
                  className="flex min-w-0 flex-col rounded-sm border border-red-900/45 bg-black/40 p-5 transition-colors hover:border-red-700/60 sm:p-7"
                >
                  <div className="mb-3 flex items-center gap-3">
                    <div className="flex size-10 shrink-0 items-center justify-center rounded-sm border border-red-900/50 bg-red-950/40">
                      <service.icon aria-hidden="true" className="size-5 text-red-400" />
                    </div>
                    <h2 className="min-w-0 break-words text-xl font-serif italic sm:text-2xl">{service.title}</h2>
                  </div>
                  <p className="mb-4 break-words text-base leading-relaxed text-cream/75">{service.description}</p>
                  <ul aria-label="What we’ll plan" className="mb-5 space-y-1.5 text-sm leading-relaxed text-cream/70 sm:mb-6">
                    {service.includes.map((item, i) => (
                      <li key={i} className="flex items-baseline gap-2.5">
                        <span aria-hidden="true" className="size-1 shrink-0 rounded-full bg-red-400" />
                        <span className="min-w-0 break-words">{item}</span>
                      </li>
                    ))}
                  </ul>

                  <div className="mt-auto flex min-w-0 flex-col gap-3 border-t border-red-900/35 pt-4 lg:flex-row lg:items-center lg:justify-between">
                    <p className="min-w-0 break-words text-sm text-cream/70">{service.price}</p>
                    <Button
                      asChild
                      className="btn-sheen h-auto min-h-11 w-full whitespace-normal bg-red-700 px-4 py-2.5 text-center font-semibold leading-tight text-white hover:bg-red-600 lg:w-auto"
                    >
                      <Link href={path} aria-label={isCustom ? "Tell me about your custom order" : `Get a quote for ${service.title}`}>
                        {isCustom ? "Tell me your idea" : "Get a quote"}
                        <ArrowRight aria-hidden="true" className="size-4" />
                      </Link>
                    </Button>
                  </div>
                </TiltCard>
              );
            })}
          </div>

          <section className="mt-12 sm:mt-16">
            <h2 className="text-3xl font-serif italic mb-5">How booking works</h2>
            <ol className="grid grid-cols-1 gap-3 md:grid-cols-3">
              {PROCESS_STEPS.map((step, i) => (
                <li key={step.title} className="flex gap-3 rounded-sm border border-red-900/30 bg-black/30 p-4 sm:p-5">
                  <span aria-hidden="true" className="text-sm text-red-300">{i + 1}.</span>
                  <div>
                    <h3 className="font-serif italic text-xl mb-1">{step.title}</h3>
                    <p className="text-sm text-cream/75 leading-relaxed">{step.copy}</p>
                  </div>
                </li>
              ))}
            </ol>
            <p className="mt-5 text-sm text-cream/75">
              Have a question first?{" "}
              <Link href="/connect" className="text-red-300 underline underline-offset-4 hover:text-red-200">
                Get in touch
              </Link>
            </p>
          </section>
        </div>
      </div>

      <Footer />
    </PageWrapper>
  );
}
