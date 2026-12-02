import { Calendar, MapPin, Clock, ExternalLink } from "lucide-react";
import { Link } from "wouter";
import { m } from "framer-motion";
import Magnetic from "@/components/Magnetic";
import PageWrapper from "@/components/PageWrapper";
import Footer from "@/components/Footer";
import { brand, integrations, isConfigured, themedDays, upcomingEvents } from "@/config/site";
import { isSafeHref, isSafeHttpUrl } from "@/config/urlGuards";
import { prefetchRoute } from "@/lib/routes";
import { usePageMeta } from "@/hooks/usePageMeta";

const calendarSrc = integrations.googleCalendarEmbedSrc.trim();
const isCalendarConfigured = isConfigured(calendarSrc) && isSafeHttpUrl(calendarSrc);
const safeTwitterUrl = isSafeHttpUrl(brand.twitterUrl) ? brand.twitterUrl.trim() : null;

export default function Events() {
  usePageMeta({ title: "Events", description: "Upcoming events and appearances for Rubber Succubus." });
  const events = upcomingEvents.filter((event) => event.live);

  return (
    <PageWrapper>
      <div className="flex-1 pb-20 px-6">
        <div className="max-w-5xl mx-auto">
          {/* Header */}
          <m.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="pt-12 mb-16"
          >
            <h1 className="heading-shine text-4xl md:text-5xl font-serif italic mb-4">Events</h1>
            <div aria-hidden="true" className="garnet-rule max-w-[50px] mb-6" />
            <p className="text-cream/60 max-w-2xl text-base md:text-lg font-light leading-relaxed">
              I'll post here when I have a public event planned.
            </p>
          </m.div>

          {/* Themed days — hidden until entries exist in site-content.json */}
          {themedDays.length > 0 && (
            <m.div
              initial={{ opacity: 0, y: 15 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.05, duration: 0.4 }}
              className="mb-14 flex flex-wrap gap-3"
            >
              {themedDays.map((themed, i) => (
                <div
                  key={`${themed.day}-${i}`}
                  className="px-4 py-2 border border-red-900/30 bg-black/30 rounded-sm"
                >
                  <span className="text-[10px] uppercase tracking-widest text-cream/60 block">
                    {themed.day}
                  </span>
                  <span className="font-serif italic text-sm text-red-300">{themed.theme}</span>
                </div>
              ))}
            </m.div>
          )}

          {isCalendarConfigured && (
            <m.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.1, duration: 0.5 }}
              className="mb-16"
            >
              <div className="flex items-center gap-3 mb-6">
                <div className="w-9 h-9 bg-red-950/40 border border-red-900/40 rounded-sm flex items-center justify-center">
                  <Calendar aria-hidden="true" className="w-4 h-4 text-red-400" />
                </div>
                <h2 className="font-serif italic text-xl">Live Calendar</h2>
              </div>

              <div className="border border-red-900/30 overflow-hidden rounded-sm">
                <iframe
                  src={calendarSrc}
                  style={{ border: 0 }}
                  width="100%"
                  height="500"
                  loading="lazy"
                  title="Rubber Succubus Events Calendar"
                  className="block"
                />
              </div>
            </m.div>
          )}

          {/* Upcoming Events List */}
          <m.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2, duration: 0.5 }}
            className="mb-16"
          >
            <h2 className="font-serif italic text-2xl md:text-3xl mb-8">Upcoming events</h2>

            <div className="space-y-4">
              {events.length === 0 && (
                <p className="text-cream/60">No public dates on the calendar yet.</p>
              )}
              {events.map((event, i) => {
                const trimmedLink = event.link.trim();
                const isExternalLink = event.live && isSafeHttpUrl(event.link);
                const isInternalLink = event.live && !isExternalLink && isSafeHref(event.link);

                return (
                  <m.div
                    key={`${event.title}-${event.date}-${i}`}
                    initial={{ opacity: 0, y: 15 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: 0.3 + i * 0.08, duration: 0.4 }}
                    className="border border-red-900/25 bg-black/30 p-6 hover:border-red-700/50 motion-safe:hover:translate-x-1 transition-[transform,translate,border-color] duration-200 rounded-sm group"
                  >
                    <div className="flex flex-col md:flex-row md:items-start md:justify-between gap-4">
                      <div className="flex-1">
                        <h3 className="font-serif italic text-lg mb-2 group-hover:text-red-300 transition-colors">
                          {event.title}
                        </h3>
                        <p className="text-cream/65 text-sm mb-4 font-light">{event.description}</p>

                        <div className="flex flex-wrap gap-4 text-xs text-cream/60">
                          <div className="flex items-center gap-1.5">
                            <Calendar aria-hidden="true" className="w-3 h-3 text-red-400/70" />
                            <span>{event.date}</span>
                          </div>
                          <div className="flex items-center gap-1.5">
                            <Clock aria-hidden="true" className="w-3 h-3 text-red-400/70" />
                            <span>{event.time}</span>
                          </div>
                          {event.location.trim() && (
                            <div className="flex items-center gap-1.5">
                              <MapPin aria-hidden="true" className="w-3 h-3 text-red-400/70" />
                              <span>{event.location}</span>
                            </div>
                          )}
                        </div>
                      </div>

                      {isExternalLink ? (
                        <a
                          href={trimmedLink}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex min-h-11 items-center justify-center gap-2 self-start text-xs text-red-400 hover:text-red-300 transition border border-red-900/40 hover:border-red-700 px-4 py-2.5 whitespace-nowrap rounded-sm"
                        >
                          Details <ExternalLink aria-hidden="true" className="w-3 h-3" />
                        </a>
                      ) : isInternalLink ? (
                        <Link
                          href={trimmedLink}
                          onMouseEnter={() => prefetchRoute(trimmedLink)}
                          onFocus={() => prefetchRoute(trimmedLink)}
                          className="inline-flex min-h-11 items-center justify-center gap-2 self-start text-xs text-red-400 hover:text-red-300 transition border border-red-900/40 hover:border-red-700 px-4 py-2.5 whitespace-nowrap rounded-sm"
                        >
                          Details
                        </Link>
                      ) : null}
                    </div>
                  </m.div>
                );
              })}
            </div>
          </m.div>

          {/* Stay Updated CTA */}
          <m.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: "some" }}
            transition={{ duration: 0.5 }}
            className="p-8 md:p-10 border border-red-900/30 bg-gradient-to-br from-red-950/10 to-black/40 rounded-sm text-center"
          >
            <h2 className="font-serif italic text-2xl md:text-3xl mb-5">Want event updates?</h2>
            <Magnetic className="inline-block max-w-full">
              {safeTwitterUrl ? (
                <a
                  href={safeTwitterUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn-sheen inline-flex min-h-11 max-w-full items-center justify-center gap-2 rounded-sm bg-red-700 px-4 py-2.5 text-sm font-semibold text-white transition-all hover:bg-red-600"
                >
                  Follow me on X
                  <ExternalLink aria-hidden="true" className="size-4 shrink-0" />
                </a>
              ) : (
                <Link
                  href="/connect"
                  onMouseEnter={() => prefetchRoute("/connect")}
                  onFocus={() => prefetchRoute("/connect")}
                  className="btn-sheen inline-flex min-h-11 max-w-full items-center justify-center gap-2 rounded-sm bg-red-700 px-4 py-2.5 text-sm font-semibold text-white transition-all hover:bg-red-600"
                >
                  Connect with me
                </Link>
              )}
            </Magnetic>
          </m.div>
        </div>
      </div>

      <Footer />
    </PageWrapper>
  );
}
